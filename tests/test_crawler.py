"""Tests: crawler helpers and document classification."""

from __future__ import annotations

import pytest

from hpid.crawler.spiders.base_spider import _classify_document, _extract_state
from hpid.crawler.pipelines import _slugify, _doc_type_to_dir


# ---------------------------------------------------------------------------
# Document classifier
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("url,text,expected", [
    ("https://example.com/liberty-ultra-label.pdf", "Federal Label", "federal_label"),
    ("https://example.com/liberty-ultra-state-label-CA.pdf", "California Label", "state_label"),
    ("https://example.com/supplemental-label.pdf", "Supplemental Label", "supplemental_label"),
    ("https://example.com/sln-registration.pdf", "SLN Label", "sln_label"),
    ("https://example.com/product-sds.pdf", "Safety Data Sheet", "sds"),
    ("https://example.com/msds.pdf", "MSDS", "sds"),
    ("https://example.com/tech-bulletin.pdf", "Technical Bulletin", "technical_bulletin"),
    ("https://example.com/product-guide.pdf", "Product Guide", "product_guide"),
    ("https://example.com/crop-guide.pdf", "Corn Crop Guide", "crop_guide"),
    ("https://example.com/tank-mix-chart.pdf", "Tank Mix Guide", "tank_mix_guide"),
    ("https://example.com/stewardship.pdf", "Stewardship Guide", "stewardship"),
    ("https://example.com/resistance-management.pdf", "Resistance Management", "resistance_management"),
    ("https://example.com/unknown.pdf", "Download", "federal_label"),
])
def test_classify_document(url, text, expected):
    assert _classify_document(url, text) == expected


# ---------------------------------------------------------------------------
# State extraction
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("text,expected", [
    ("California CA state label", "CA"),
    ("TX label for Texas", "TX"),
    ("Federal Label", None),
    ("state-label-OH", "OH"),
    ("no state here", None),
])
def test_extract_state(text, expected):
    assert _extract_state(text) == expected


# ---------------------------------------------------------------------------
# Pipeline helpers
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("text,expected", [
    ("Liberty Ultra Herbicide", "liberty-ultra-herbicide"),
    ("Enlist One®", "enlist-one"),
    ("XtendiMax® with VaporGrip® Technology", "xtendimax-with-vaporgrip-technology"),
    ("  Spaces  ", "spaces"),
])
def test_slugify(text, expected):
    result = _slugify(text)
    assert result == expected[:80]


@pytest.mark.parametrize("doc_type,expected_dir", [
    ("federal_label",        "labels"),
    ("state_label",          "labels"),
    ("supplemental_label",   "labels"),
    ("sln_label",            "labels"),
    ("sds",                  "sds"),
    ("technical_bulletin",   "technical"),
    ("product_guide",        "guides"),
    ("crop_guide",           "guides"),
    ("tank_mix_guide",       "guides"),
    ("stewardship",          "stewardship"),
    ("resistance_management", "stewardship"),
    ("unknown_type",         "other"),
])
def test_doc_type_to_dir(doc_type, expected_dir):
    assert _doc_type_to_dir(doc_type) == expected_dir


# ---------------------------------------------------------------------------
# Spider definitions
# ---------------------------------------------------------------------------

def test_all_company_spiders_importable():
    """Verify all 20 company spiders can be imported without errors."""
    from hpid.crawler.spiders.all_companies import (
        BayerSpider, SyngentaSpider, CortevaSpider, BASFSpider, FMCSpider,
        ValentSpider, UPLSpider, NufarmSpider, AlbaughSpider, ADAMASpider,
        SummitAgroSpider, AtticusSpider, GowanSpider, HelenaSpider, DrexelSpider,
        WinfieldSpider, TenkozSpider, SipcamSpider, AMVACSpider, LovelandSpider,
    )

    spiders = [
        BayerSpider, SyngentaSpider, CortevaSpider, BASFSpider, FMCSpider,
        ValentSpider, UPLSpider, NufarmSpider, AlbaughSpider, ADAMASpider,
        SummitAgroSpider, AtticusSpider, GowanSpider, HelenaSpider, DrexelSpider,
        WinfieldSpider, TenkozSpider, SipcamSpider, AMVACSpider, LovelandSpider,
    ]
    assert len(spiders) == 20


def test_all_spiders_have_required_attrs():
    from hpid.crawler.spiders.all_companies import (
        BayerSpider, SyngentaSpider, CortevaSpider, BASFSpider, FMCSpider,
        ValentSpider, UPLSpider, NufarmSpider, AlbaughSpider, ADAMASpider,
        SummitAgroSpider, AtticusSpider, GowanSpider, HelenaSpider, DrexelSpider,
        WinfieldSpider, TenkozSpider, SipcamSpider, AMVACSpider, LovelandSpider,
    )
    for SpiderClass in [
        BayerSpider, SyngentaSpider, CortevaSpider, BASFSpider, FMCSpider,
        ValentSpider, UPLSpider, NufarmSpider, AlbaughSpider, ADAMASpider,
        SummitAgroSpider, AtticusSpider, GowanSpider, HelenaSpider, DrexelSpider,
        WinfieldSpider, TenkozSpider, SipcamSpider, AMVACSpider, LovelandSpider,
    ]:
        assert hasattr(SpiderClass, "name"), f"{SpiderClass.__name__} missing 'name'"
        assert hasattr(SpiderClass, "company_short_name"), f"{SpiderClass.__name__} missing 'company_short_name'"
        assert hasattr(SpiderClass, "start_urls"), f"{SpiderClass.__name__} missing 'start_urls'"
        assert len(SpiderClass.start_urls) > 0, f"{SpiderClass.__name__} has empty start_urls"
