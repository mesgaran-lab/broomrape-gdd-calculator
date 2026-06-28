# Deployment Guide

## Prerequisites

- Docker 24+ and Docker Compose v2
- PostgreSQL 16 (pgvector extension) — provided by `docker-compose.yml`
- Redis 7 — provided by `docker-compose.yml`
- Google Gemini API key (for AI extraction)
- (Optional) AWS/R2 credentials for object storage

---

## Quick start (local development)

```bash
# 1. Clone and enter the repo
cd broomrape-gdd-calculator

# 2. Copy environment template
cp .env.example .env
# Edit .env — minimum required:
#   GEMINI_API_KEY=your_key_here

# 3. Start all services
docker compose up -d

# 4. Verify the API is up
curl http://localhost:8000/health
# → {"status": "ok"}

# 5. Browse the interactive API docs
open http://localhost:8000/docs
```

## First crawl

```bash
# Trigger a crawl for a single company (non-blocking, queued via Celery)
curl -X POST http://localhost:8000/admin/crawl \
  -H "Content-Type: application/json" \
  -d '{"company": "bayer"}'

# Or run all 20 companies
curl -X POST http://localhost:8000/admin/crawl \
  -H "Content-Type: application/json" \
  -d '{}'

# Monitor via Flower dashboard
open http://localhost:5555
```

## CLI usage

```bash
# Install locally for CLI
pip install -e ".[dev]"

# Initialise DB schema (if not using Docker)
hpid db-init

# Seed well-known weeds and crops
hpid db-seed

# Crawl a single company
hpid crawl bayer

# Extract a single PDF
hpid extract /path/to/label.pdf

# Process all pending extractions
hpid process-pending

# Run API server
hpid api --reload

# Quality report
hpid quality
```

---

## Production deployment

### Environment variables (required)

| Variable | Description |
|---|---|
| `DATABASE_URL` | Async PostgreSQL URL (`postgresql+asyncpg://...`) |
| `DATABASE_URL_SYNC` | Sync PostgreSQL URL (`postgresql://...`) |
| `REDIS_URL` | Redis URL |
| `GEMINI_API_KEY` | Google AI Studio API key |
| `STORAGE_BACKEND` | `local` / `s3` / `r2` |

### Supabase deployment

1. Create a Supabase project
2. Run `sql/schema.sql` in the SQL editor
3. Set `DATABASE_URL` to your Supabase connection string
4. Set `STORAGE_BACKEND=s3` with Supabase Storage S3-compatible endpoint

### Scaling workers

```bash
# Scale Celery workers
docker compose up -d --scale worker=4

# Or with dedicated queues
celery -A hpid.scheduler.celery_app worker \
  --queues=crawl,extraction \
  --concurrency=8 \
  --loglevel=info
```

### Scheduled crawls

Celery Beat runs the weekly crawl automatically when deployed.
Override the schedule via `CRAWL_SCHEDULE_CRON` (cron expression).

### Object storage (S3 / Cloudflare R2)

```bash
# .env for S3
STORAGE_BACKEND=s3
S3_BUCKET=hpid-documents
S3_REGION=us-east-1
AWS_ACCESS_KEY_ID=AKIAIOSFODNN7EXAMPLE
AWS_SECRET_ACCESS_KEY=wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY

# .env for Cloudflare R2
STORAGE_BACKEND=r2
S3_BUCKET=hpid-documents
S3_ENDPOINT_URL=https://<account_id>.r2.cloudflarestorage.com
AWS_ACCESS_KEY_ID=<r2_access_key>
AWS_SECRET_ACCESS_KEY=<r2_secret_key>
```

---

## Database migrations

```bash
# Generate a new migration after model changes
alembic revision --autogenerate -m "add_new_field"

# Apply migrations
alembic upgrade head

# Rollback one step
alembic downgrade -1
```

---

## Running tests

```bash
pip install -e ".[dev]"

# Full test suite (uses in-memory SQLite, no DB required)
pytest

# With coverage report
pytest --cov=hpid --cov-report=html

# Single test file
pytest tests/test_api.py -v
```

---

## Capacity planning

| Scale | Config |
|---|---|
| 10k products / 100k docs | Single server: 4 workers, local storage |
| 50k products / 500k docs | 8 workers, S3/R2 storage, read replica |
| 100k+ products | Kubernetes, auto-scaling workers, CDN for PDFs |

Storage estimate: average herbicide label PDF ≈ 500 KB  
→ 100,000 PDFs ≈ 50 GB  
→ Cloudflare R2 cost: ~$0.75/month storage + $0.03/GB egress
