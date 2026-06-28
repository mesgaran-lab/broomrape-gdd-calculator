"""HPID command-line interface."""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path
from typing import Optional

import click


@click.group()
def main():
    """Herbicide Product Intelligence Database CLI."""


# ── Database ──────────────────────────────────────────────────────────────────

@main.command()
def db_init():
    """Create all database tables (runs sql/schema.sql)."""
    from hpid.config import settings
    import psycopg2

    schema_path = Path(__file__).resolve().parent.parent / "sql" / "schema.sql"
    click.echo(f"Applying schema from {schema_path} ...")

    url = settings.database_url_sync
    conn = psycopg2.connect(url)
    conn.autocommit = True
    with conn.cursor() as cur:
        cur.execute(schema_path.read_text())
    conn.close()
    click.echo("Database initialised.")


@main.command()
def db_seed():
    """Seed well-known weeds and crops."""
    asyncio.run(_seed())


async def _seed():
    from hpid.database.connection import get_async_session
    from hpid.database.models import Weed, Crop
    from hpid.normalizer.taxonomy import KNOWN_WEEDS, KNOWN_CROPS
    from sqlalchemy import select

    async with get_async_session() as session:
        for w in KNOWN_WEEDS:
            existing = await session.execute(
                select(Weed).where(Weed.common_name.ilike(w["common_name"]))
            )
            if not existing.scalar_one_or_none():
                session.add(Weed(**w))

        for c in KNOWN_CROPS:
            existing = await session.execute(
                select(Crop).where(Crop.crop_name.ilike(c["crop_name"]))
            )
            if not existing.scalar_one_or_none():
                session.add(Crop(**c))

    click.echo(f"Seeded {len(KNOWN_WEEDS)} weeds and {len(KNOWN_CROPS)} crops.")


# ── Crawler ───────────────────────────────────────────────────────────────────

@main.command()
@click.argument("company", required=False)
def crawl(company: Optional[str]):
    """Run crawler for a specific company (or all)."""
    import subprocess

    companies = [company] if company else [
        "bayer", "syngenta", "corteva", "basf", "fmc",
        "valent", "upl", "nufarm", "albaugh", "adama",
        "summitagro", "atticus", "gowan", "helena", "drexel",
        "winfield", "tenkoz", "sipcam", "amvac", "loveland",
    ]

    for c in companies:
        click.echo(f"Crawling {c} ...")
        result = subprocess.run(
            ["scrapy", "crawl", c],
            capture_output=False,
        )
        if result.returncode != 0:
            click.echo(f"  FAILED: {c}", err=True)


# ── Extraction ────────────────────────────────────────────────────────────────

@main.command()
@click.argument("pdf_path")
def extract(pdf_path: str):
    """Run AI extraction on a single PDF file and print JSON."""
    import json
    from hpid.parser.ai_extractor import AIExtractor

    extractor = AIExtractor()
    result = extractor.extract_from_pdf(Path(pdf_path))
    click.echo(json.dumps(result, indent=2, default=str))


@main.command()
def process_pending():
    """Queue AI extraction for all pending documents via Celery."""
    from hpid.scheduler.tasks import process_pending_extractions

    result = process_pending_extractions.delay()
    click.echo(f"Queued: task_id={result.id}")


# ── API ───────────────────────────────────────────────────────────────────────

@main.command()
@click.option("--host", default="0.0.0.0")
@click.option("--port", default=8000, type=int)
@click.option("--reload", is_flag=True)
def api(host: str, port: int, reload: bool):
    """Start the FastAPI development server."""
    import uvicorn
    uvicorn.run("hpid.api.main:app", host=host, port=port, reload=reload)


# ── Quality ───────────────────────────────────────────────────────────────────

@main.command()
def quality():
    """Run quality check and print report."""
    import json
    from hpid.scheduler.tasks import run_quality_check

    result = run_quality_check()
    click.echo(json.dumps(result, indent=2, default=str))


if __name__ == "__main__":
    main()
