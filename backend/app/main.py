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
    return {"ok": True, "app": "sanbula"}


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
    if body.role == "manager" and body.department not in config.departments():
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
    """Is an AI model configured? (shown as a banner in the UI)"""
    if p.name == "mock":
        return {"ok": False, "reason": "demo"}
    key = getattr(p, "key", "")
    return {"ok": bool(key), "reason": "" if key else "no_key"}


def _key_hint(key: str) -> str:
    return ("•••• " + key[-4:]) if key else ""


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
    depts = [d for d in config.departments().values() if user["role"] == "admin" or d["id"] == user["department"]]
    llm = {"provider": p.name, "model": p.model, "is_cloud": p.is_cloud, **llm_status(p)}
    if user["role"] == "admin" and p.name == "gemini":
        llm["key_hint"] = _key_hint(getattr(p, "key", ""))  # never the key itself
    return {
        "user": user, "currency": config.current_currency(), "currencies": list(config.CURRENCIES), "departments": depts,
        "llm": llm, "icons": ICONS,
        "limits": {"max_upload_mb": config.MAX_UPLOAD_MB, "extensions": sorted(TABLE_EXT | DOC_EXT)},
    }


# ------------------------------------------------------------------ first-run setup (only while no user exists)
def _needs_setup() -> bool:
    return not db.one("SELECT id FROM users LIMIT 1")


@app.get("/api/setup")
def setup_status():
    return {"needs_setup": _needs_setup(), "currencies": list(config.CURRENCIES), "default_model": config.GEMINI_MODEL}


class KeyIn(BaseModel):
    api_key: str = Field(min_length=10, max_length=200)
    model: str | None = Field(default=None, max_length=80, pattern=r"^[\w.\-]+$")


def _check_key(key: str, model: str = "") -> None:
    from .llm.providers import check_gemini_key
    ok, reason = check_gemini_key(key, model)
    if not ok:
        raise HTTPException(400, reason)  # the UI translates: invalid_key | bad_model | offline | error


def _optional_user(request: Request) -> dict | None:
    try:
        return current_user(request)
    except HTTPException:
        return None


@app.post("/api/setup/test-key")
def test_key(body: KeyIn, request: Request):
    """Checks a Gemini key: open during first-run setup, admins only afterwards."""
    if not _needs_setup():
        u = _optional_user(request)
        if not u or u["role"] != "admin":
            raise HTTPException(403, "Admins only")
    _check_key(body.api_key, body.model or "")
    return {"ok": True}


class SetupIn(BaseModel):
    username: str = Field(min_length=3, max_length=64, pattern=r"^[\w.\-]+$")
    password: str = Field(min_length=8, max_length=256)
    api_key: str | None = Field(default=None, max_length=200)
    currency: str = Field(default="SAR", pattern="^(SAR|EGP|USD|NONE)$")


@app.post("/api/setup")
def setup(body: SetupIn):
    if not _needs_setup():
        raise HTTPException(409, "Setup is already done")
    key = (body.api_key or "").strip()
    if key:
        _check_key(key)
    uid = db.execute("INSERT INTO users(username,password_hash,role,department,created_at) VALUES(?,?,?,?,?)",
                     (body.username, auth.hash_password(body.password), "admin", None, time.time()))
    if db.one("SELECT COUNT(*) AS n FROM users")["n"] > 1:  # two setups at the same moment: keep the first
        db.execute("DELETE FROM users WHERE id=?", (uid,))
        raise HTTPException(409, "Setup is already done")
    if key:
        db.set_setting("gemini_api_key", key)
    db.set_setting("currency", body.currency)
    return {"token": auth.make_token(uid), "user": {"id": uid, "username": body.username, "role": "admin", "department": None}}


class AiIn(BaseModel):
    api_key: str | None = Field(default=None, max_length=200)
    model: str | None = Field(default=None, max_length=80, pattern=r"^[\w.\-]*$")


@app.put("/api/settings/ai")
def update_ai(body: AiIn, _: dict = Depends(require_admin)):
    key = (body.api_key or "").strip() or config.gemini_key()
    model = (body.model or "").strip() or config.gemini_model()
    if not key:
        raise HTTPException(400, "invalid_key")
    _check_key(key, model)
    if (body.api_key or "").strip():
        db.set_setting("gemini_api_key", key)
    if body.model is not None:
        db.set_setting("gemini_model", (body.model or "").strip() or config.GEMINI_MODEL)
    return {"ok": True, "key_hint": _key_hint(key), "model": config.gemini_model()}


# ------------------------------------------------------------------ departments (admin screen)
ICONS = ["wallet", "factory", "cart", "box", "users", "coins", "badge", "truck", "chart", "store", "wheat", "layers"]


def _dept_counts(dept_id: str) -> dict:
    n = lambda sql: db.one(sql, (dept_id,))["n"]  # noqa: E731
    return {"files": n("SELECT COUNT(*) AS n FROM files WHERE department=?"), "chats": n("SELECT COUNT(*) AS n FROM conversations WHERE department=?"),
            "users": n("SELECT COUNT(*) AS n FROM users WHERE department=?")}


@app.get("/api/admin/departments")
def admin_departments(_: dict = Depends(require_admin)):
    return [{**{k: v for k, v in d.items() if k not in ("kpis", "glossary")}, "has_kpis": bool(d["kpis"]), **_dept_counts(d["id"])}
            for d in config.all_departments()]


class Bi(BaseModel):
    ar: str = Field(default="", max_length=300)
    en: str = Field(default="", max_length=300)


