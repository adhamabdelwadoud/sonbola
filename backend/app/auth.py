"""Password hashing (PBKDF2) + signed bearer tokens (HMAC) + role checks. Stdlib only."""
import base64
import hashlib
import hmac
import json
import os
import time

from fastapi import Depends, HTTPException, Request

from . import config, db

ITER = 200_000
TOKEN_TTL = 7 * 24 * 3600


def hash_password(password: str) -> str:
    salt = os.urandom(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, ITER)
    return f"{ITER}${salt.hex()}${dk.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        it, salt, dk = stored.split("$")
        new = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), int(it))
        return hmac.compare_digest(new.hex(), dk)
    except Exception:
        return False


def _sign(data: bytes) -> str:
    return hmac.new(config.SECRET_KEY.encode(), data, hashlib.sha256).hexdigest()


def make_token(user_id: int) -> str:
    payload = base64.urlsafe_b64encode(json.dumps({"uid": user_id, "exp": time.time() + TOKEN_TTL}).encode())
    return payload.decode() + "." + _sign(payload)


def parse_token(token: str) -> int | None:
    try:
        payload, sig = token.split(".")
        if not hmac.compare_digest(sig, _sign(payload.encode())):
            return None
        data = json.loads(base64.urlsafe_b64decode(payload.encode()))
        return data["uid"] if data["exp"] > time.time() else None
    except Exception:
        return None


def current_user(request: Request) -> dict:
    header = request.headers.get("authorization", "")
    token = header[7:] if header.lower().startswith("bearer ") else request.query_params.get("token", "")
    uid = parse_token(token) if token else None
    user = db.one("SELECT id,username,role,department FROM users WHERE id=?", (uid,)) if uid else None
    if not user:
        raise HTTPException(401, "Not authenticated")
    return user


def require_admin(user: dict = Depends(current_user)) -> dict:
    if user["role"] != "admin":
        raise HTTPException(403, "Admins only")
    return user


def check_dept(user: dict, dept_id: str) -> None:
    if dept_id not in config.departments():
        raise HTTPException(404, "Unknown department")
    if user["role"] != "admin" and user["department"] != dept_id:
        raise HTTPException(403, "No access to this department")
