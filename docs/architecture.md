# HPID Architecture

## Overview

The Herbicide Product Intelligence Database (HPID) is a data pipeline that
continuously crawls crop protection company websites, downloads herbicide
label PDFs, extracts structured information using AI, and serves the data
through a REST API.

```
┌─────────────────────────────────────────────────────────────────┐
│                         HPID System                             │
│                                                                 │
│  ┌──────────┐    ┌──────────┐    ┌──────────┐    ┌──────────┐  │
│  │ Scrapy   │    │  PDF     │    │  AI      │    │ FastAPI  │  │
│  │ Crawler  │───▶│ Download │───▶│ Extract  │───▶│   API    │  │
│  │ (20 cos) │    │ & Store  │    │ (Gemini) │    │          │  │
│  └──────────┘    └──────────┘    └──────────┘    └──────────┘  │
│        │               │               │               │        │
│        ▼               ▼               ▼               ▼        │
│  ┌──────────┐    ┌──────────┐    ┌──────────┐    ┌──────────┐  │
│  │  Celery  │    │  S3/R2   │    │PostgreSQL│    │  Redis   │  │
│  │ Scheduler│    │  Storage │    │   DB     │    │  Queue   │  │
│  └──────────┘    └──────────┘    └──────────┘    └──────────┘  │
└─────────────────────────────────────────────────────────────────┘
```

## Components

### 1. Web Crawler (`hpid/crawler/`)

- **Framework**: Scrapy 2.11 with `scrapy-playwright` for JavaScript-heavy sites
- **Spiders**: 20 company-specific spiders in `spiders/all_companies.py`
- **Base spider**: `BaseHerbicideSpider` handles link-following, PDF discovery, and document-type classification
- **Pipelines**:
  - `DocumentPipeline` – downloads PDFs into company/product directory tree
  - `DatabasePipeline` – upserts products and documents into PostgreSQL
- **Document types classified**: federal labels, state labels, supplemental labels, SLN labels, SDS, technical bulletins, product guides, crop guides, tank mix guides, stewardship, resistance management

### 2. PDF Downloader (`hpid/downloader/`)

- Async HTTP client (`httpx`) with retry and exponential backoff
- SHA-256 deduplication – skips unchanged documents
- Organises downloads: `documents/{company}/{product}/{labels|sds|technical|guides|stewardship}/`
- Supports concurrent batch downloads

### 3. PDF Parser (`hpid/parser/pdf_extractor.py`)

Extraction strategy (cascading fallback):
1. **Docling** – best for structured text and tables
2. **pdfplumber** – fast, handles standard text-layer PDFs
3. **PyPDF2** – simple fallback
4. **Tesseract OCR** via `pdf2image` – for scanned/image-only PDFs

### 4. AI Extraction Pipeline (`hpid/parser/ai_extractor.py`)

- **Model**: Google Gemini 2.5 Flash (configurable)
- **Input**: extracted label text (up to 120k characters)
- **Output**: validated JSON matching `EXTRACTION_SCHEMA`
- Extracts: product info, active ingredients, crops, weeds, use rates, restrictions, resistance management
- Retries on transient API errors (3 attempts, exponential backoff)

### 5. Database (`hpid/database/`)

- **ORM**: SQLAlchemy 2.0 (async)
- **Migrations**: Alembic
- **Repository pattern**: `ProductRepository`, `DocumentRepository`
- See `sql/schema.sql` for full normalized schema

### 6. Object Storage (`hpid/storage/`)

Three backends, configured by `STORAGE_BACKEND`:
- `local` – filesystem (default, zero-config)
- `s3` – AWS S3
- `r2` – Cloudflare R2 (S3-compatible)

### 7. Task Scheduler (`hpid/scheduler/`)

- **Celery** with Redis broker
- **Beat schedule**:
  - Weekly full crawl (Sunday 02:00 UTC)
  - Daily AI extraction queue (04:00 UTC)
  - Weekly taxonomy sync (Monday 06:00 UTC)
  - Daily quality check (05:00 UTC)

### 8. REST API (`hpid/api/`)

- **Framework**: FastAPI 0.111
- **Endpoints**: see `docs/api.md`
- Async SQLAlchemy sessions per request
- Pydantic v2 response schemas

### 9. Taxonomy Normalizer (`hpid/normalizer/`)

- GBIF Species API – resolves accepted scientific names
- USDA PLANTS API – common names, USDA symbols
- Bootstrapped with 40 well-known weeds and 37 crops

## Data Flow

```
Company website
    │
    ▼
Scrapy spider (follows links, finds PDFs)
    │
    ├──▶ HerbicideItem ──▶ DatabasePipeline ──▶ herbicides table
    │
    └──▶ DocumentItem ───▶ DocumentPipeline ──▶ download PDF
                               │
                               ▼
                        local disk / S3 / R2
                               │
                               ▼
                    documents table (checksum, path, status=pending)
                               │
                               ▼
                    Celery task: extract_document
                               │
                               ├──▶ PDF text extraction (Docling/OCR)
                               │
                               └──▶ Gemini 2.5 Flash
                                        │
                                        ▼
                              validated JSON
                                        │
                                        ▼
                    Persist to: herbicide_active_ingredients,
                                herbicide_crops, herbicide_weeds,
                                use_rates, restrictions, ...
```

## Scalability

The system is designed for 10,000+ products and 100,000+ documents:

- Scrapy's async request handling (4 concurrent per domain)
- Celery workers scale horizontally
- PostgreSQL with proper indexes and gin trigram search
- S3/R2 for unlimited PDF storage
- Async FastAPI with connection pool (10 + 20 overflow)
- pgvector for RAG/embedding search (WeedChat integration)
