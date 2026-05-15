"""
exporter/sheet_exporter.py
"""
import csv
import datetime
from pathlib import Path

import sys, pathlib as _pathlib
sys.path.insert(0, str(_pathlib.Path(__file__).parent.parent))
from config import OUTPUT_DIR, SERVICE_ACCOUNT_JSON, GOOGLE_SHEET_ID
from logger import get_logger

log = get_logger("sheet_exporter")

COLUMNS = [
    "niche",
    "business_name",
    "phone",
    "rating",
    "website",
    "pixel_installed",
    "mobile_below_50",
    "desktop_below_50",
    "review_count",
    "review_count_below_10",
    "owner_name",
    "facebook_url",
    "instagram_url",
    "address",
    "maps_url",
    "mobile_score",
    "desktop_score",
    "pixel_note",
    "pagespeed_note",
    "business_status",
    "types",
    "place_id",
]

DISPLAY_HEADERS = {
    "niche":                 "Niche / Category",
    "business_name":         "Business Name",
    "phone":                 "Phone Number",
    "rating":                "Google Maps Rating",
    "website":               "Website URL",
    "pixel_installed":       "Meta Pixel Installed?",
    "mobile_below_50":       "Mobile PageSpeed < 50?",
    "desktop_below_50":      "Desktop PageSpeed < 50?",
    "review_count":          "Review Count",
    "review_count_below_10": "Review Count < 10?",
    "owner_name":            "Owner Name",
    "facebook_url":          "Facebook URL",
    "instagram_url":         "Instagram URL",
    "address":               "Address",
    "maps_url":              "Google Maps Link",
    "mobile_score":          "Mobile Score",
    "desktop_score":         "Desktop Score",
    "pixel_note":            "Pixel Note",
    "pagespeed_note":        "PageSpeed Note",
    "business_status":       "Business Status",
    "types":                 "Business Types",
    "place_id":              "Place ID",
}


def _bool_to_yes_no(val) -> str:
    if isinstance(val, bool):
        return "Yes" if val else "No"
    return str(val) if val is not None else ""


def _normalise(leads: list[dict]) -> list[dict]:
    bool_cols = {"pixel_installed", "mobile_below_50", "desktop_below_50", "review_count_below_10"}
    normalised = []
    for lead in leads:
        row = {}
        for col in COLUMNS:
            val = lead.get(col, "")
            row[col] = _bool_to_yes_no(val) if col in bool_cols else (val if val is not None else "")
        try:
            rc = int(lead.get("review_count", 0))
            row["review_count_below_10"] = "Yes" if rc < 10 else "No"
        except (ValueError, TypeError):
            row["review_count_below_10"] = ""
        normalised.append(row)
    return normalised


def export_csv(leads: list[dict], filename: str | None = None) -> Path:
    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = filename or f"leads_{ts}.csv"
    path = OUTPUT_DIR / filename
    rows = _normalise(leads)

    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=COLUMNS, extrasaction="ignore")
        writer.writerow(DISPLAY_HEADERS)
        writer.writerows(rows)

    log.info(f"CSV exported → {path} ({len(rows)} rows)")
    return path


def export_to_google_sheets(leads: list[dict], sheet_id: str = GOOGLE_SHEET_ID) -> str | None:
    try:
        import gspread
        from google.oauth2.service_account import Credentials

        scopes = [
            "https://spreadsheets.google.com/feeds",
            "https://www.googleapis.com/auth/drive",
        ]
        creds = Credentials.from_service_account_file(SERVICE_ACCOUNT_JSON, scopes=scopes)
        gc = gspread.authorize(creds)
    except Exception as e:
        log.warning(f"Google Sheets auth failed: {e} — skipping Sheets export")
        return None

    if not sheet_id:
        log.warning("GOOGLE_SHEET_ID not set — skipping Sheets export")
        return None

    try:
        sh = gc.open_by_key(sheet_id)
        ws = sh.get_worksheet(0) or sh.add_worksheet("Leads", rows=200, cols=30)

        existing = ws.get_all_values()
        rows = _normalise(leads)

        if not existing:
            header = [DISPLAY_HEADERS.get(c, c) for c in COLUMNS]
            data   = [header] + [[row.get(c, "") for c in COLUMNS] for row in rows]
            ws.update(data)
            ws.format("1:1", {"textFormat": {"bold": True}})
            ws.freeze(rows=1)
        else:
            new_rows = [[row.get(c, "") for c in COLUMNS] for row in rows]
            ws.append_rows(new_rows, value_input_option="RAW")

        url = f"https://docs.google.com/spreadsheets/d/{sheet_id}/edit"
        log.info(f"Google Sheets updated → {url} ({len(rows)} rows)")
        return url

    except Exception as e:
        log.error(f"Google Sheets update failed: {e}")
        return None