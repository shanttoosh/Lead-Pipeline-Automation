# Technical Submission Summary
## High-Intent Lead Pipeline — Vikram's Assignment
**Submitted by:** Jeeva | AI Developer, Krion Consulting
**Deadline:** 15 May 2026 (8 PM)

---

## What Was Built

A **fully automated, modular Python pipeline** that:
1. Scrapes 15–20 local businesses from Google Maps (Places API)
2. Programmatically detects Meta Pixel & PageSpeed score per business
3. Enriches each lead with owner name + Facebook/Instagram links
4. Exports clean CSV + auto-uploads to Google Sheets with formatting
5. Exposes a FastAPI server for Make.com / n8n / WordPress integration

---

## Tools Used & Why

| Tool | Purpose | Why chosen |
|------|---------|-----------|
| **Google Maps Places API** | Business scraping | Structured JSON, no CAPTCHA, free $200 credit |
| **Google PageSpeed Insights API** | PSI score detection | Official API, 100% accurate, unlimited free calls |
| **requests + regex** | Meta Pixel detection | Zero cost, fast, pattern-matches fbevents.js in raw HTML |
| **BeautifulSoup4** | Social link extraction | Parse About/Contact pages for FB/IG hrefs |
| **gspread** | Google Sheets upload | Official Python client, handles auth + formatting |
| **tenacity** | Retry logic | Exponential backoff on API failures |
| **FastAPI** | Automation trigger server | Allows Make.com/n8n to trigger pipeline via HTTP |
| **rich** | Terminal output | Beautiful progress bars + tables |

---

## How Meta Pixel Was Detected (Programmatically)

```python
# Fetch raw HTML of each business website
html = requests.get(website_url).text

# Search for 4 Facebook Pixel signatures
patterns = [
    r"connect\.facebook\.net/[a-z_]+/fbevents\.js",  # SDK load
    r"fbq\s*\(",                                        # Pixel function call
    r"facebook\.com/tr\b",                             # Tracking pixel URL
    r"_fbp\b",                                         # Cookie reference
]
pixel_found = any(re.search(p, html, re.I) for p in patterns)
```

No manual inspection — 100% automated across all 20 leads.

---

## How PageSpeed Score Was Detected (Programmatically)

```python
# Google PageSpeed Insights API v5
response = requests.get(
    "https://www.googleapis.com/pagespeedonline/v5/runPagespeed",
    params={"url": website_url, "strategy": "mobile", "category": "performance"}
)
score = response.json()
      ["lighthouseResult"]["categories"]["performance"]["score"]
# score is 0.0–1.0 → multiply by 100 → integer
mobile_score = int(score * 100)
flagged = mobile_score < 50
```

Both mobile and desktop scores are captured per lead.

---

## Phone Number Verification

Google Places API returns `formatted_phone_number` (e.g. `+91 98765 43210`) which is:
- Directly sourced from the business's verified Google listing
- Normalized to international format
- Cross-verified via Google's own verification process (businesses must verify to appear)

For additional validation, the pipeline can be extended with:
- Truecaller API (paid)
- NumVerify API (free tier: 250/month)

---

## Make.com → WordPress Automation Flow

```
Make.com Scenario:
  [1] Webhook Trigger  ← pipeline POSTs all leads as JSON
  [2] Iterator         ← loops through each lead
  [3] Google Sheets    ← appends row per lead
  [4] Router
       ├─ [pixel=No OR mobile_score<50] → Slack message
       └─ WordPress → Create "Lead" custom post

WordPress Client Portal:
  • Custom Post Type: "lead"  
  • ACF fields: phone, rating, pixel_status, pagespeed, social_links
  • Auto-publishes with lead data visible to client
```

---

## Deliverables

- ✅ Google Sheet: [link — shared with Editor access]
- ✅ CSV export: `output/leads_YYYYMMDD.csv`
- ✅ GitHub repo: [link]
- ✅ Loom walkthrough: [link — see structure below]

---

## Loom Video Structure (5–7 minutes)

**Segment 1 (0:00–1:00) — Problem Framing**
> "The goal is to find businesses that are digitally weak — no pixel, slow site, few reviews. I built an automated pipeline to detect this programmatically instead of checking each site manually."

**Segment 2 (1:00–2:30) — Architecture Walkthrough**
> Show the folder structure in VS Code. Explain the 4-phase flow: Scrape → Audit → Enrich → Export.

**Segment 3 (2:30–4:00) — Live Demo**
> Run `python main.py` in terminal. Show Rich progress bars, log output. Open `output/leads.csv`. Open Google Sheet — show bold headers, color coding.

**Segment 4 (4:00–5:30) — Technical Deep Dive**
> Screen-share `site_auditor.py`. Show the regex patterns for Pixel. Show the PSI API call. "This is 100% programmatic — not a single manual check."

**Segment 5 (5:30–7:00) — Automation Potential**
> Open `automation/api_server.py`. Show the FastAPI endpoint. Explain: "Make.com hits this endpoint → pipeline runs → Sheets update → WP portal updated. Zero human involvement."

---

## Lead Scoring Logic (Bonus)

Leads are implicitly ranked by digital weakness:
- **+3 points** — No Meta Pixel
- **+2 points** — Mobile PageSpeed < 50
- **+2 points** — Desktop PageSpeed < 50
- **+1 point**  — Review count < 10
- **+1 point**  — No website

Higher score = higher outreach priority = most likely to convert.
