"""
config.py – Centralised settings loaded from .env
"""
import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

# ── API Keys ──────────────────────────────────────────────────────────────
GOOGLE_MAPS_API_KEY: str = os.getenv("GOOGLE_MAPS_API_KEY", "")
PAGESPEED_API_KEY: str   = os.getenv("PAGESPEED_API_KEY", GOOGLE_MAPS_API_KEY)

# ── Google Sheets ─────────────────────────────────────────────────────────
SERVICE_ACCOUNT_JSON: str = os.getenv("GOOGLE_SERVICE_ACCOUNT_JSON", "credentials/service_account.json")
GOOGLE_SHEET_ID: str      = os.getenv("GOOGLE_SHEET_ID", "")

# ── Search Params ─────────────────────────────────────────────────────────
SEARCH_QUERY: str    = os.getenv("SEARCH_QUERY", "dental clinic")
SEARCH_LOCATION: str = os.getenv("SEARCH_LOCATION", "Baner, Pune")
SEARCH_RADIUS: int   = int(os.getenv("SEARCH_RADIUS", "3000"))
MAX_RESULTS: int     = int(os.getenv("MAX_RESULTS", "20"))

# ── Rate Limiting ─────────────────────────────────────────────────────────
REQUEST_DELAY: float = float(os.getenv("REQUEST_DELAY_SECONDS", "2"))
MAX_RETRIES: int     = int(os.getenv("MAX_RETRIES", "3"))

# ── Paths ─────────────────────────────────────────────────────────────────
BASE_DIR   = Path(__file__).parent
OUTPUT_DIR = BASE_DIR / "output"
LOG_DIR    = BASE_DIR / "logs"
OUTPUT_DIR.mkdir(exist_ok=True)
LOG_DIR.mkdir(exist_ok=True)

# ── PageSpeed Threshold ───────────────────────────────────────────────────
PAGESPEED_THRESHOLD: int = 50   # below this → flagged as weak

# ── Review Count Threshold ────────────────────────────────────────────────
REVIEW_THRESHOLD: int = 10      # below this → flagged as weak
