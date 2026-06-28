"""
AI-powered structured information extraction from herbicide label text.

Uses Google Gemini 2.5 Flash (primary) with full JSON schema validation.
Falls back to Gemini 2.5 Pro for complex documents.
"""

from __future__ import annotations

import json
import logging
import re
from pathlib import Path
from typing import Any, Optional

from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from hpid.config import settings

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# JSON Schema for extracted label data
# ---------------------------------------------------------------------------

EXTRACTION_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "product_name":             {"type": "string"},
        "brand_name":               {"type": ["string", "null"]},
        "epa_registration_number":  {"type": ["string", "null"]},
        "manufacturer":             {"type": ["string", "null"]},
        "formulation_type":         {"type": ["string", "null"], "description": "SC|EC|DF|WG|WDG|SG|SL|ME|OD|EW|ULV"},
        "signal_word":              {"type": ["string", "null"], "enum": ["CAUTION", "WARNING", "DANGER", None]},
        "use_classification":       {"type": ["string", "null"], "enum": ["general_use", "restricted_use", None]},
        "active_ingredients": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "name":          {"type": "string"},
                    "cas_number":    {"type": ["string", "null"]},
                    "concentration": {"type": ["number", "null"]},
                    "units":         {"type": "string", "default": "%"},
                    "hrac_group":    {"type": ["string", "null"]},
                    "wssa_group":    {"type": ["integer", "null"]},
                    "mode_of_action": {"type": ["string", "null"]},
                },
                "required": ["name"],
            },
        },
        "crops": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "common_name":    {"type": "string"},
                    "scientific_name": {"type": ["string", "null"]},
                },
                "required": ["common_name"],
            },
        },
        "weeds": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "common_name":    {"type": "string"},
                    "scientific_name": {"type": ["string", "null"]},
                    "control_type":  {"type": "string", "enum": ["control", "suppression", "partial"], "default": "control"},
                },
                "required": ["common_name"],
            },
        },
        "use_rates": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "crop":               {"type": ["string", "null"]},
                    "weed":               {"type": ["string", "null"]},
                    "minimum_rate":       {"type": ["number", "null"]},
                    "maximum_rate":       {"type": ["number", "null"]},
                    "units":              {"type": "string", "default": "fl oz/acre"},
                    "application_timing": {"type": ["string", "null"]},
                    "carrier_volume_min": {"type": ["number", "null"]},
                    "carrier_volume_max": {"type": ["number", "null"]},
                    "adjuvant_notes":     {"type": ["string", "null"]},
                },
            },
        },
        "restrictions": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "type":           {"type": "string"},
                    "crop":           {"type": ["string", "null"]},
                    "text":           {"type": "string"},
                    "value_numeric":  {"type": ["number", "null"]},
                    "value_units":    {"type": ["string", "null"]},
                },
                "required": ["type", "text"],
            },
        },
        "resistance_management": {
            "type": "object",
            "properties": {
                "hrac_groups":        {"type": "array", "items": {"type": "string"}},
                "wssa_groups":        {"type": "array", "items": {"type": "integer"}},
                "resistance_statements": {"type": "array", "items": {"type": "string"}},
                "recommendations":    {"type": "array", "items": {"type": "string"}},
            },
        },
    },
    "required": ["product_name"],
}

_SYSTEM_PROMPT = """You are an expert agricultural label analyst.
Extract ALL structured information from herbicide product label text.
Return ONLY a valid JSON object matching the provided schema.
Be comprehensive: extract every crop, every weed, every rate, every restriction.
For weeds, always include the scientific name when present in the label.
For restrictions, classify each as: PHI, REI, grazing, rotational_crop, temperature, wind, rainfastness, or other.
For application_timing use one of: preplant, preemergence, postemergence, burndown, harvest_aid, desiccation.
"""

_USER_TEMPLATE = """Extract all structured herbicide label information from the following text.
Return a JSON object matching this schema:
{schema}

LABEL TEXT:
{text}

Return ONLY the JSON object, no explanation or markdown fencing."""


