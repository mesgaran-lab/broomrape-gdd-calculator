"""Celery application configuration."""

from __future__ import annotations

from celery import Celery
from celery.schedules import crontab

from hpid.config import settings

celery_app = Celery(
    "hpid",
    broker=settings.redis_url,
    backend=settings.redis_url,
    include=["hpid.scheduler.tasks"],
)

celery_app.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    result_expires=86400,
)

# ── Beat schedule (periodic tasks) ────────────────────────────────────────

celery_app.conf.beat_schedule = {
    "weekly-full-crawl": {
        "task": "hpid.scheduler.tasks.crawl_all_companies",
        "schedule": crontab(hour=2, minute=0, day_of_week=0),  # Sunday 02:00 UTC
        "args": [],
    },
    "daily-extraction-queue": {
        "task": "hpid.scheduler.tasks.process_pending_extractions",
        "schedule": crontab(hour=4, minute=0),  # daily 04:00 UTC
        "args": [],
    },
    "daily-taxonomy-sync": {
        "task": "hpid.scheduler.tasks.sync_taxonomy",
        "schedule": crontab(hour=6, minute=0, day_of_week=1),  # Monday 06:00 UTC
        "args": [],
    },
    "daily-quality-check": {
        "task": "hpid.scheduler.tasks.run_quality_check",
        "schedule": crontab(hour=5, minute=0),  # daily 05:00 UTC
        "args": [],
    },
}
