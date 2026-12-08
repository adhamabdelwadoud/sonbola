"""Sanbula API (FastAPI). Run: uvicorn app.main:app --reload --port 8000  (from backend/)"""
import asyncio
import json
import re
import time
import uuid
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, File, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from . import agent, auth, config, db, rag
from .auth import check_dept, current_user, require_admin
from .datasets import DOC_EXT, TABLE_EXT, prepare, profile, read_tables, safe_name


@asynccontextmanager
async def lifespan(app: FastAPI):
    config.assert_production_safe()
    db.init_db()
    yield


app = FastAPI(title="Sanbula – Alwafra Bakery", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=config.CORS_ORIGINS, allow_origin_regex=config.CORS_ORIGIN_REGEX or None, allow_credentials=True, allow_methods=["*"], allow_headers=["*"])


def sse(gen):
    async def body():
        async for ev in gen:
            yield f"data: {json.dumps(ev, ensure_ascii=False)}\n\n"

    return StreamingResponse(body(), media_type="text/event-stream", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


# ------------------------------------------------------------------ auth
class LoginIn(BaseModel):
    username: str = Field(max_length=64)
    password: str = Field(max_length=256)


_FAILS: dict[str, list[float]] = {}


@app.get("/api/health")
def health():
    return {"ok": True}


@app.post("/api/auth/login")
def login(body: LoginIn, request: Request):
    key = f"{request.client.host if request.client else '?'}|{body.username.strip().lower()}"
    recent = [t for t in _FAILS.get(key, []) if time.time() - t < 300]
    if len(recent) >= 5:  # brute-force protection: 5 failures / 5 minutes
        raise HTTPException(429, "Too many failed attempts. Try again in a few minutes.")
    u = db.one("SELECT * FROM users WHERE username=?", (body.username.strip(),))
    if not u or not auth.verify_password(body.password, u["password_hash"]):
        _FAILS[key] = recent + [time.time()]
        raise HTTPException(401, "Invalid username or password")
    _FAILS.pop(key, None)
    return {"token": auth.make_token(u["id"]), "user": {"id": u["id"], "username": u["username"], "role": u["role"], "department": u["department"]}}


class UserIn(BaseModel):
    username: str = Field(min_length=3, max_length=64, pattern=r"^[\w.\-]+$")
    password: str = Field(min_length=6, max_length=256)
    role: str = Field(pattern="^(admin|manager)$")
    department: str | None = None


@app.post("/api/users")
def create_user(body: UserIn, _: dict = Depends(require_admin)):
    if body.role == "manager" and body.department not in config.DEPARTMENTS:
        raise HTTPException(400, "Managers need a valid department")
    if db.one("SELECT id FROM users WHERE username=?", (body.username,)):
        raise HTTPException(409, "Username already exists")
    uid = db.execute("INSERT INTO users(username,password_hash,role,department,created_at) VALUES(?,?,?,?,?)",
                     (body.username, auth.hash_password(body.password), body.role, body.department if body.role == "manager" else None, time.time()))
    return {"id": uid}


class PasswordIn(BaseModel):
    current: str = Field(min_length=1, max_length=256)
    new: str = Field(min_length=8, max_length=256)


@app.put("/api/me/password")
def change_password(body: PasswordIn, user: dict = Depends(current_user)):
    u = db.one("SELECT * FROM users WHERE id=?", (user["id"],))
    if not auth.verify_password(body.current, u["password_hash"]):
        raise HTTPException(400, "Current password is wrong")
    db.execute("UPDATE users SET password_hash=? WHERE id=?", (auth.hash_password(body.new), user["id"]))
    return {"ok": True}


@app.get("/api/users")
def list_users(_: dict = Depends(require_admin)):
    return db.query("SELECT id,username,role,department FROM users ORDER BY id")


def llm_status(p) -> dict:
    """Is an AI model actually reachable? (shown as a banner in the UI)"""
    import httpx
    if p.name == "mock":
        return {"ok": False, "reason": "demo"}
    if p.name == "ollama" and "ollama.com" in config.OLLAMA_URL:  # Ollama cloud: a key is all that is needed
        return {"ok": bool(config.OLLAMA_API_KEY), "reason": "" if config.OLLAMA_API_KEY else "no_key"}
    if p.name == "ollama":
        try:
            hdr = {"Authorization": f"Bearer {config.OLLAMA_API_KEY}"} if config.OLLAMA_API_KEY else {}
            tags = httpx.get(f"{config.OLLAMA_URL}/api/tags", headers=hdr, timeout=2).json().get("models", [])
            names = [m["name"] for m in tags]
            if not any(n == p.model or n.split(":")[0] == p.model.split(":")[0] for n in names):
                return {"ok": False, "reason": "model_missing"}
            return {"ok": True}
        except Exception:
            return {"ok": False, "reason": "ollama_down"}
    key = {"gemini": config.GEMINI_API_KEY, "groq": config.GROQ_API_KEY, "anthropic": config.ANTHROPIC_API_KEY}.get(p.name)
    return {"ok": bool(key), "reason": "" if key else "no_key"}


class SettingsIn(BaseModel):
    currency: str = Field(pattern="^(SAR|EGP|USD|NONE)$")


@app.put("/api/settings")
def update_settings(body: SettingsIn, user: dict = Depends(require_admin)):
    db.set_setting("currency", body.currency)
    return {"currency": config.current_currency()}


@app.get("/api/config")
def get_config(user: dict = Depends(current_user)):
    from .llm import get_provider
    p = get_provider()
    depts = [d for d in config.DEPARTMENTS.values() if user["role"] == "admin" or d["id"] == user["department"]]
    return {
        "user": user, "currency": config.current_currency(), "currencies": list(config.CURRENCIES), "departments": depts,
        "llm": {"provider": p.name, "model": p.model, "is_cloud": p.is_cloud, **llm_status(p)},
        "limits": {"max_upload_mb": config.MAX_UPLOAD_MB, "extensions": sorted(TABLE_EXT | DOC_EXT)},
    }


# ------------------------------------------------------------------ files
MAGIC = {".pdf": (b"%PDF",), ".xlsx": (b"PK",), ".docx": (b"PK",), ".xls": (b"\xd0\xcf\x11\xe0",)}


def _public_file(r: dict) -> dict:
    meta = json.loads(r["meta"] or "{}")
    return {"id": r["id"], "name": r["name"], "kind": r["kind"], "size": r["size"], "created_at": r["created_at"],
            "rows": sum(d["profile"]["rows"] for d in meta.get("datasets", [])) if r["kind"] == "table" else None,
            "chunks": meta.get("chunks"), "datasets": [d["name"] for d in meta.get("datasets", [])]}


@app.get("/api/departments/{dept}/files")
def list_files(dept: str, user: dict = Depends(current_user)):
    check_dept(user, dept)
    return [_public_file(r) for r in db.query("SELECT * FROM files WHERE department=? ORDER BY id DESC", (dept,))]


def _process_upload(dept: str, user_id: int, filename: str, data: bytes) -> dict:
    ext = Path(filename).suffix.lower()
    if ext not in TABLE_EXT | DOC_EXT:
        raise HTTPException(415, f"Unsupported file type '{ext}'. Allowed: {sorted(TABLE_EXT | DOC_EXT)}")
    if len(data) > config.MAX_UPLOAD_MB * 1024 * 1024:
        raise HTTPException(413, f"File larger than {config.MAX_UPLOAD_MB} MB")
    if not data:
        raise HTTPException(400, "Empty file")
    if ext in MAGIC and not data.startswith(MAGIC[ext]):
        raise HTTPException(415, f"File content does not look like a real {ext} file")
    clean = re.sub(r"[^\w.\- ]+", "_", Path(filename).name, flags=re.UNICODE)[:120] or "file"
    folder = config.UPLOAD_DIR / dept
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{uuid.uuid4().hex[:8]}_{clean}"
    path.write_bytes(data)
    kind = "table" if ext in TABLE_EXT else "doc"
    meta: dict = {}
    try:
        if kind == "table":
            taken = {d["name"] for r in db.query("SELECT meta FROM files WHERE department=? AND kind='table'", (dept,)) for d in json.loads(r["meta"] or "{}").get("datasets", [])}
            tabs = read_tables(path)
            if not tabs:
                raise ValueError("No data found in file")
            meta["datasets"] = []
            for sheet, tdf in tabs:
                base = safe_name(sheet) if sheet and len(tabs) > 1 else safe_name(Path(clean).stem)
                name, i = base, 2
                while name in taken:
                    name, i = f"{base}_{i}", i + 1
                taken.add(name)
                df = prepare(tdf)
                meta["datasets"].append({"name": name, "sheet": sheet, "profile": profile(df, name)})
        fid = db.execute("INSERT INTO files(department,name,stored_path,kind,size,meta,uploaded_by,created_at) VALUES(?,?,?,?,?,?,?,?)",
                         (dept, clean, str(path), kind, len(data), "{}", user_id, time.time()))
        db.save_blob(fid, data)  # the DB keeps the bytes: free hosts wipe their disk on restart
        if kind == "doc":
            meta.update(rag.index_file(dept, fid, clean, str(path)))
        db.execute("UPDATE files SET meta=? WHERE id=?", (json.dumps(meta, ensure_ascii=False, default=str), fid))
    except HTTPException:
        path.unlink(missing_ok=True)
        raise
    except Exception as e:  # noqa: BLE001
        path.unlink(missing_ok=True)
        row = db.one("SELECT id FROM files WHERE stored_path=?", (str(path),))
        if row:
            rag.delete_file(dept, row["id"])
            db.delete_blob(row["id"])
            db.execute("DELETE FROM files WHERE id=?", (row["id"],))
        raise HTTPException(422, f"Could not read '{clean}': {e}") from e
    return _public_file(db.one("SELECT * FROM files WHERE id=?", (fid,)))


@app.post("/api/departments/{dept}/files")
async def upload_files(dept: str, files: list[UploadFile] = File(...), user: dict = Depends(current_user)):
    check_dept(user, dept)
    saved, errors = [], []
    for f in files:
        data = await f.read(config.MAX_UPLOAD_MB * 1024 * 1024 + 1)
        try:
            saved.append(await asyncio.to_thread(_process_upload, dept, user["id"], f.filename or "file", data))
        except HTTPException as e:
            errors.append({"name": f.filename, "error": e.detail})
    if not saved and errors:
        raise HTTPException(422, "; ".join(f"{e['name']}: {e['error']}" for e in errors))
    return {"files": saved, "errors": errors}


@app.delete("/api/departments/{dept}/files/{file_id}")
def delete_file(dept: str, file_id: int, user: dict = Depends(current_user)):
    check_dept(user, dept)
    row = db.one("SELECT * FROM files WHERE id=? AND department=?", (file_id, dept))
    if not row:
        raise HTTPException(404, "File not found")
    rag.delete_file(dept, file_id)
    Path(row["stored_path"]).unlink(missing_ok=True)
    Path(row["stored_path"] + ".cache.pkl").unlink(missing_ok=True)
    db.delete_blob(file_id)
    db.execute("DELETE FROM files WHERE id=?", (file_id,))
    return {"ok": True}


# ------------------------------------------------------------------ conversations
def _own_conv(conv_id: int, user: dict) -> dict:
    c = db.one("SELECT * FROM conversations WHERE id=?", (conv_id,))
    if not c or c["user_id"] != user["id"]:  # conversations are private to their owner
        raise HTTPException(404, "Conversation not found")
    check_dept(user, c["department"])
    return c


class ConvIn(BaseModel):
    department: str
    title: str | None = Field(default=None, max_length=120)


@app.get("/api/conversations")
def list_convs(dept: str, user: dict = Depends(current_user)):
    check_dept(user, dept)
    return db.query("SELECT id,title,updated_at FROM conversations WHERE user_id=? AND department=? ORDER BY updated_at DESC LIMIT 60", (user["id"], dept))


@app.post("/api/conversations")
def create_conv(body: ConvIn, user: dict = Depends(current_user)):
    check_dept(user, body.department)
    now = time.time()
    cid = db.execute("INSERT INTO conversations(user_id,department,title,created_at,updated_at) VALUES(?,?,?,?,?)",
                     (user["id"], body.department, body.title or "", now, now))
    return {"id": cid}


@app.get("/api/conversations/{conv_id}/messages")
def conv_messages(conv_id: int, user: dict = Depends(current_user)):
    _own_conv(conv_id, user)
    return db.get_messages(conv_id)


class RenameIn(BaseModel):
    title: str = Field(min_length=1, max_length=120)


@app.patch("/api/conversations/{conv_id}")
def rename_conv(conv_id: int, body: RenameIn, user: dict = Depends(current_user)):
    _own_conv(conv_id, user)  # only the owner can rename
    title = " ".join(body.title.split())  # trim + collapse whitespace/newlines
    if not title:
        raise HTTPException(422, "Title cannot be empty")
    db.execute("UPDATE conversations SET title=? WHERE id=?", (title, conv_id))
    return {"id": conv_id, "title": title}


@app.delete("/api/conversations/{conv_id}")
def delete_conv(conv_id: int, user: dict = Depends(current_user)):
    _own_conv(conv_id, user)
    db.execute("DELETE FROM messages WHERE conversation_id=?", (conv_id,))
    db.execute("DELETE FROM conversations WHERE id=?", (conv_id,))
    return {"ok": True}


class ChatIn(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    lang: str = Field(default="ar", pattern="^(ar|en)$")


@app.post("/api/conversations/{conv_id}/chat")
async def chat(conv_id: int, body: ChatIn, user: dict = Depends(current_user)):
    c = _own_conv(conv_id, user)
    if not c["title"]:
        db.execute("UPDATE conversations SET title=? WHERE id=?", (body.message.strip()[:60], conv_id))
    db.add_message(conv_id, "user", [{"type": "markdown", "text": body.message.strip()}])
    return sse(agent.chat_stream(c["department"], conv_id, body.message.strip(), body.lang))


class InsightsIn(BaseModel):
    file_ids: list[int] = Field(min_length=1, max_length=20)
    lang: str = Field(default="ar", pattern="^(ar|en)$")


@app.post("/api/conversations/{conv_id}/insights")
async def insights(conv_id: int, body: InsightsIn, user: dict = Depends(current_user)):
    c = _own_conv(conv_id, user)
    rows = db.query(f"SELECT name FROM files WHERE department=? AND id IN ({','.join('?' * len(body.file_ids))})", (c["department"], *body.file_ids))
    if not rows:
        raise HTTPException(404, "Files not found in this department")
    if not c["title"]:
        db.execute("UPDATE conversations SET title=? WHERE id=?", ("، ".join(Path(r["name"]).stem for r in rows)[:60], conv_id))
    db.add_message(conv_id, "user", [{"type": "files", "files": [r["name"] for r in rows]}], kind="upload")
    return sse(agent.insights_stream(c["department"], conv_id, body.file_ids, body.lang))
