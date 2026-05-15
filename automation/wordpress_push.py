"""
automation/wordpress_push.py
──────────────────────────────
Push enriched leads to a WordPress Client Portal via REST API.

This module handles the Make.com webhook trigger AND
the direct WordPress REST API POST — two strategies:

Strategy A – Make.com Webhook (recommended for non-devs)
  1. Lead CSV is exported
  2. HTTP POST to Make.com webhook URL
  3. Make.com scenario: Webhook → Google Sheets update → WP Post create

Strategy B – Direct WordPress REST API (recommended for devs)
  1. Each lead POSTed as a Custom Post Type "lead" in WordPress
  2. Uses Application Passwords (no OAuth required)
  3. Idempotent: checks for existing lead by place_id before creating

Automation Flow (n8n alternative also documented below).
"""
import os
import json
import requests
from typing import Optional
from dotenv import load_dotenv

load_dotenv()

import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent.parent))
from logger import get_logger

log = get_logger("wordpress_push")

# ── Config (add these to .env) ────────────────────────────────────────────
WP_BASE_URL   = os.getenv("WP_BASE_URL", "https://your-site.com")
WP_USERNAME   = os.getenv("WP_USERNAME", "admin")
WP_APP_PASSWORD = os.getenv("WP_APP_PASSWORD", "xxxx xxxx xxxx xxxx")
MAKE_WEBHOOK_URL = os.getenv("MAKE_WEBHOOK_URL", "")   # from Make.com scenario


# ══════════════════════════════════════════════════════════════════════════
# STRATEGY A – Make.com Webhook
# ══════════════════════════════════════════════════════════════════════════
def push_to_make_webhook(leads: list[dict], webhook_url: str = MAKE_WEBHOOK_URL) -> bool:
    """
    POST all leads to a Make.com webhook in a single call.
    Make.com scenario then fans out: Sheets → WP → Slack notification.
    """
    if not webhook_url:
        log.warning("MAKE_WEBHOOK_URL not set — skipping Make.com push")
        return False

    payload = {"leads": leads, "source": "lead_pipeline", "count": len(leads)}
    try:
        resp = requests.post(webhook_url, json=payload, timeout=15)
        resp.raise_for_status()
        log.info(f"Make.com webhook triggered: {resp.status_code}")
        return True
    except Exception as e:
        log.error(f"Make.com push failed: {e}")
        return False


# ══════════════════════════════════════════════════════════════════════════
# STRATEGY B – Direct WordPress REST API
# ══════════════════════════════════════════════════════════════════════════
class WordPressPusher:
    """
    Pushes leads as WordPress Custom Post Type 'lead'.
    Requirements:
      - Plugin: Custom Post Type UI (register 'lead' CPT)
      - Plugin: Advanced Custom Fields (for lead meta fields)
      - WordPress Application Password (Settings → Users → App Passwords)
    """
    def __init__(
        self,
        base_url:     str = WP_BASE_URL,
        username:     str = WP_USERNAME,
        app_password: str = WP_APP_PASSWORD,
    ):
        self.api_root = base_url.rstrip("/") + "/wp-json/wp/v2"
        self.auth     = (username, app_password)
        self.session  = requests.Session()
        self.session.auth = self.auth

    def _lead_exists(self, place_id: str) -> Optional[int]:
        """Check if a lead with this place_id already exists (idempotent)."""
        resp = self.session.get(
            f"{self.api_root}/leads",
            params={"meta_key": "place_id", "meta_value": place_id},
            timeout=10,
        )
        posts = resp.json() if resp.ok else []
        return posts[0]["id"] if posts else None

    def push_lead(self, lead: dict) -> dict:
        """Create or update a lead post in WordPress."""
        place_id  = lead.get("place_id", "")
        existing  = self._lead_exists(place_id)

        wp_payload = {
            "title":  lead.get("business_name", "Unnamed Lead"),
            "status": "publish",
            "meta": {
                "place_id":         place_id,
                "phone":            lead.get("phone", ""),
                "rating":           str(lead.get("rating", "")),
                "review_count":     str(lead.get("review_count", "")),
                "website":          lead.get("website", ""),
                "pixel_installed":  "Yes" if lead.get("pixel_installed") else "No",
                "mobile_score":     str(lead.get("mobile_score", "")),
                "desktop_score":    str(lead.get("desktop_score", "")),
                "owner_name":       lead.get("owner_name", ""),
                "facebook_url":     lead.get("facebook_url", ""),
                "instagram_url":    lead.get("instagram_url", ""),
                "address":          lead.get("address", ""),
                "maps_url":         lead.get("maps_url", ""),
            },
        }

        if existing:
            endpoint = f"{self.api_root}/leads/{existing}"
            resp = self.session.post(endpoint, json=wp_payload, timeout=15)
            action = "Updated"
        else:
            endpoint = f"{self.api_root}/leads"
            resp = self.session.post(endpoint, json=wp_payload, timeout=15)
            action = "Created"

        resp.raise_for_status()
        post_id = resp.json().get("id")
        log.info(f"  WP {action}: {lead['business_name']} → Post #{post_id}")
        return resp.json()

    def push_all(self, leads: list[dict]) -> list[dict]:
        results = []
        for lead in leads:
            try:
                result = self.push_lead(lead)
                results.append(result)
            except Exception as e:
                log.error(f"  WP push failed for {lead.get('business_name')}: {e}")
        log.info(f"WordPress sync complete: {len(results)}/{len(leads)} pushed")
        return results


# ══════════════════════════════════════════════════════════════════════════
# n8n Automation Blueprint (documented, not executable here)
# ══════════════════════════════════════════════════════════════════════════
N8N_WORKFLOW_DESCRIPTION = """
n8n Automation Workflow for Lead Pipeline
─────────────────────────────────────────

Trigger: Schedule Node (runs every 24h)
  ↓
HTTP Request Node → POST /run-pipeline (FastAPI endpoint wrapping main.py)
  ↓
Read CSV Node (or HTTP response JSON)
  ↓
Google Sheets Node → Append rows
  ↓
IF Node → filter leads where mobile_below_50 = Yes OR pixel_installed = No
  ↓
  ├─ Slack/Telegram → Alert team of high-priority weak leads
  └─ WordPress Node → Create/update 'lead' CPT

Nodes needed in n8n:
  - Schedule Trigger
  - HTTP Request  (call your FastAPI)
  - Spreadsheet File / Google Sheets
  - IF / Switch
  - WordPress  (built-in n8n node)
  - Slack / Telegram (optional alerts)
"""

if __name__ == "__main__":
    print(N8N_WORKFLOW_DESCRIPTION)
