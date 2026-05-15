"""
main.py – High-Intent Lead Pipeline Orchestrator
──────────────────────────────────────────────────
Runs the full pipeline in sequence:
  [1] Scrape Google Maps → raw leads
  [2] Audit each website → Meta Pixel + PageSpeed
  [3] Enrich → Owner name + Social links
  [4] Export → CSV + Google Sheets

Usage:
  python main.py
  python main.py --query "gym" --location "Hinjewadi, Pune" --max 15

Environment: .env (copy .env.example → .env and fill in your API keys)
"""
import argparse
import time
import sys
from rich.console import Console
from rich.table import Table
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn

import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))

from config import SEARCH_QUERY, SEARCH_LOCATION, MAX_RESULTS
from logger import get_logger
from scraper.maps_scraper import GoogleMapsScraper
from auditor.site_auditor import audit_website
from enricher.social_enricher import enrich_lead
from exporter.sheet_exporter import export_csv, export_to_google_sheets

log     = get_logger("main")
console = Console()


# ── CLI args ───────────────────────────────────────────────────────────────
def parse_args():
    parser = argparse.ArgumentParser(description="High-Intent Lead Pipeline")
    parser.add_argument("--query",    default=SEARCH_QUERY,    help="Niche to search")
    parser.add_argument("--location", default=SEARCH_LOCATION, help="Area e.g. 'Baner, Pune'")
    parser.add_argument("--max",      type=int, default=MAX_RESULTS, help="Max leads to collect")
    return parser.parse_args()


# ── Pretty summary table ───────────────────────────────────────────────────
def print_summary(leads: list[dict]):
    table = Table(
        title="🎯 Lead Pipeline Results",
        show_lines=True,
        style="bold cyan",
    )
    table.add_column("Business",       style="bold white", max_width=28)
    table.add_column("Phone",          style="green",      max_width=16)
    table.add_column("★ Rating",       style="yellow",     justify="center")
    table.add_column("Reviews",        style="yellow",     justify="center")
    table.add_column("Pixel",          style="magenta",    justify="center")
    table.add_column("Mob PSI",        style="red",        justify="center")
    table.add_column("Web URL",        style="blue",       max_width=24)

    for l in leads:
        pixel   = "✅" if l.get("pixel_installed") else "❌"
        mob_psi = "⚠️ LOW" if l.get("mobile_below_50") else str(l.get("mobile_score", "N/A"))
        rating  = str(l.get("rating") or "—")
        reviews = str(l.get("review_count") or "0")
        table.add_row(
            l.get("business_name", "")[:28],
            l.get("phone", "")[:16],
            rating,
            reviews,
            pixel,
            mob_psi,
            (l.get("website") or "—")[:24],
        )

    console.print(table)

    # Weak signal summary
    no_website   = sum(1 for l in leads if not l.get("website"))
    no_pixel     = sum(1 for l in leads if not l.get("pixel_installed") and l.get("website"))
    low_speed    = sum(1 for l in leads if l.get("mobile_below_50"))
    low_reviews  = sum(1 for l in leads if (l.get("review_count") or 0) < 10)

    console.print("\n[bold cyan]── Digital Weakness Summary ──[/bold cyan]")
    console.print(f"  🌐 No Website:         {no_website}/{len(leads)}")
    console.print(f"  📉 No Meta Pixel:      {no_pixel}/{len(leads)}")
    console.print(f"  🐌 Mobile PSI < 50:    {low_speed}/{len(leads)}")
    console.print(f"  ⭐ Reviews < 10:       {low_reviews}/{len(leads)}")


# ── Main pipeline ──────────────────────────────────────────────────────────
def run_pipeline(query: str, location: str, max_results: int) -> list[dict]:
    console.rule("[bold cyan]🚀 High-Intent Lead Pipeline Starting[/bold cyan]")
    console.print(f"  Niche:    [yellow]{query}[/yellow]")
    console.print(f"  Location: [yellow]{location}[/yellow]")
    console.print(f"  Max leads:[yellow]{max_results}[/yellow]\n")

    # ── PHASE 1: Scrape ────────────────────────────────────────────────────
    console.rule("[bold]Phase 1 → Google Maps Scraping[/bold]")
    scraper = GoogleMapsScraper()
    leads   = scraper.scrape(query, location)
    for lead in leads:
        lead["niche"] = query
    console.print(f"  [green]✓ Collected {len(leads)} leads[/green]\n")

    # ── PHASE 2: Audit ────────────────────────────────────────────────────
    console.rule("[bold]Phase 2 → Website Audit (Pixel + PageSpeed)[/bold]")
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TextColumn("{task.completed}/{task.total}"),
        console=console,
    ) as progress:
        task = progress.add_task("Auditing websites…", total=len(leads))
        for lead in leads:
            url = lead.get("website", "")
            if url:
                audit = audit_website(url)
                lead.update(audit)
            else:
                lead.update({
                    "pixel_installed": False, "pixel_note": "No website",
                    "mobile_score": None, "desktop_score": None,
                    "mobile_below_50": False, "desktop_below_50": False,
                    "pagespeed_note": "No website",
                })
            progress.advance(task)

    # ── PHASE 3: Enrich ────────────────────────────────────────────────────
    console.rule("[bold]Phase 3 → Social Enrichment[/bold]")
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TextColumn("{task.completed}/{task.total}"),
        console=console,
    ) as progress:
        task = progress.add_task("Enriching leads…", total=len(leads))
        for i, lead in enumerate(leads):
            leads[i] = enrich_lead(lead)
            progress.advance(task)

    # ── PHASE 4: Export ────────────────────────────────────────────────────
    console.rule("[bold]Phase 4 → Exporting Results[/bold]")
    csv_path   = export_csv(leads)
    sheet_url  = export_to_google_sheets(leads)

    # ── Summary ────────────────────────────────────────────────────────────
    print_summary(leads)
    console.rule("[bold green]✅ Pipeline Complete[/bold green]")
    console.print(f"\n  📁 CSV:           [blue]{csv_path}[/blue]")
    if sheet_url:
        console.print(f"  📊 Google Sheets: [blue underline]{sheet_url}[/blue underline]")
    else:
        console.print(f"  ℹ️  Google Sheets: [dim]Not configured (see .env)[/dim]")

    return leads


# ── Entry point ────────────────────────────────────────────────────────────
if __name__ == "__main__":
    args   = parse_args()
    result = run_pipeline(
        query       = args.query,
        location    = args.location,
        max_results = args.max,
    )
