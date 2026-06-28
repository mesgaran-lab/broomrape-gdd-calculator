"""FastAPI application entry point."""

from __future__ import annotations

from contextlib import asynccontextmanager

import structlog
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from hpid.api.routers import admin, companies, documents, products
from hpid.config import settings

logger = structlog.get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("HPID API starting up", version="0.1.0")
    yield
    logger.info("HPID API shutting down")


app = FastAPI(
    title="Herbicide Product Intelligence Database API",
    description=(
        "Structured herbicide product data: labels, active ingredients, "
        "crops, weeds, use rates, and restrictions from 20 crop protection companies."
    ),
    version="0.1.0",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

# ── CORS ──────────────────────────────────────────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.api_cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)

# ── Routers ───────────────────────────────────────────────────────────────────
app.include_router(companies.router)
app.include_router(products.router)
app.include_router(documents.router)
app.include_router(admin.router)


# ── Root ──────────────────────────────────────────────────────────────────────
@app.get("/", include_in_schema=False)
async def root() -> dict:
    return {
        "name": "HPID API",
        "version": "0.1.0",
        "docs": "/docs",
        "endpoints": {
            "companies":    "/companies",
            "products":     "/products",
            "search":       "/products/search?q=glyphosate",
            "by_company":   "/products/company/bayer",
            "by_hrac":      "/products/hrac/G",
            "by_crop":      "/products/crop/corn",
            "by_weed":      "/products/weed/palmer+amaranth",
            "by_ingredient":"/products/ingredient/glyphosate",
            "documents":    "/documents/{product_id}",
        },
    }


@app.get("/health")
async def health() -> dict:
    return {"status": "ok"}


# ── Exception handlers ────────────────────────────────────────────────────────
@app.exception_handler(Exception)
async def generic_error_handler(request, exc):
    logger.error("Unhandled exception", exc=str(exc))
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error"},
    )
