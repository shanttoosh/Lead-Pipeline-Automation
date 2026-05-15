"""
auditor/site_auditor.py
────────────────────────
Programmatic detection of:
  1. Meta (Facebook) Pixel  → HTTP fetch + regex on raw HTML
  2. Google PageSpeed Score → PageSpeed Insights API (mobile + desktop)

Both checks use retry-with-backoff and respect rate limits.
"""
import re
import time
import requests
from tenacity import retry, stop_after_attempt, wait_exponential

import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent.parent))
from config import PAGESPEED_API_KEY, PAGESPEED_THRESHOLD, REQUEST_DELAY
from logger import get_logger

log = get_logger("site_auditor")

# ── Constants ─────────────────────────────────────────────────────────────
PSI_API = "https://www.googleapis.com/pagespeedonline/v5/runPagespeed"

PIXEL_PATTERNS = [
    r"connect\.facebook\.net/[a-z_]+/fbevents\.js",
    r"fbq\s*\(",
    r"facebook\.com/tr\b",
    r"_fbp\b",
]

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    )
}

SESSION = requests.Session()
SESSION.headers.update(HEADERS)


# ── Meta Pixel Detection ──────────────────────────────────────────────────
@retry(stop=stop_after_attempt(3), wait=wait_exponential(min=2, max=8), reraise=False)
def _fetch_html(url: str, timeout: int = 10) -> str:
    """Fetch raw HTML of a page."""
    resp = SESSION.get(url, timeout=timeout, allow_redirects=True)
    resp.raise_for_status()
    return resp.text


def detect_meta_pixel(url: str) -> dict:
    """
    Returns:
        {
            "pixel_installed": True/False,
            "pixel_note": "Found fbevents.js" / "Not found" / "Fetch error"
        }
    """
    if not url or not url.startswith("http"):
        url = f"https://{url}" if url else ""
    if not url:
        return {"pixel_installed": False, "pixel_note": "No website"}

    try:
        html = _fetch_html(url)
        for pattern in PIXEL_PATTERNS:
            if re.search(pattern, html, re.IGNORECASE):
                log.info(f"  [PIXEL] ✓ Found at {url} → pattern: {pattern}")
                return {"pixel_installed": True, "pixel_note": f"Pattern: {pattern}"}
        log.info(f"  [PIXEL] ✗ Not found at {url}")
        return {"pixel_installed": False, "pixel_note": "Not found"}
    except Exception as e:
        log.warning(f"  [PIXEL] Fetch error for {url}: {e}")
        return {"pixel_installed": False, "pixel_note": f"Fetch error: {e}"}


# ── Google PageSpeed Insights ─────────────────────────────────────────────
@retry(stop=stop_after_attempt(3), wait=wait_exponential(min=3, max=15), reraise=False)
def _call_psi(url: str, strategy: str) -> dict:
    params = {
        "url": url,
        "strategy": strategy,
        "category": "performance",
    }
    if PAGESPEED_API_KEY:
        params["key"] = PAGESPEED_API_KEY

    resp = requests.get(PSI_API, params=params, timeout=30)
    resp.raise_for_status()
    return resp.json()


def get_pagespeed_scores(url: str) -> dict:
    """
    Returns:
        {
            "mobile_score": int | None,
            "desktop_score": int | None,
            "mobile_below_50": True/False,
            "desktop_below_50": True/False,
            "pagespeed_note": str
        }
    """
    if not url or not url.startswith("http"):
        url = f"https://{url}" if url else ""
    if not url:
        return {
            "mobile_score": None, "desktop_score": None,
            "mobile_below_50": False, "desktop_below_50": False,
            "pagespeed_note": "No website"
        }

    results = {}
    for strategy in ("mobile", "desktop"):
        try:
            data = _call_psi(url, strategy)
            score = data.get("lighthouseResult", {}) \
                        .get("categories", {}) \
                        .get("performance", {}) \
                        .get("score")
            score_int = int(score * 100) if score is not None else None
            results[f"{strategy}_score"] = score_int
            results[f"{strategy}_below_50"] = (score_int is not None and score_int < PAGESPEED_THRESHOLD)
            log.info(f"  [PSI/{strategy.upper()}] Score={score_int} | URL={url}")
        except Exception as e:
            log.warning(f"  [PSI/{strategy.upper()}] Error for {url}: {e}")
            results[f"{strategy}_score"] = None
            results[f"{strategy}_below_50"] = False
        time.sleep(REQUEST_DELAY)

    below = results.get("mobile_below_50") or results.get("desktop_below_50")
    results["pagespeed_note"] = (
        f"Mobile:{results.get('mobile_score')} Desktop:{results.get('desktop_score')}"
    )
    return results


# ── Combined Audit ────────────────────────────────────────────────────────
def audit_website(url: str) -> dict:
    """Run both Pixel + PageSpeed checks and return merged dict."""
    pixel = detect_meta_pixel(url)
    speed = get_pagespeed_scores(url)
    return {**pixel, **speed}


# ── CLI test ──────────────────────────────────────────────────────────────
if __name__ == "__main__":
    test_url = "https://www.example.com"
    result = audit_website(test_url)
    print(result)
