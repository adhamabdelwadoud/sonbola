"""Central settings (from .env) and the department configuration file."""
import json
import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env")


def env(key: str, default: str = "") -> str:
    return os.getenv(key, default)


ON_VERCEL = bool(os.getenv("VERCEL"))  # serverless: only /tmp is writable, the request body is capped at 4.5 MB
DATA_DIR = Path(env("DATA_DIR", "/tmp/sanbula" if ON_VERCEL else str(ROOT / "data")))
UPLOAD_DIR = DATA_DIR / "uploads"
DATABASE_URL = env("DATABASE_URL", "")  # empty = local SQLite in DATA_DIR; postgres://... = cloud DB (e.g. Neon free)
DATA_DIR.mkdir(parents=True, exist_ok=True)
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

APP_ENV = env("APP_ENV", "development").lower()  # set APP_ENV=production when deployed
SECRET_KEY = env("SECRET_KEY", "")  # empty = generated once and kept in the database (db.init_db)
ADMIN_USER = env("ADMIN_USER", "admin")
ADMIN_PASSWORD = env("ADMIN_PASSWORD", "admin123")
RESET_ADMIN_PASSWORD = env("RESET_ADMIN_PASSWORD", "").lower() in ("1", "true", "yes")  # one-time: admin password := ADMIN_PASSWORD
MAX_UPLOAD_MB = int(env("MAX_UPLOAD_MB", "4" if ON_VERCEL else "25"))
CORS_ORIGIN_REGEX = env("CORS_ORIGIN_REGEX")  # e.g. https://.*\.vercel\.app to also allow Vercel preview URLs
CORS_ORIGINS = [o.strip() for o in env("CORS_ORIGINS", "http://localhost:5173,http://localhost:3000").split(",") if o.strip()]

# ---- LLM: ONE setting to switch: LLM_PROVIDER = ollama | gemini | groq | anthropic | mock
LLM_PROVIDER = env("LLM_PROVIDER", "ollama").lower()
OLLAMA_URL = env("OLLAMA_URL", "http://localhost:11434")
OLLAMA_MODEL = env("OLLAMA_MODEL", "qwen2.5:7b")
OLLAMA_THINK = env("OLLAMA_THINK").lower()  # "false" disables reasoning tokens (much faster on CPU); empty = model default
OLLAMA_API_KEY = env("OLLAMA_API_KEY")  # only for calling https://ollama.com directly (cloud); not needed after `ollama signin`
OLLAMA_EMBED_MODEL = env("OLLAMA_EMBED_MODEL", "nomic-embed-text")
GEMINI_API_KEY = env("GEMINI_API_KEY")
GEMINI_MODEL = env("GEMINI_MODEL", "gemini-3.5-flash-lite")
GROQ_API_KEY = env("GROQ_API_KEY")
GROQ_MODEL = env("GROQ_MODEL", "llama-3.3-70b-versatile")
ANTHROPIC_API_KEY = env("ANTHROPIC_API_KEY")
ANTHROPIC_MODEL = env("ANTHROPIC_MODEL", "claude-sonnet-5-5")
CLOUD_PROVIDERS = {"gemini", "groq", "anthropic"}

DEPARTMENTS_FILE = Path(env("DEPARTMENTS_FILE", str(ROOT / "config" / "departments.json")))


def assert_production_safe() -> None:
    """Refuse to start a public deployment with default credentials."""
    if APP_ENV != "production":
        return
    bad = []
    if SECRET_KEY and (len(SECRET_KEY) < 24 or SECRET_KEY.startswith("change-me")):  # empty is fine: auto-generated
        bad.append("SECRET_KEY (min 24 random chars)")
    if ADMIN_PASSWORD in ("", "admin123") or ADMIN_PASSWORD.startswith("change-me") or len(ADMIN_PASSWORD) < 10:
        bad.append("ADMIN_PASSWORD (min 10 chars, not the default)")
    if LLM_PROVIDER == "mock":
        bad.append("LLM_PROVIDER (mock is for tests only)")
    if bad:
        raise RuntimeError("Unsafe production config. Set: " + ", ".join(bad))


def load_departments_config() -> dict:
    with open(DEPARTMENTS_FILE, encoding="utf-8") as f:
        return json.load(f)


_cfg = load_departments_config()
CURRENCIES = {  # code -> (Arabic, English); NONE = show amounts without a currency
    "SAR": ("ريال سعودي", "Saudi riyal"), "EGP": ("جنيه مصري", "Egyptian pound"), "USD": ("دولار أمريكي", "US dollar"), "NONE": ("بدون عملة", "No currency")}
CURRENCY = env("CURRENCY", _cfg.get("currency", "SAR")).upper()  # default only; admins change it in Settings (stored in the DB)
if CURRENCY not in CURRENCIES:
    CURRENCY = "SAR"


def current_currency() -> str:
    from . import db
    c = (db.get_setting("currency") or CURRENCY).upper()
    return c if c in CURRENCIES else "SAR"
DEPARTMENTS: dict[str, dict] = {d["id"]: d for d in _cfg["departments"]}


def reload_departments() -> None:
    global DEPARTMENTS
    DEPARTMENTS = {d["id"]: d for d in load_departments_config()["departments"]}
