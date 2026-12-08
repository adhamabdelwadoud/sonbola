"""Document RAG: extract -> chunk -> (ChromaDB vectors if available) + BM25 fallback. Chunks live in SQLite."""
import math
import re
from collections import Counter
from pathlib import Path

import httpx

from . import config, db

_chroma = None
_chroma_failed = False


def extract_pages(path: str | Path) -> list[tuple[int, str]]:
    path = Path(path)
    ext = path.suffix.lower()
    if ext == ".pdf":
        from pypdf import PdfReader
        return [(i + 1, (p.extract_text() or "")) for i, p in enumerate(PdfReader(str(path)).pages)]
    if ext == ".docx":
        from docx import Document
        d = Document(str(path))
        parts = [p.text for p in d.paragraphs]
        for t in d.tables:
            for row in t.rows:
                parts.append(" | ".join(c.text for c in row.cells))
        return [(1, "\n".join(parts))]
    for enc in ("utf-8-sig", "cp1256", "latin-1"):
        try:
            return [(1, path.read_text(encoding=enc))]
        except UnicodeDecodeError:
            continue
    return []


def chunk_text(text: str, size: int = 900, overlap: int = 150) -> list[str]:
    text = re.sub(r"[ \t]+", " ", text).strip()
    if not text:
        return []
    paras, chunks, cur = re.split(r"\n\s*\n|\n", text), [], ""
    for p in paras:
        if len(cur) + len(p) + 1 <= size:
            cur = f"{cur}\n{p}".strip()
        else:
            if cur:
                chunks.append(cur)
            while len(p) > size:  # very long paragraph
                chunks.append(p[:size])
                p = p[size - overlap:]
            cur = (chunks[-1][-overlap:] + "\n" + p).strip() if chunks and len(p) < size else p
    if cur:
        chunks.append(cur)
    return chunks


# ---- tokenization (Arabic-aware)
_TASHKEEL = re.compile(r"[ً-ْـ]")


def tokens(s: str) -> list[str]:
    s = _TASHKEEL.sub("", s.lower())
    s = re.sub("[إأآ]", "ا", s).replace("ى", "ي").replace("ة", "ه")
    toks = re.findall(r"\w+", s, flags=re.UNICODE)
    return [re.sub(r"^(ال|و|ب|ل|لل)(?=.{3,})", "", t) for t in toks]


def bm25(dept: str, query: str, k: int = 5) -> list[dict]:
    rows = db.query("SELECT id,file_id,file_name,page,text FROM chunks WHERE department=?", (dept,))
    if not rows:
        return []
    docs = [tokens(r["text"]) for r in rows]
    avg = sum(map(len, docs)) / len(docs) or 1
    df = Counter(t for d in docs for t in set(d))
    q = tokens(query)
    scored = []
    for r, d in zip(rows, docs):
        tf = Counter(d)
        s = 0.0
        for t in q:
            if t in tf:
                idf = math.log(1 + (len(docs) - df[t] + 0.5) / (df[t] + 0.5))
                s += idf * tf[t] * 2.2 / (tf[t] + 1.2 * (0.25 + 0.75 * len(d) / avg))
        if s > 0:
            scored.append((s, r))
    scored.sort(key=lambda x: -x[0])
    return [{**r, "score": round(s, 3)} for s, r in scored[:k]]


# ---- embeddings + chroma (optional)
def embed(texts: list[str]) -> list[list[float]] | None:
    try:
        r = httpx.post(f"{config.OLLAMA_URL}/api/embed", json={"model": config.OLLAMA_EMBED_MODEL, "input": texts}, timeout=120)
        r.raise_for_status()
        return r.json()["embeddings"]
    except Exception:
        pass
    try:  # sentence-transformers fallback if installed
        from sentence_transformers import SentenceTransformer
        global _st
        _st = globals().get("_st") or SentenceTransformer("paraphrase-multilingual-MiniLM-L12-v2")
        return _st.encode(texts).tolist()
    except Exception:
        return None


def _collection(dept: str):
    global _chroma, _chroma_failed
    if _chroma_failed or config.LLM_PROVIDER == "mock":
        return None
    try:
        if _chroma is None:
            import chromadb
            _chroma = chromadb.PersistentClient(path=str(config.DATA_DIR / "chroma"))
        return _chroma.get_or_create_collection(f"dept_{dept}", metadata={"hnsw:space": "cosine"})
    except Exception:
        _chroma_failed = True
        return None


def index_file(dept: str, file_id: int, name: str, path: str) -> dict:
    pages = extract_pages(path)
    rows, texts = [], []
    for page, text in pages:
        for c in chunk_text(text):
            rows.append((dept, file_id, name, page, c))
            texts.append(c)
    if not rows:
        raise ValueError("No extractable text (scanned PDF? try OCR first)")
    db.executemany("INSERT INTO chunks(department,file_id,file_name,page,text) VALUES(?,?,?,?,?)", rows)
    mode = "keyword"
    col = _collection(dept)
    if col is not None:
        vecs = embed(texts)
        if vecs:
            try:
                col.add(ids=[f"{file_id}_{i}" for i in range(len(texts))], documents=texts, embeddings=vecs,
                        metadatas=[{"file_id": file_id, "file": name, "page": r[3]} for r in rows])
                mode = "vector+keyword"
            except Exception:
                pass
    return {"chunks": len(rows), "pages": len(pages), "index": mode, "preview": texts[0][:600]}


def delete_file(dept: str, file_id: int) -> None:
    db.execute("DELETE FROM chunks WHERE file_id=?", (file_id,))
    col = _collection(dept)
    if col is not None:
        try:
            col.delete(where={"file_id": file_id})
        except Exception:
            pass


def search(dept: str, query: str, k: int = 5) -> list[dict]:
    kw = bm25(dept, query, k)
    col = _collection(dept)
    if col is None:
        return kw
    try:
        q = embed([query])
        if not q:
            return kw
        res = col.query(query_embeddings=q, n_results=k)
        vec = [{"file_name": m["file"], "page": m["page"], "text": d, "file_id": m["file_id"]}
               for d, m in zip(res["documents"][0], res["metadatas"][0])]
    except Exception:
        return kw
    scores: dict[str, float] = {}
    by_key: dict[str, dict] = {}
    for ranked in (kw, vec):  # reciprocal rank fusion
        for i, r in enumerate(ranked):
            key = f"{r['file_id']}:{r['text'][:60]}"
            by_key[key] = r
            scores[key] = scores.get(key, 0) + 1 / (60 + i)
    return [by_key[x] for x in sorted(scores, key=scores.get, reverse=True)[:k]]
