"""
enricher/social_enricher.py
────────────────────────────
Enrichment pipeline for:
  1. Owner Name  → scrape business website's About/Contact page
  2. Facebook page link
  3. Instagram profile link

Strategy (no paid APIs needed):
  • Parse the business website for social links in <a href> tags
  • Search Google Custom Search (or fallback: DuckDuckGo HTML) for
    "{business_name} Pune Facebook" / "Instagram"
  • Extract owner name from About page meta tags or visible text patterns

Rate-limit friendly: uses REQUEST_DELAY between each call.
"""
import re
import time
import requests
from bs4 import BeautifulSoup
from urllib.parse import urljoin, urlparse

import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent.parent))
from config import REQUEST_DELAY, MAX_RETRIES
from logger import get_logger

log = get_logger("social_enricher")

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    )
}
SESSION = requests.Session()
SESSION.headers.update(HEADERS)

# ── Social URL patterns ───────────────────────────────────────────────────
FB_PATTERN  = re.compile(r"facebook\.com/(?!sharer|share|dialog|plugins|tr)([A-Za-z0-9._\-/]+)", re.I)
IG_PATTERN  = re.compile(r"instagram\.com/([A-Za-z0-9._\-]+)", re.I)

# ── Owner name extraction heuristics ──────────────────────────────────────
OWNER_PATTERNS = [
    re.compile(r"(?:founder|owner|director|dr\.?|doctor|proprietor)[:\s]+([A-Z][a-z]+ [A-Z][a-z]+)", re.I),
    re.compile(r"(?:by|about)\s+([A-Z][a-z]+ [A-Z][a-z]+)"),
]


def _safe_get(url: str, timeout: int = 8) -> str | None:
    """GET with retry and rate limiting. Returns HTML text or None."""
    for attempt in range(MAX_RETRIES):
        try:
            resp = SESSION.get(url, timeout=timeout, allow_redirects=True)
            resp.raise_for_status()
            return resp.text
        except Exception as e:
            log.debug(f"  Attempt {attempt+1} failed for {url}: {e}")
            time.sleep(REQUEST_DELAY * (attempt + 1))
    return None


def _extract_socials_from_html(html: str, base_url: str) -> dict:
    """Parse HTML for Facebook and Instagram links."""
    soup = BeautifulSoup(html, "lxml")
    fb_links, ig_links = set(), set()

    for a in soup.find_all("a", href=True):
        href = a["href"]
        full = urljoin(base_url, href)
        if FB_PATTERN.search(full):
            fb_links.add(full)
        if IG_PATTERN.search(full):
            ig_links.add(full)

    return {
        "facebook_url": next(iter(fb_links), ""),
        "instagram_url": next(iter(ig_links), ""),
    }


def _extract_owner_name(html: str) -> str:
    """Heuristic: look for owner/founder name patterns in visible text."""
    soup = BeautifulSoup(html, "lxml")
    # Remove scripts/styles
    for tag in soup(["script", "style", "noscript"]):
        tag.decompose()
    text = soup.get_text(" ", strip=True)

    for pattern in OWNER_PATTERNS:
        match = pattern.search(text)
        if match:
            name = match.group(1).strip()
            log.info(f"  [OWNER] Found: {name}")
            return name
    return ""


def _duckduckgo_social_search(business_name: str, location: str = "Pune") -> dict:
    """
    Fallback: DuckDuckGo HTML search for social links.
    Returns {facebook_url, instagram_url}
    """
    results = {}
    for platform, domain in [("facebook", "facebook.com"), ("instagram", "instagram.com")]:
        query = f"{business_name} {location} site:{domain}"
        url = f"https://html.duckduckgo.com/html/?q={requests.utils.quote(query)}"
        html = _safe_get(url, timeout=12)
        if not html:
            results[f"{platform}_url"] = ""
            continue

        soup = BeautifulSoup(html, "lxml")
        for a in soup.find_all("a", {"class": "result__url"}, href=True):
            href = a["href"]
            if domain in href:
                results[f"{platform}_url"] = href
                log.info(f"  [DDG/{platform}] Found: {href}")
                break
        else:
            results[f"{platform}_url"] = ""
        time.sleep(REQUEST_DELAY)

    return results


def enrich_lead(lead: dict) -> dict:
    """
    Given a lead dict (must have 'website' and 'business_name'),
    adds: owner_name, facebook_url, instagram_url
    """
    website   = lead.get("website", "")
    biz_name  = lead.get("business_name", "")
    enriched  = {"owner_name": "", "facebook_url": "", "instagram_url": ""}

    # ── Step 1: Scrape website directly ──────────────────────────────────
    if website:
        # Try homepage first
        html = _safe_get(website)
        if html:
            socials = _extract_socials_from_html(html, website)
            enriched.update(socials)
            owner   = _extract_owner_name(html)
            if owner:
                enriched["owner_name"] = owner

        # Try About / Contact pages if socials not found
        if not enriched["facebook_url"] and not enriched["instagram_url"]:
            for slug in ["/about", "/about-us", "/contact", "/team"]:
                about_url = website.rstrip("/") + slug
                about_html = _safe_get(about_url)
                if about_html:
                    socials = _extract_socials_from_html(about_html, about_url)
                    enriched.update({k: v for k, v in socials.items() if v})
                    if not enriched["owner_name"]:
                        enriched["owner_name"] = _extract_owner_name(about_html)
                    if enriched["facebook_url"] and enriched["instagram_url"]:
                        break
                time.sleep(REQUEST_DELAY)

    # ── Step 2: DDG fallback for missing socials ──────────────────────────
    if not enriched["facebook_url"] or not enriched["instagram_url"]:
        ddg = _duckduckgo_social_search(biz_name)
        enriched["facebook_url"]  = enriched["facebook_url"]  or ddg.get("facebook_url", "")
        enriched["instagram_url"] = enriched["instagram_url"] or ddg.get("instagram_url", "")

    log.info(
        f"  Enriched [{biz_name}] → "
        f"Owner={enriched['owner_name']} | "
        f"FB={enriched['facebook_url'][:40] or 'N/A'} | "
        f"IG={enriched['instagram_url'][:40] or 'N/A'}"
    )
    return {**lead, **enriched}


# ── CLI test ──────────────────────────────────────────────────────────────
if __name__ == "__main__":
    test_lead = {
        "business_name": "SmileCare Dental Clinic",
        "website": "https://example-dental.com",
    }
    result = enrich_lead(test_lead)
    print(result)
