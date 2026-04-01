import os
import sys
import yaml
import logging
from pathlib import Path

import click
from dotenv import load_dotenv
from rich.console import Console
from rich.table import Table

load_dotenv()
console = Console()
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

CONFIG_PATH = Path(__file__).parent.parent / "config/config.yaml"


def load_config() -> dict:
    with open(CONFIG_PATH) as f:
        return yaml.safe_load(f)


@click.group()
@click.version_option("0.1.0")
def cli():
    """Venezuela Tourism SuperApp - Backend Pipeline CLI"""
    pass


@cli.command()
@click.option("--source", type=click.Choice(["google", "tripadvisor", "booking", "instagram", "all"]), default="all")
@click.option("--region", multiple=True, help="Region key(s) to scrape (default: all priority regions)")
@click.option("--dry-run", is_flag=True, help="Build queries but don't run actors")
def scrape(source, region, dry_run):
    """Run Apify scrapers to collect Venezuelan hospitality businesses."""
    config = load_config()
    from src.scraping.orchestrator import ScrapingOrchestrator
    from src.scraping.actors.google_maps import GoogleMapsActor
    from src.scraping.actors.tripadvisor import TripAdvisorActor
    from src.scraping.actors.booking import BookingActor
    from src.scraping.actors.instagram import InstagramHashtagActor

    orch = ScrapingOrchestrator(config)

    regions_config = config.get("regions", {})
    if region:
        selected_regions = list(region)
    else:
        selected_regions = [k for k, v in regions_config.items() if v.get("priority")]

    cities = []
    for rk in selected_regions:
        if rk in regions_config:
            cities.extend(regions_config[rk].get("cities", []))

    business_types = config.get("business_types", [])

    actor_map = {
        "google": GoogleMapsActor,
        "tripadvisor": TripAdvisorActor,
        "booking": BookingActor,
        "instagram": InstagramHashtagActor,
    }
    sources = list(actor_map.keys()) if source == "all" else [source]

    if dry_run:
        console.print(f"[yellow]DRY RUN[/] — would scrape {len(cities)} cities, {len(business_types)} types")
        for s in sources:
            actor = actor_map[s](config)
            queries = actor.build_queries(cities, business_types)
            console.print(f"  {s}: {len(queries)} queries")
        return

    for s in sources:
        console.print(f"[cyan]Scraping[/] {s}...")
        result = orch.run_scrape(actor_map[s], cities, business_types)
        console.print(f"  [green]Inserted:[/] {result['inserted']}  [yellow]Merged:[/] {result['merged']}")


@cli.command()
@click.option("--limit", default=1000, show_default=True)
def normalize(limit):
    """Re-normalize existing raw scrape results."""
    from src.db.connection import get_session
    from src.db.models import RawScrapeResult
    from src.scraping.normalizer import normalize_record

    with get_session() as session:
        rows = session.query(RawScrapeResult).filter_by(status="raw").limit(limit).all()
        updated = 0
        for row in rows:
            try:
                normalized = normalize_record(row.raw_json)
                row.normalized_json = normalized
                row.status = "processed"
                updated += 1
            except Exception as e:
                row.status = "error"
                row.error = str(e)
        session.commit()
    console.print(f"[green]Normalized {updated} records[/]")


@cli.command()
@click.option("--review/--no-review", default=True)
def dedup(review):
    """Run deduplication pass on businesses."""
    from src.db.connection import get_session
    from src.db.models import Business, ReviewQueue

    with get_session() as session:
        pending = session.query(ReviewQueue).filter_by(status="pending").count()
    console.print(f"[yellow]{pending}[/] records queued for manual review")


@cli.command()
@click.option("--limit", default=100, show_default=True)
def enrich(limit):
    """Enrich businesses with WhatsApp, Instagram, and website data."""
    config = load_config()
    from src.enrichment.pipeline import EnrichmentPipeline
    pipeline = EnrichmentPipeline(config)
    stats = pipeline.run(limit=limit)
    console.print(f"[green]WhatsApp:[/] {stats['whatsapp']}  [cyan]Instagram:[/] {stats['instagram']}  [blue]Website:[/] {stats['website']}  [red]Errors:[/] {stats['errors']}")


@cli.command()
@click.option("--limit", default=None, type=int)
def score(limit):
    """Score all businesses and assign tiers (A/B/C)."""
    config = load_config()
    from src.db.connection import get_session
    from src.scoring.engine import run_scoring

    with get_session() as session:
        result = run_scoring(config, session, limit=limit)
    console.print(f"[green]Scored {result['scored']} businesses[/]")


