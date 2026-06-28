# HPID REST API Reference

Base URL: `http://localhost:8000`  
Interactive docs: `http://localhost:8000/docs`  
ReDoc: `http://localhost:8000/redoc`

---

## Companies

### `GET /companies`
List all active companies.

**Response**
```json
[
  {
    "company_id": "uuid",
    "company_name": "Bayer Crop Science",
    "short_name": "bayer",
    "website": "https://www.cropscience.bayer.us",
    "country": "US"
  }
]
```

### `GET /companies/{short_name}`
Get a single company by short name (e.g. `bayer`, `syngenta`).

---

## Products

### `GET /products`
List all herbicide products (paginated).

**Query params**
- `company_id` (UUID, optional)
- `offset` (int, default: 0)
- `limit` (int, default: 50, max: 200)

**Response**
```json
{
  "total": 1,
  "offset": 0,
  "limit": 50,
  "items": [
    {
      "product_id": "uuid",
      "product_name": "Liberty Ultra Herbicide",
      "epa_registration_number": "264-1012",
      "formulation_type": "SL",
      "signal_word": "CAUTION",
      "use_classification": "general_use",
      "company": { ... }
    }
  ]
}
```

### `GET /products/{product_id}`
Get full product detail including documents, use rates, and restrictions.

### `GET /products/search?q={term}`
Full-text search across product names.

### `GET /products/company/{short_name}`
All products from a specific company.

### `GET /products/hrac/{group}`
All products with a given HRAC group (e.g. `G`, `B`, `E`, `O`).

**Example**: `GET /products/hrac/G` → all glyphosate-class products

### `GET /products/crop/{crop_name}`
All products labeled for a crop.

**Example**: `GET /products/crop/corn`

### `GET /products/weed/{weed_name}`
All products labeled for a weed.

**Example**: `GET /products/weed/palmer+amaranth`

### `GET /products/ingredient/{ingredient_name}`
All products containing an active ingredient.

**Example**: `GET /products/ingredient/glufosinate`

---

## Documents

### `GET /documents/{product_id}`
All documents for a product.

**Response**
```json
[
  {
    "document_id": "uuid",
    "document_type": "federal_label",
    "document_title": "Liberty Ultra Federal Label",
    "state_code": null,
    "publication_date": "2023-01-15",
    "revision_date": "2024-03-01",
    "pdf_url": "https://example.com/label.pdf",
    "extraction_status": "completed",
    "is_superseded": false
  }
]
```

### `GET /documents/doc/{document_id}`
Get a single document by ID.

### `GET /documents/doc/{document_id}/download-url`
Get a pre-signed download URL (for S3/R2) or direct URL.

---

## Admin

### `POST /admin/crawl`
Trigger a crawl (enqueues Celery task).

**Body**
```json
{ "company": "bayer", "force": false }
```
Omit `company` to crawl all 20 companies.

### `POST /admin/extract`
Trigger AI extraction.

**Body**
```json
{ "document_id": "uuid" }
```
Omit `document_id` to queue all pending documents.

### `GET /admin/quality`
Run quality check and return report.

**Response**
```json
{
  "products_without_documents": 12,
  "products_without_ingredients": 45,
  "failed_extractions": 3,
  "duplicate_documents": 0,
  "generated_at": "2026-06-28T02:00:00Z"
}
```

---

## WeedChat Query Examples

These structured queries power the WeedChat integration:

| User query | API call |
|---|---|
| "herbicides for Palmer amaranth in cotton" | `GET /products/weed/palmer+amaranth` + filter by crop=cotton |
| "Group 15 herbicides in rice" | `GET /products/hrac/K3` + filter by crop=rice |
| "products containing glufosinate" | `GET /products/ingredient/glufosinate` |
| "Bayer herbicide list" | `GET /products/company/bayer` |
| "compare Liberty Ultra vs Enlist One" | Two `GET /products/{id}` calls |
| "rotational restrictions for mesotrione" | `GET /products/ingredient/mesotrione` then check restrictions |

---

## Error responses

```json
{ "detail": "Product not found" }    // 404
{ "detail": "Internal server error" } // 500
```

Validation errors (422) include a `detail` array from FastAPI/Pydantic.
