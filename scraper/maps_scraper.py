"""
scraper/maps_scraper.py - Apify Google Maps Scraper (fixed)
"""
import os
import time
import requests
from logger import get_logger

log = get_logger("maps_scraper")

APIFY_TOKEN = os.getenv("APIFY_TOKEN", "")  

def scrape_with_apify(query: str, location: str, max_results: int = 20) -> list[dict]:
    log.info(f"Starting Apify scrape: {query} in {location}")

    # ── Start actor run ───────────────────────────────────────────────────
    # Using the official Apify Google Maps Scraper actor
    run_url = "https://api.apify.com/v2/acts/compass~crawler-google-places/run-sync-get-dataset-items"

    payload = {
        "searchStringsArray": [f"{query} in {location}"],
        "maxCrawledPlacesPerSearch": max_results,
        "language": "en",
        "maxImages": 0,
        "maxReviews": 0,
        "exportPlaceUrls": False,
        "additionalInfo": False,
    }

    log.info("Sending request to Apify (this may take 2-3 minutes)...")

    resp = requests.post(
        run_url,
        json=payload,
        params={"token": APIFY_TOKEN},
        timeout=300,  # 5 min timeout — actor needs time to scrape
    )

    if not resp.ok:
        log.error(f"Apify failed: {resp.status_code} — {resp.text[:300]}")
        resp.raise_for_status()

    results = resp.json()
    log.info(f"Raw results received: {len(results)}")

    # ── Normalise to pipeline schema ──────────────────────────────────────
    leads = []
    for r in results:
        if not isinstance(r, dict):
            continue

        name    = r.get("title") or r.get("name") or ""
        phone   = r.get("phone") or r.get("phoneNumber") or ""
        rating  = r.get("totalScore") or r.get("rating") or ""
        reviews = r.get("reviewsCount") or r.get("reviewCount") or 0
        website = r.get("website") or ""
        address = r.get("address") or r.get("street") or ""
        maps_url = r.get("url") or r.get("googleMapsUrl") or ""
        cats    = r.get("categories") or []
        if isinstance(cats, str):
            cats = [cats]

        if not name:
            continue

        lead = {
            "place_id":        r.get("placeId") or r.get("id") or "",
            "business_name":   name,
            "phone":           phone,
            "rating":          rating,
            "review_count":    reviews,
            "website":         website,
            "address":         address,
            "maps_url":        maps_url,
            "business_status": "OPERATIONAL",
            "types":           ", ".join(cats),
        }
        leads.append(lead)
        log.info(f"  ✓ {name} | ☎ {phone} | ★ {rating} ({reviews} reviews)")

    log.info(f"Scrape complete: {len(leads)} leads collected")
    return leads


class GoogleMapsScraper:
    def scrape(self, query: str, location: str) -> list[dict]:
        import sys, pathlib
        sys.path.insert(0, str(pathlib.Path(__file__).parent.parent))
        from config import MAX_RESULTS
        return scrape_with_apify(query, location, MAX_RESULTS)