"""Storage: users, conversations, messages, files (+ their bytes), chunks, settings.
SQLite by default (local); Postgres when DATABASE_URL is set (free cloud DB such as Neon, so data survives
restarts of free hosts whose disk is wiped). All SQL is written once with "?" placeholders."""
import json
import re
import sqlite3
import time
from contextlib import closing
from pathlib import Path

from . import config

PG = config.DATABASE_URL.startswith(("postgres://", "postgresql://"))

_TABLES = """
CREATE TABLE IF NOT EXISTS users(
  id {pk}, username TEXT UNIQUE NOT NULL, password_hash TEXT NOT NULL,
  role TEXT NOT NULL DEFAULT 'manager', department TEXT, created_at {ts});
CREATE TABLE IF NOT EXISTS conversations(
  id {pk}, user_id BIGINT NOT NULL, department TEXT NOT NULL,
  title TEXT, created_at {ts}, updated_at {ts});
CREATE TABLE IF NOT EXISTS messages(
  id {pk}, conversation_id BIGINT NOT NULL, role TEXT NOT NULL,
  content TEXT NOT NULL, kind TEXT DEFAULT 'chat', created_at {ts},
  FOREIGN KEY(conversation_id) REFERENCES conversations(id) ON DELETE CASCADE);
CREATE TABLE IF NOT EXISTS files(
  id {pk}, department TEXT NOT NULL, name TEXT NOT NULL, stored_path TEXT NOT NULL,
  kind TEXT NOT NULL, size BIGINT, meta TEXT, uploaded_by BIGINT, created_at {ts});
CREATE TABLE IF NOT EXISTS blobs(file_id BIGINT PRIMARY KEY, data {blob} NOT NULL);
CREATE TABLE IF NOT EXISTS chunks(
  id {pk}, department TEXT NOT NULL, file_id BIGINT NOT NULL,
  file_name TEXT, page INTEGER, text TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT);
CREATE INDEX IF NOT EXISTS idx_chunks_dept ON chunks(department);
CREATE INDEX IF NOT EXISTS idx_msgs_conv ON messages(conversation_id);
"""
if PG:
    SCHEMA = _TABLES.format(pk="BIGSERIAL PRIMARY KEY", ts="DOUBLE PRECISION", blob="BYTEA")
else:
    SCHEMA = _TABLES.format(pk="INTEGER PRIMARY KEY", ts="REAL", blob="BLOB")

_pool = None


def _pg():
    global _pool
    if _pool is None:
        from psycopg.rows import dict_row
        from psycopg_pool import ConnectionPool
        # cloud DBs drop idle connections: check each one before use; small pool for free tiers.
        # prepare_threshold=None: no server-side prepared statements (safe behind PgBouncer / Neon's pooled endpoint)
        _pool = ConnectionPool(config.DATABASE_URL, min_size=1, max_size=5, kwargs={"row_factory": dict_row, "autocommit": True, "prepare_threshold": None},
                               check=ConnectionPool.check_connection, open=True)
    return _pool.connection()


def _sql(sql: str) -> str:
    return sql.replace("?", "%s") if PG else sql


def _conn() -> sqlite3.Connection:
    c = sqlite3.connect(config.DATA_DIR / "sanbula.db", check_same_thread=False, timeout=30)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA foreign_keys=ON")
    return c


def query(sql: str, params: tuple = ()) -> list[dict]:
    if PG:
        with _pg() as c:
            return list(c.execute(_sql(sql), params).fetchall())
    with closing(_conn()) as c:
        return [dict(r) for r in c.execute(sql, params).fetchall()]


def one(sql: str, params: tuple = ()) -> dict | None:
    rows = query(sql, params)
    return rows[0] if rows else None


_INSERT_WITH_ID = re.compile(r"^\s*INSERT INTO (users|conversations|messages|files|chunks)\b", re.I)


