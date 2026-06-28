"""Pydantic v2 response schemas for the HPID REST API."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class CompanyOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    company_id:   uuid.UUID
    company_name: str
    short_name:   Optional[str] = None
    website:      Optional[str] = None
    country:      str


class ActiveIngredientOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    ingredient_id:   uuid.UUID
    ingredient_name: str
    cas_number:      Optional[str]  = None
    hrac_group:      Optional[str]  = None
    wssa_group:      Optional[int]  = None
    mode_of_action:  Optional[str]  = None


class HerbicideActiveIngredientOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    ingredient_id: uuid.UUID
    ingredient_name: str = ""
    concentration: Optional[Decimal] = None
    units: str = "%"
    hrac_group: Optional[str] = None
    wssa_group: Optional[int] = None


class CropOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    crop_id:         uuid.UUID
    crop_name:       str
    scientific_name: Optional[str] = None


class WeedOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    weed_id:         uuid.UUID
    common_name:     str
    scientific_name: Optional[str] = None
    accepted_name:   Optional[str] = None


class UseRateOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    rate_id:            uuid.UUID
    minimum_rate:       Optional[Decimal] = None
    maximum_rate:       Optional[Decimal] = None
    units:              str = "fl oz/acre"
    application_timing: Optional[str] = None
    adjuvant_notes:     Optional[str] = None
    notes:              Optional[str] = None


class RestrictionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    restriction_id:   uuid.UUID
    restriction_type: str
    restriction_text: str
    value_numeric:    Optional[Decimal] = None
    value_units:      Optional[str] = None


class DocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    document_id:       uuid.UUID
    document_type:     str
    document_title:    Optional[str] = None
    state_code:        Optional[str] = None
    publication_date:  Optional[date] = None
    revision_date:     Optional[date] = None
    pdf_url:           Optional[str] = None
    s3_key:            Optional[str] = None
    extraction_status: str = "pending"
    is_superseded:     bool = False


class HerbicideSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    product_id:              uuid.UUID
    product_name:            str
    epa_registration_number: Optional[str] = None
    formulation_type:        Optional[str] = None
    signal_word:             Optional[str] = None
    use_classification:      Optional[str] = None
    company:                 Optional[CompanyOut] = None


class HerbicideDetail(HerbicideSummary):
    model_config = ConfigDict(from_attributes=True)

    brand_name:    Optional[str] = None
    product_url:   Optional[str] = None
    is_active:     bool = True
    documents:     list[DocumentOut] = Field(default_factory=list)
    use_rates:     list[UseRateOut] = Field(default_factory=list)
    restrictions:  list[RestrictionOut] = Field(default_factory=list)


class PaginatedResponse(BaseModel):
    total:  int
    offset: int
    limit:  int
    items:  list


class SearchRequest(BaseModel):
    query:      str = Field(..., min_length=2, max_length=200)
    company_id: Optional[uuid.UUID] = None
    hrac_group: Optional[str] = None
    crop:       Optional[str] = None
    weed:       Optional[str] = None
    ingredient: Optional[str] = None
    offset:     int = Field(default=0, ge=0)
    limit:      int = Field(default=50, ge=1, le=200)


class CrawlTriggerRequest(BaseModel):
    company: Optional[str] = None  # None = all companies
    force:   bool = False


class QualityReportOut(BaseModel):
    products_without_documents:    int = 0
    products_without_ingredients:  int = 0
    failed_extractions:            int = 0
    duplicate_documents:           int = 0
    generated_at:                  datetime
