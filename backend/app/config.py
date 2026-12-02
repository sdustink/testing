"""Settings, read from environment variables so deployment never needs code edits."""
import os
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
PROJECT_DIR = BACKEND_DIR.parent

MODEL_PATH = Path(os.getenv("NODIABETO_MODEL_PATH", BACKEND_DIR / "models" / "model.pkl"))
DB_PATH = Path(os.getenv("NODIABETO_DB_PATH", BACKEND_DIR / "storage" / "nodiabeto.db"))
FRONTEND_DIR = Path(os.getenv("NODIABETO_FRONTEND_DIR", PROJECT_DIR / "frontend"))

SESSION_COOKIE = "nodiabeto_session"
SESSION_DAYS = int(os.getenv("NODIABETO_SESSION_DAYS", "7"))
# Set to "1" when the site is served over HTTPS (production).
COOKIE_SECURE = os.getenv("NODIABETO_COOKIE_SECURE", "0") == "1"

# Only needed if the frontend is hosted on a different origin than the API,
# e.g. "http://localhost:5500,http://127.0.0.1:5500". Empty = same origin only.
CORS_ORIGINS = [o.strip() for o in os.getenv("NODIABETO_CORS_ORIGINS", "").split(",") if o.strip()]

LOGIN_MAX_FAILURES = 5
LOGIN_WINDOW_SECONDS = 15 * 60