def execute(sql: str, params: tuple = ()) -> int:
    """Run one statement; for an INSERT into a table with an id, return the new id."""
    if PG:
        returning = bool(_INSERT_WITH_ID.match(sql))
        with _pg() as c:
            cur = c.execute(_sql(sql) + (" RETURNING id" if returning else ""), params)
            return cur.fetchone()["id"] if returning else 0
    with closing(_conn()) as c:
        cur = c.execute(sql, params)
        c.commit()
        return cur.lastrowid


def executemany(sql: str, rows: list[tuple]) -> None:
    if PG:
        with _pg() as c, c.cursor() as cur:
            cur.executemany(_sql(sql), rows)
        return
    with closing(_conn()) as c:
        c.executemany(sql, rows)
        c.commit()


def init_db() -> None:
    from .auth import hash_password

    if PG:
        with _pg() as c:
            for stmt in filter(str.strip, SCHEMA.split(";")):
                c.execute(stmt)
    else:
        with closing(_conn()) as c:
            c.executescript(SCHEMA)
            c.commit()
    if not config.SECRET_KEY:  # no key configured: create a random one once and keep it in the DB (survives restarts)
        import secrets
        key = get_setting("secret_key")
        if not key:
            key = secrets.token_hex(32)
            execute("INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO NOTHING", ("secret_key", key))
            key = get_setting("secret_key")  # another worker may have won the race
        config.SECRET_KEY = key
    if not one("SELECT id FROM users LIMIT 1"):
        if not config.ADMIN_PASSWORD:  # normal install: the first admin is created in the setup wizard (see main.setup)
            return
        execute(
            "INSERT INTO users(username,password_hash,role,department,created_at) VALUES(?,?,?,?,?)",
            (config.ADMIN_USER, hash_password(config.ADMIN_PASSWORD), "admin", None, time.time()),
        )
    elif config.RESET_ADMIN_PASSWORD:  # escape hatch for hosts without a shell: set the env var once, restart, remove it
        execute("UPDATE users SET password_hash=? WHERE username=?", (hash_password(config.ADMIN_PASSWORD), config.ADMIN_USER))


# ---- uploaded file bytes: kept in the DB, the local file is only a cache (free hosts wipe their disk)
def save_blob(file_id: int, data: bytes) -> None:
    execute("INSERT INTO blobs(file_id,data) VALUES(?,?) ON CONFLICT(file_id) DO UPDATE SET data=excluded.data", (file_id, data))


def delete_blob(file_id: int) -> None:
    execute("DELETE FROM blobs WHERE file_id=?", (file_id,))


def ensure_local(file_row: dict) -> str:
    """Path of the uploaded file on this machine, restoring it from the DB if the disk was wiped."""
    p = Path(file_row["stored_path"])
    if not p.exists():
        b = one("SELECT data FROM blobs WHERE file_id=?", (file_row["id"],))
        if b:
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(bytes(b["data"]))
    return str(p)


# ---- helpers
def get_setting(key: str, default: str | None = None) -> str | None:
    row = one("SELECT value FROM settings WHERE key=?", (key,))
    return row["value"] if row else default


def set_setting(key: str, value: str) -> None:
    execute("INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (key, value))


def add_message(conv_id: int, role: str, blocks: list, kind: str = "chat") -> int:
    now = time.time()
    mid = execute(
        "INSERT INTO messages(conversation_id,role,content,kind,created_at) VALUES(?,?,?,?,?)",
        (conv_id, role, json.dumps(blocks, ensure_ascii=False), kind, now),
    )
    execute("UPDATE conversations SET updated_at=? WHERE id=?", (now, conv_id))
    return mid


def get_messages(conv_id: int) -> list[dict]:
    rows = query("SELECT * FROM messages WHERE conversation_id=? ORDER BY id", (conv_id,))
    return [
        {"id": r["id"], "role": r["role"], "kind": r["kind"], "blocks": json.loads(r["content"]), "created_at": r["created_at"]}
        for r in rows
    ]


def file_row(r: dict) -> dict:
    r = dict(r)
    r["meta"] = json.loads(r["meta"] or "{}")
    return r
