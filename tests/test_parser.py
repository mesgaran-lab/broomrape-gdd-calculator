"""Tests: PDF parser and AI extractor (unit tests with mocking)."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from hpid.parser.ai_extractor import _validate_and_clean, EXTRACTION_SCHEMA


# ---------------------------------------------------------------------------
# validate_and_clean
# ---------------------------------------------------------------------------

def test_validate_clean_minimal():
    result = _validate_and_clean({"product_name": "TestHerb 2SC"})
    assert result["product_name"] == "TestHerb 2SC"
    assert result["active_ingredients"] == []
    assert result["crops"] == []
    assert result["weeds"] == []


def test_validate_clean_signal_word_normalised():
    result = _validate_and_clean({
        "product_name": "X",
        "signal_word": "caution",
    })
    assert result["signal_word"] == "CAUTION"


def test_validate_clean_invalid_signal_word():
    result = _validate_and_clean({
        "product_name": "X",
        "signal_word": "UNKNOWN",
    })
    assert result["signal_word"] is None


def test_validate_clean_use_classification_restricted():
    result = _validate_and_clean({
        "product_name": "X",
        "use_classification": "Restricted Use Pesticide",
    })
    assert result["use_classification"] == "restricted_use"


def test_validate_clean_use_classification_general():
    result = _validate_and_clean({
        "product_name": "X",
        "use_classification": "For general use",
    })
    assert result["use_classification"] == "general_use"


def test_validate_clean_ingredient_names_lowercased():
    result = _validate_and_clean({
        "product_name": "X",
        "active_ingredients": [{"name": "GLYPHOSATE", "concentration": 41.5}],
    })
    assert result["active_ingredients"][0]["name"] == "glyphosate"


def test_validate_clean_weed_names_lowercased():
    result = _validate_and_clean({
        "product_name": "X",
        "weeds": [{"common_name": "PALMER AMARANTH", "scientific_name": "Amaranthus palmeri"}],
    })
    assert result["weeds"][0]["common_name"] == "palmer amaranth"


def test_validate_clean_non_dict_input():
    result = _validate_and_clean("not a dict")
    assert result["product_name"] == "unknown"


def test_validate_clean_missing_lists_initialised():
    result = _validate_and_clean({"product_name": "X", "active_ingredients": None})
    assert isinstance(result["active_ingredients"], list)


# ---------------------------------------------------------------------------
# AIExtractor (mocked)
# ---------------------------------------------------------------------------

@patch("hpid.parser.ai_extractor.AIExtractor._get_client")
def test_extract_calls_gemini(mock_client):
    """AIExtractor.extract() should call the Gemini API and parse JSON."""
    from hpid.parser.ai_extractor import AIExtractor

    mock_response = MagicMock()
    mock_response.text = json.dumps({
        "product_name": "Liberty Ultra Herbicide",
        "epa_registration_number": "264-1012",
        "signal_word": "CAUTION",
        "use_classification": "general_use",
        "active_ingredients": [
            {"name": "glufosinate-ammonium", "concentration": 22.76, "units": "%"}
        ],
        "crops": [{"common_name": "corn"}, {"common_name": "soybean"}],
        "weeds": [
            {"common_name": "palmer amaranth", "scientific_name": "Amaranthus palmeri"}
        ],
        "use_rates": [],
        "restrictions": [],
    })

    mock_model = MagicMock()
    mock_model.generate_content.return_value = mock_response
    mock_client.return_value = mock_model

    extractor = AIExtractor()
    result = extractor.extract("dummy label text")

    assert result["product_name"] == "Liberty Ultra Herbicide"
    assert result["epa_registration_number"] == "264-1012"
    assert result["signal_word"] == "CAUTION"
    assert len(result["active_ingredients"]) == 1
    assert result["active_ingredients"][0]["name"] == "glufosinate-ammonium"
    assert len(result["crops"]) == 2
    assert len(result["weeds"]) == 1


@patch("hpid.parser.ai_extractor.AIExtractor._get_client")
def test_extract_empty_text(mock_client):
    """Empty text should return minimal dict without calling the API."""
    from hpid.parser.ai_extractor import AIExtractor

    extractor = AIExtractor()
    result = extractor.extract("   ")

    mock_client.assert_not_called()
    assert result["product_name"] == "unknown"


# ---------------------------------------------------------------------------
# PDF text extractor (mocked)
# ---------------------------------------------------------------------------

def test_extract_text_file_not_found():
    from hpid.parser.pdf_extractor import extract_text
    with pytest.raises(FileNotFoundError):
        extract_text(Path("/nonexistent/path/label.pdf"))


@patch("hpid.parser.pdf_extractor._try_pdfplumber")
@patch("hpid.parser.pdf_extractor._try_docling")
def test_extract_text_falls_back_to_pdfplumber(mock_docling, mock_pdfplumber, tmp_path):
    """When docling fails, should fall back to pdfplumber."""
    from hpid.parser.pdf_extractor import extract_text

    dummy_pdf = tmp_path / "label.pdf"
    dummy_pdf.write_bytes(b"%PDF-1.4 fake content")

    mock_docling.return_value = None
    mock_pdfplumber.return_value = "Extracted text from pdfplumber " * 20

    result = extract_text(dummy_pdf)
    assert "pdfplumber" in result