@cli.command()
@click.argument("business_id")
@click.option("--touchpoint", default="initial_outreach")
@click.option("--channel", default="whatsapp")
def compose(business_id, touchpoint, channel):
    """Compose an outreach message for a business."""
    from src.db.connection import get_session
    from src.db.models import Business
    from src.agents.composer import compose_message

    with get_session() as session:
        biz = session.get(Business, business_id)
        if not biz:
            console.print(f"[red]Business {business_id} not found[/]")
            sys.exit(1)
        biz_dict = {
            "name": biz.name, "city": biz.city, "region": biz.region,
            "business_type": biz.business_type, "ig_handle": biz.ig_handle,
            "whatsapp_number": biz.whatsapp_number, "google_rating": biz.google_rating,
            "google_review_count": biz.google_review_count, "score": biz.score,
            "tier": biz.tier.value if biz.tier else "C",
        }

    msg = compose_message(biz_dict, touchpoint, channel)
    console.print(f"\n[bold]Message for {biz.name}:[/]")
    console.print(msg)


@cli.command()
@click.argument("message")
def classify(message):
    """Classify an inbound message intent."""
    from src.agents.classifier import classify_response
    result = classify_response(message)
    console.print(f"[bold]Intent:[/] {result.get('intent')}")
    console.print(f"[bold]Confidence:[/] {result.get('confidence', 0):.0%}")
    console.print(f"[bold]Summary:[/] {result.get('summary', '')}")


@cli.command()
@click.argument("question")
@click.option("--business-id", default=None)
def respond(question, business_id):
    """Answer a question from the knowledge base."""
    from src.agents.responder import answer_question
    ctx = {}
    if business_id:
        from src.db.connection import get_session
        from src.db.models import Business
        with get_session() as session:
            biz = session.get(Business, business_id)
            if biz:
                ctx = {"name": biz.name, "city": biz.city}
    answer = answer_question(question, ctx)
    console.print(answer)


@cli.command()
@click.option("--tier", type=click.Choice(["A", "B", "C", "all"]), default="A")
@click.option("--limit", default=10, show_default=True)
def sequence(tier, limit):
    """Run pending outreach sequence steps."""
    config = load_config()
    from src.db.connection import get_session
    from src.db.models import Business, BusinessTier
    from src.agents.orchestrator import OutreachOrchestrator

    orch = OutreachOrchestrator(config)
    with get_session() as session:
        result = orch.run_pending(session)
    console.print(f"[green]Processed {result['processed']} sequences, sent {result['sent']} messages[/]")


@cli.command()
@click.argument("business_id")
def listing(business_id):
    """Build a listing draft for a business."""
    from src.db.connection import get_session
    from src.db.models import Business
    from src.agents.listing_builder import build_listing

    with get_session() as session:
        biz = session.get(Business, business_id)
        if not biz:
            console.print(f"[red]Business {business_id} not found[/]")
            sys.exit(1)
        draft = build_listing(biz, session)
    console.print(f"[green]Listing draft created:[/] {draft.id}")
    console.print(f"[bold]Title:[/] {draft.title}")


@cli.command()
@click.argument("business_id")
def intake(business_id):
    """Advance a business through the intake pipeline."""
    from src.db.connection import get_session
    from src.intake.pipeline import advance_stage

    with get_session() as session:
        result = advance_stage(business_id, session)
    console.print(result)


@cli.command()
@click.option("--host", default="0.0.0.0", show_default=True)
@click.option("--port", default=8000, show_default=True)
def serve(host, port):
    """Start the webhook server."""
    import uvicorn
    uvicorn.run("src.agents.webhook_server:app", host=host, port=port, reload=False)


@cli.command()
def stats():
    """Show pipeline statistics."""
    from src.db.connection import get_session
    from src.db.models import Business, BusinessTier, OutreachStatus

    with get_session() as session:
        total = session.query(Business).count()
        tier_a = session.query(Business).filter_by(tier=BusinessTier.A).count()
        tier_b = session.query(Business).filter_by(tier=BusinessTier.B).count()
        tier_c = session.query(Business).filter_by(tier=BusinessTier.C).count()
        with_wa = session.query(Business).filter_by(whatsapp_verified=True).count()
        with_ig = session.query(Business).filter(Business.ig_handle.isnot(None)).count()

    table = Table(title="Pipeline Stats")
    table.add_column("Metric", style="cyan")
    table.add_column("Value", style="green")
    table.add_row("Total businesses", str(total))
    table.add_row("Tier A", str(tier_a))
    table.add_row("Tier B", str(tier_b))
    table.add_row("Tier C", str(tier_c))
    table.add_row("Verified WhatsApp", str(with_wa))
    table.add_row("Has Instagram", str(with_ig))
    console.print(table)


if __name__ == "__main__":
    cli()
