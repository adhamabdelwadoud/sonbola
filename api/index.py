"""Vercel entry point: the whole FastAPI backend as one Python function (all /api/* requests are routed here)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app import config, db  # noqa: E402
from app.main import app  # noqa: E402,F401  (Vercel serves this ASGI app)

# serverless platforms may skip the ASGI lifespan: make sure checks + tables + admin exist (idempotent)
config.assert_production_safe()
db.init_db()
