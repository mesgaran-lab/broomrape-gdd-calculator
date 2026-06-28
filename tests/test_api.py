"""Tests: FastAPI endpoints."""

from __future__ import annotations

import pytest
import pytest_asyncio


@pytest.mark.asyncio
async def test_root(api_client):
    resp = await api_client.get("/")
    assert resp.status_code == 200
    data = resp.json()
    assert data["name"] == "HPID API"
    assert "endpoints" in data


@pytest.mark.asyncio
async def test_health(api_client):
    resp = await api_client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"


@pytest.mark.asyncio
async def test_list_companies_empty(api_client):
    resp = await api_client.get("/companies")
    assert resp.status_code == 200
    assert isinstance(resp.json(), list)


@pytest.mark.asyncio
async def test_list_products_empty(api_client):
    resp = await api_client.get("/products")
    assert resp.status_code == 200
    data = resp.json()
    assert "items" in data
    assert "total" in data


@pytest.mark.asyncio
async def test_search_products(api_client):
    resp = await api_client.get("/products/search?q=glyphosate")
    assert resp.status_code == 200
    data = resp.json()
    assert "items" in data


@pytest.mark.asyncio
async def test_get_product_not_found(api_client):
    resp = await api_client.get("/products/00000000-0000-0000-0000-000000000000")
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_get_company_not_found(api_client):
    resp = await api_client.get("/companies/nonexistent")
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_products_by_hrac(api_client):
    resp = await api_client.get("/products/hrac/G")
    assert resp.status_code == 200
    assert isinstance(resp.json(), list)


@pytest.mark.asyncio
async def test_products_by_crop(api_client):
    resp = await api_client.get("/products/crop/corn")
    assert resp.status_code == 200
    assert isinstance(resp.json(), list)


@pytest.mark.asyncio
async def test_products_by_weed(api_client):
    resp = await api_client.get("/products/weed/palmer+amaranth")
    assert resp.status_code == 200
    assert isinstance(resp.json(), list)


@pytest.mark.asyncio
async def test_products_by_ingredient(api_client):
    resp = await api_client.get("/products/ingredient/glyphosate")
    assert resp.status_code == 200
    assert isinstance(resp.json(), list)


@pytest.mark.asyncio
async def test_documents_not_found(api_client):
    resp = await api_client.get("/documents/00000000-0000-0000-0000-000000000000")
    assert resp.status_code == 200  # returns empty list, not 404
    assert resp.json() == []


@pytest.mark.asyncio
async def test_get_product_with_data(api_client, test_herbicide):
    resp = await api_client.get(f"/products/{test_herbicide.product_id}")
    assert resp.status_code == 200
    data = resp.json()
    assert data["product_name"] == "TestHerbicide 4L"
    assert data["epa_registration_number"] == "264-9999"
    assert data["formulation_type"] == "SL"


@pytest.mark.asyncio
async def test_documents_for_product(api_client, test_herbicide, test_document):
    resp = await api_client.get(f"/documents/{test_herbicide.product_id}")
    assert resp.status_code == 200
    docs = resp.json()
    assert len(docs) >= 1
    assert docs[0]["document_type"] == "federal_label"


@pytest.mark.asyncio
async def test_pagination(api_client, test_herbicide):
    resp = await api_client.get("/products?offset=0&limit=10")
    assert resp.status_code == 200
    data = resp.json()
    assert data["offset"] == 0
    assert data["limit"] == 10
    assert len(data["items"]) <= 10


@pytest.mark.asyncio
async def test_pagination_limit_enforced(api_client):
    resp = await api_client.get("/products?limit=999")
    assert resp.status_code == 422  # FastAPI validation


@pytest.mark.asyncio
async def test_search_requires_min_chars(api_client):
    resp = await api_client.get("/products/search?q=a")
    assert resp.status_code == 422
