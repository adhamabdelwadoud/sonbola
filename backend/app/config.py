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
ADMIN_PASSWORD = env("ADMIN_PASSWORD", "")  # empty = the first admin is created in the setup wizard
RESET_ADMIN_PASSWORD = env("RESET_ADMIN_PASSWORD", "").lower() in ("1", "true", "yes")  # one-time: admin password := ADMIN_PASSWORD
MAX_UPLOAD_MB = int(env("MAX_UPLOAD_MB", "4" if ON_VERCEL else "25"))
CORS_ORIGIN_REGEX = env("CORS_ORIGIN_REGEX")  # e.g. https://.*\.vercel\.app to also allow Vercel preview URLs
CORS_ORIGINS = [o.strip() for o in env("CORS_ORIGINS", "http://localhost:5173,http://localhost:3000").split(",") if o.strip()]

# ---- LLM: Google Gemini. The key is normally entered in the app (setup wizard / Settings) and kept in the DB;
# GEMINI_API_KEY in .env is only a fallback (servers). LLM_PROVIDER=mock is for tests; groq/anthropic remain as env-only options.
LLM_PROVIDER = env("LLM_PROVIDER", "gemini").lower()
GEMINI_API_KEY = env("GEMINI_API_KEY")
GEMINI_MODEL = env("GEMINI_MODEL", "gemini-3.5-flash-lite")
GROQ_API_KEY = env("GROQ_API_KEY")
GROQ_MODEL = env("GROQ_MODEL", "llama-3.3-70b-versatile")
ANTHROPIC_API_KEY = env("ANTHROPIC_API_KEY")
ANTHROPIC_MODEL = env("ANTHROPIC_MODEL", "claude-sonnet-5-5")
CLOUD_PROVIDERS = {"gemini", "groq", "anthropic"}


def gemini_key() -> str:
    from . import db
    return db.get_setting("gemini_api_key") or GEMINI_API_KEY


def gemini_model() -> str:
    from . import db
    return db.get_setting("gemini_model") or GEMINI_MODEL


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


# ---- departments: config/departments.json holds the defaults; once an admin edits them in the app the whole list lives in the DB
def normalize_department(d: dict) -> dict:
    name = d.get("name") or {}
    desc = d.get("description") or {}
    st = d.get("starters") or {}
    ar_name = (name.get("ar") or name.get("en") or d["id"]).strip()
    return {"id": d["id"], "icon": d.get("icon") or "layers", "enabled": d.get("enabled", True) is not False,
            "name": {"ar": ar_name, "en": (name.get("en") or ar_name).strip()},
            "description": {"ar": (desc.get("ar") or desc.get("en") or "").strip(), "en": (desc.get("en") or desc.get("ar") or "").strip()},
            "starters": {"ar": [q for q in st.get("ar", []) if q.strip()], "en": [q for q in st.get("en", []) if q.strip()]},
            "kpis": d.get("kpis") or [], "glossary": d.get("glossary") or {}}


def all_departments() -> list[dict]:
    """Every department in display order, including disabled ones (admin screen)."""
    from . import db
    raw = db.get_setting("departments")
    items = json.loads(raw) if raw else load_departments_config()["departments"]
    return [normalize_department(d) for d in items]


def save_departments(items: list[dict]) -> None:
    from . import db
    db.set_setting("departments", json.dumps([normalize_department(d) for d in items], ensure_ascii=False))


def departments() -> dict[str, dict]:
    """Enabled departments by id, in display order."""
    return {d["id"]: d for d in all_departments() if d["enabled"]}
