# High-Intent Lead Pipeline 🎯

A **production-grade, fully automated** system to identify digitally-weak local businesses
in Pune (Baner / Hinjewadi) for outreach — built for a freelance lead-gen assignment.

---

## Architecture Overview

```
Google Maps Places API
        │
        ▼
[1] maps_scraper.py    → Business Name, Phone, Rating, Review Count, Website
        │
        ▼
[2] site_auditor.py    → Meta Pixel (Yes/No), PageSpeed Mobile/Desktop score
        │
        ▼
[3] social_enricher.py → Owner Name, Facebook URL, Instagram URL
        │
        ▼
[4] sheet_exporter.py  → CSV + Google Sheets
        │
        ▼
[5] automation/         → Make.com / n8n / WordPress REST API push
```

---

## Quick Start (48-hour Execution Plan)

### 1. Clone & Install

```bash
git clone <repo>
cd lead_pipeline
python -m venv venv && source venv/bin/activate   # Windows: venv\Scripts\activate
pip install -r requirements.txt
playwright install chromium   # only needed if using Playwright fallback
```

### 2. Configure .env

```bash
cp .env.example .env
# Edit .env with your API keys (see below)
```

### 3. Get API Keys (all free-tier)

| Key | Where to get | Free tier |
|-----|-------------|-----------|
| `GOOGLE_MAPS_API_KEY` | console.cloud.google.com → Enable Maps + Places API | $200/month credit |
| `PAGESPEED_API_KEY` | Same project, enable PageSpeed Insights API | Unlimited |
| `GOOGLE_SERVICE_ACCOUNT_JSON` | console.cloud.google.com → IAM → Service Accounts | Free |

**Google Sheets Setup:**
1. Create a Google Sheet → copy its ID from the URL
2. Create a service account → download JSON → place in `credentials/service_account.json`
3. Share the Sheet with the service account email (Editor access)

### 4. Run

```bash
# Default: dental clinics in Baner, Pune
python main.py

# Custom niche + area
python main.py --query "gym" --location "Hinjewadi, Pune" --max 20

# Multiple niches (run 3 times)
python main.py --query "salon"   --location "Baner, Pune"
python main.py --query "gym"     --location "Hinjewadi, Pune"
python main.py --query "organic store" --location "Baner, Pune"
```

Output in `output/leads_YYYYMMDD_HHMMSS.csv`

---

## Tech Stack & Tradeoffs

### Why Google Maps Places API (not Playwright scraping)?

| Factor | Google Maps API ✅ | Playwright scraping ⚠️ |
|--------|-------------------|----------------------|
| CAPTCHA risk | None | High (Maps blocks bots) |
| Data quality | Structured JSON | Fragile CSS selectors |
| Legal / ToS | Safe | Grey area |
| Speed | ~2s/lead | ~8-15s/lead |
| Cost | Free ($200 credit) | Free but fragile |
| Maintenance | Zero | Breaks on DOM changes |

### Why not Apify?
- Apify's Google Maps Actor costs ~$5 per 1000 results
- The official API gives the same data free within $200 credit
- Apify makes sense at scale (10k+ leads/month)

### Meta Pixel Detection — How it works
```
HTTP GET website → Raw HTML text
→ regex search for:
    • connect.facebook.net/*/fbevents.js
    • fbq(        (Facebook Queue function)
    • facebook.com/tr  (tracking pixel URL)
→ Returns True if any pattern found
```

### PageSpeed Detection — How it works
```
Google PageSpeed Insights API v5
→ POST /runPagespeed?url={url}&strategy=mobile&category=performance
→ Extract lighthouseResult.categories.performance.score (0.0–1.0)
→ Multiply by 100 → integer score
→ Flag as "below 50" if score < 50
```

---

## Google Sheets Column Spec

| Column | Description |
|--------|-------------|
| Business Name | Official Google Maps name |
| Phone Number | Formatted (includes country code) |
| Google Maps Rating | 1.0–5.0 |
| Website URL | From Maps listing |
| Meta Pixel Installed? | Yes / No (programmatic) |
| Mobile PageSpeed < 50? | Yes / No (Google PSI API) |
| Desktop PageSpeed < 50? | Yes / No |
| Review Count | Raw number |
| Review Count < 10? | Yes / No |
| Owner Name | From About page / heuristic |
| Facebook URL | Scraped from website or DDG |
| Instagram URL | Scraped from website or DDG |
| Address | Full Google Maps address |
| Google Maps Link | Direct link |
| Mobile Score | Raw PSI score |
| Desktop Score | Raw PSI score |

---

## Automation — Make.com Integration

```
Trigger: HTTP Webhook (receive JSON from pipeline)
  ↓
Google Sheets Module → "Add Row" for each lead
  ↓
Router:
  ├─ [IF pixel=No OR mobile_score<50] → Slack alert "High-Priority Lead"
  └─ WordPress Module → Create post in Lead Portal CPT
```

**Steps:**
1. Create a Make.com scenario
2. Add a "Webhooks" → "Custom webhook" trigger → copy the URL
3. Set `MAKE_WEBHOOK_URL` in `.env`
4. Run: `python automation/wordpress_push.py` after pipeline

---

## Automation — n8n Integration

```bash
# Run API server
uvicorn automation.api_server:app --port 8000

# In n8n: Schedule → HTTP Request POST http://localhost:8000/pipeline/run
# Body: { "query": "dental clinic", "location": "Baner, Pune", "push_to_wp": true }
```

---

## WordPress Client Portal Setup

1. Install plugins: **Custom Post Type UI** + **Advanced Custom Fields**
2. Register `lead` CPT in CPT UI
3. Add ACF fields matching the meta keys in `automation/wordpress_push.py`
4. Generate Application Password: Users → Edit → Application Passwords
5. Set `WP_BASE_URL`, `WP_USERNAME`, `WP_APP_PASSWORD` in `.env`
6. Run: `python main.py` then leads auto-push

---

## Folder Structure

```
lead_pipeline/
├── main.py                    # Orchestrator — run this
├── config.py                  # All settings (reads .env)
├── logger.py                  # Rich-powered logging
├── requirements.txt
├── .env.example
├── credentials/
│   └── service_account.json   # Google SA key (gitignored)
├── scraper/
│   └── maps_scraper.py        # Google Maps Places API
├── auditor/
│   └── site_auditor.py        # Meta Pixel + PageSpeed
├── enricher/
│   └── social_enricher.py     # Owner name + socials
├── exporter/
│   └── sheet_exporter.py      # CSV + Google Sheets
├── automation/
│   ├── wordpress_push.py      # WP REST API + Make.com webhook
│   └── api_server.py          # FastAPI trigger server
├── output/                    # Generated CSVs
└── logs/                      # Per-module log files
```

---

## Fastest 48-Hour Execution Strategy

```
Hour 0-2:   Get API keys (Maps + PageSpeed). Both in same GCP project.
Hour 2-4:   python main.py --query "dental clinic" --location "Baner, Pune"
Hour 4-5:   Review CSV, fix any data gaps manually
Hour 5-6:   Share Google Sheet (Editor) → submit link
Hour 6-8:   Record Loom: show terminal output, CSV, Sheets, explain logic
```

**Pro tips to impress recruiter:**
- Run 3 niches → merge CSVs → 50+ leads shows scale
- Sort by "weakest" (no pixel + low PSI + low reviews) → highlight top 5
- Add a "Lead Score" column: `score = (no_pixel×3) + (low_psi×2) + (low_reviews×1)`
- Color-code the Sheet: red = high priority, yellow = medium