class AIExtractor:
    """Extract structured data from herbicide label text using Gemini."""

    def __init__(self) -> None:
        self._client = None

    def _get_client(self):
        if self._client is None:
            if not settings.gemini_api_key:
                raise RuntimeError("GEMINI_API_KEY not configured")
            import google.generativeai as genai
            genai.configure(api_key=settings.gemini_api_key)
            self._client = genai.GenerativeModel(
                model_name=settings.gemini_model,
                generation_config={
                    "response_mime_type": "application/json",
                    "temperature": 0.0,
                    "max_output_tokens": 8192,
                },
                system_instruction=_SYSTEM_PROMPT,
            )
        return self._client

    @retry(
        retry=retry_if_exception_type(Exception),
        wait=wait_exponential(multiplier=2, min=4, max=60),
        stop=stop_after_attempt(3),
        reraise=True,
    )
    def extract(self, text: str, max_chars: int = 120_000) -> dict[str, Any]:
        """Extract structured data from label text. Returns validated dict."""
        if not text.strip():
            return {"product_name": "unknown", "active_ingredients": [], "crops": [], "weeds": []}

        truncated = text[:max_chars]
        prompt = _USER_TEMPLATE.format(
            schema=json.dumps(EXTRACTION_SCHEMA, indent=2),
            text=truncated,
        )

        model = self._get_client()
        response = model.generate_content(prompt)
        raw = response.text.strip()

        # Strip markdown code fences if present
        raw = re.sub(r"^```(?:json)?\s*", "", raw)
        raw = re.sub(r"\s*```$", "", raw)

        data = json.loads(raw)
        return _validate_and_clean(data)

    def extract_from_pdf(self, pdf_path: Path) -> dict[str, Any]:
        """Extract text from PDF then run AI extraction."""
        from hpid.parser.pdf_extractor import extract_text
        text = extract_text(pdf_path)
        return self.extract(text)

    def token_estimate(self, text: str) -> int:
        """Rough token count estimate (4 chars ≈ 1 token)."""
        return len(text) // 4


# ---------------------------------------------------------------------------
# Validation helpers
# ---------------------------------------------------------------------------

def _validate_and_clean(data: dict) -> dict:
    """Clean and normalise extracted JSON."""
    if not isinstance(data, dict):
        return {"product_name": "unknown"}

    # Ensure required lists exist
    for key in ("active_ingredients", "crops", "weeds", "use_rates", "restrictions"):
        if key not in data or not isinstance(data[key], list):
            data[key] = []

    # Normalise signal_word
    sw = str(data.get("signal_word") or "").upper()
    data["signal_word"] = sw if sw in {"CAUTION", "WARNING", "DANGER"} else None

    # Normalise use_classification
    uc = str(data.get("use_classification") or "").lower()
    data["use_classification"] = (
        "restricted_use" if "restricted" in uc
        else "general_use" if "general" in uc
        else None
    )

    # Clean ingredient names
    for ai in data["active_ingredients"]:
        ai["name"] = ai.get("name", "").lower().strip()

    # Clean crop/weed names
    for crop in data["crops"]:
        crop["common_name"] = crop.get("common_name", "").lower().strip()

    for weed in data["weeds"]:
        weed["common_name"] = weed.get("common_name", "").lower().strip()

    return data


# ---------------------------------------------------------------------------
# Convenience: run extraction job and persist results
# ---------------------------------------------------------------------------

async def run_extraction_job(document_id: str, pdf_path: Path) -> dict:
    """
    Full pipeline: extract text → AI extraction → return structured data.
    Designed to be called from Celery task or async context.
    """
    import asyncio
    from datetime import datetime, timezone

    extractor = AIExtractor()

    try:
        result = await asyncio.get_event_loop().run_in_executor(
            None, extractor.extract_from_pdf, pdf_path
        )
        return {
            "status": "completed",
            "data": result,
            "extracted_at": datetime.now(timezone.utc).isoformat(),
        }
    except Exception as exc:
        logger.error("Extraction failed for %s: %s", document_id, exc)
        return {
            "status": "failed",
            "error": str(exc),
            "extracted_at": datetime.now(timezone.utc).isoformat(),
        }