class BiList(BaseModel):
    ar: list[str] = Field(default_factory=list, max_length=8)
    en: list[str] = Field(default_factory=list, max_length=8)


class DeptIn(BaseModel):
    name: Bi
    description: Bi = Bi()
    icon: str = "layers"
    starters: BiList = BiList()
    enabled: bool = True


def _clean_dept(body: DeptIn) -> dict:
    if not (body.name.ar.strip() or body.name.en.strip()):
        raise HTTPException(422, "name_required")
    return {"name": body.name.model_dump(), "description": body.description.model_dump(), "icon": body.icon if body.icon in ICONS else "layers",
            "starters": {k: [q.strip()[:200] for q in v if q.strip()] for k, v in body.starters.model_dump().items()}, "enabled": body.enabled}


def _ensure_one_enabled(items: list[dict]) -> None:
    if not any(d["enabled"] for d in items):
        raise HTTPException(400, "last_department")


@app.post("/api/admin/departments")
def add_department(body: DeptIn, _: dict = Depends(require_admin)):
    items = config.all_departments()
    base = re.sub(r"[^a-z0-9]+", "_", body.name.en.lower()).strip("_")[:30] or "dept"
    did, i = base, 2
    while any(d["id"] == did for d in items):
        did, i = f"{base}_{i}", i + 1
    items.append({"id": did, "kpis": [], "glossary": {}, **_clean_dept(body)})
    config.save_departments(items)
    return {"id": did}


@app.put("/api/admin/departments/{dept_id}")
def edit_department(dept_id: str, body: DeptIn, _: dict = Depends(require_admin)):
    items = config.all_departments()
    d = next((x for x in items if x["id"] == dept_id), None)
    if not d:
        raise HTTPException(404, "Unknown department")
    d.update(_clean_dept(body))  # KPI rules and glossary are kept as they are
    _ensure_one_enabled(items)
    config.save_departments(items)
    return {"ok": True}


class OrderIn(BaseModel):
    ids: list[str] = Field(max_length=100)


@app.put("/api/admin/departments-order")
def order_departments(body: OrderIn, _: dict = Depends(require_admin)):
    items = config.all_departments()
    pos = {d: i for i, d in enumerate(body.ids)}
    items.sort(key=lambda d: pos.get(d["id"], len(pos)))
    config.save_departments(items)
    return {"ok": True}


@app.delete("/api/admin/departments/{dept_id}")
def delete_department(dept_id: str, _: dict = Depends(require_admin)):
    """Deletes the department with its files and chats; its managers lose access (they stay, without a department)."""
    items = config.all_departments()
    if not any(d["id"] == dept_id for d in items):
        raise HTTPException(404, "Unknown department")
    rest = [d for d in items if d["id"] != dept_id]
    _ensure_one_enabled(rest)
    for f in db.query("SELECT * FROM files WHERE department=?", (dept_id,)):
        _remove_file(f)
    for c in db.query("SELECT id FROM conversations WHERE department=?", (dept_id,)):
        db.execute("DELETE FROM messages WHERE conversation_id=?", (c["id"],))
    db.execute("DELETE FROM conversations WHERE department=?", (dept_id,))
    db.execute("UPDATE users SET department=NULL WHERE department=?", (dept_id,))
    config.save_departments(rest)
    return {"ok": True}


# ------------------------------------------------------------------ users (admin screen)
@app.delete("/api/users/{user_id}")
def delete_user(user_id: int, me: dict = Depends(require_admin)):
    if user_id == me["id"]:
        raise HTTPException(400, "You cannot delete your own account")
    if not db.one("SELECT id FROM users WHERE id=?", (user_id,)):
        raise HTTPException(404, "User not found")
    for c in db.query("SELECT id FROM conversations WHERE user_id=?", (user_id,)):
        db.execute("DELETE FROM messages WHERE conversation_id=?", (c["id"],))
    db.execute("DELETE FROM conversations WHERE user_id=?", (user_id,))
    db.execute("DELETE FROM users WHERE id=?", (user_id,))
    return {"ok": True}


class ResetPwIn(BaseModel):
    password: str = Field(min_length=8, max_length=256)


@app.put("/api/users/{user_id}/password")
def reset_user_password(user_id: int, body: ResetPwIn, _: dict = Depends(require_admin)):
    if not db.one("SELECT id FROM users WHERE id=?", (user_id,)):
        raise HTTPException(404, "User not found")
    db.execute("UPDATE users SET password_hash=? WHERE id=?", (auth.hash_password(body.password), user_id))
    return {"ok": True}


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
    _remove_file(row)
    return {"ok": True}


def _remove_file(row: dict) -> None:
    rag.delete_file(row["department"], row["id"])
    Path(row["stored_path"]).unlink(missing_ok=True)
    Path(row["stored_path"] + ".cache.pkl").unlink(missing_ok=True)
    db.delete_blob(row["id"])
    db.execute("DELETE FROM files WHERE id=?", (row["id"],))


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


# ------------------------------------------------------------------ web UI (the built frontend), so a local install needs no Node.js
DIST = config.ROOT / "frontend" / "dist"
if (DIST / "index.html").is_file():
    from fastapi.responses import FileResponse

    @app.get("/{path:path}", include_in_schema=False)
    def web(path: str):
        if path.startswith("api/"):
            raise HTTPException(404, "Not found")
        f = (DIST / path).resolve()
        if path and f.is_file() and f.is_relative_to(DIST.resolve()):
            return FileResponse(f)
        return FileResponse(DIST / "index.html", headers={"Cache-Control": "no-cache"})
