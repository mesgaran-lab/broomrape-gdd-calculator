"""SQLAlchemy 2.0 ORM models – mirrors sql/schema.sql."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import List, Optional

from sqlalchemy import (
    BigInteger,
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy import JSON
from sqlalchemy.dialects.postgresql import JSONB as _PG_JSONB, UUID

# Use JSONB on PostgreSQL, fall back to generic JSON elsewhere (e.g. SQLite in tests)
JSONB = _PG_JSONB().with_variant(JSON(), "sqlite")
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


# ---------------------------------------------------------------------------
# Companies
# ---------------------------------------------------------------------------

class Company(Base):
    __tablename__ = "companies"

    company_id:   Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    company_name: Mapped[str]       = mapped_column(Text, nullable=False)
    short_name:   Mapped[Optional[str]] = mapped_column(String(64))
    website:      Mapped[Optional[str]] = mapped_column(Text)
    country:      Mapped[str]       = mapped_column(String(8), nullable=False, default="US")
    is_active:    Mapped[bool]      = mapped_column(Boolean, nullable=False, default=True)
    created_at:   Mapped[datetime]  = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at:   Mapped[datetime]  = mapped_column(DateTime(timezone=True), server_default=func.now())

    herbicides: Mapped[List["Herbicide"]] = relationship(back_populates="company")


# ---------------------------------------------------------------------------
# Active Ingredients
# ---------------------------------------------------------------------------

class ActiveIngredient(Base):
    __tablename__ = "active_ingredients"

    ingredient_id:   Mapped[uuid.UUID]      = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    ingredient_name: Mapped[str]            = mapped_column(Text, nullable=False)
    cas_number:      Mapped[Optional[str]]  = mapped_column(String(64))
    iupac_name:      Mapped[Optional[str]]  = mapped_column(Text)
    hrac_group:      Mapped[Optional[str]]  = mapped_column(String(8))
    wssa_group:      Mapped[Optional[int]]  = mapped_column(Integer)
    mode_of_action:  Mapped[Optional[str]]  = mapped_column(Text)
    created_at:      Mapped[datetime]       = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at:      Mapped[datetime]       = mapped_column(DateTime(timezone=True), server_default=func.now())


# ---------------------------------------------------------------------------
# Crops
# ---------------------------------------------------------------------------

class Crop(Base):
    __tablename__ = "crops"

    crop_id:         Mapped[uuid.UUID]      = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    crop_name:       Mapped[str]            = mapped_column(Text, nullable=False)
    scientific_name: Mapped[Optional[str]]  = mapped_column(Text)
    usda_symbol:     Mapped[Optional[str]]  = mapped_column(String(32))
    created_at:      Mapped[datetime]       = mapped_column(DateTime(timezone=True), server_default=func.now())


# ---------------------------------------------------------------------------
# Weeds
# ---------------------------------------------------------------------------

class Weed(Base):
    __tablename__ = "weeds"

    weed_id:         Mapped[uuid.UUID]      = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    common_name:     Mapped[str]            = mapped_column(Text, nullable=False)
    scientific_name: Mapped[Optional[str]]  = mapped_column(Text)
    accepted_name:   Mapped[Optional[str]]  = mapped_column(Text)
    gbif_taxon_key:  Mapped[Optional[int]]  = mapped_column(BigInteger)
    usda_symbol:     Mapped[Optional[str]]  = mapped_column(String(32))
    created_at:      Mapped[datetime]       = mapped_column(DateTime(timezone=True), server_default=func.now())

    synonyms: Mapped[List["WeedSynonym"]] = relationship(back_populates="weed")


class WeedSynonym(Base):
    __tablename__ = "weed_synonyms"

    synonym_id:   Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    weed_id:      Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("weeds.weed_id", ondelete="CASCADE"))
    synonym_text: Mapped[str]       = mapped_column(Text, nullable=False)
    synonym_type: Mapped[str]       = mapped_column(String(32), nullable=False, default="common")
    created_at:   Mapped[datetime]  = mapped_column(DateTime(timezone=True), server_default=func.now())

    weed: Mapped["Weed"] = relationship(back_populates="synonyms")


# ---------------------------------------------------------------------------
# Herbicide Products
# ---------------------------------------------------------------------------

class Herbicide(Base):
    __tablename__ = "herbicides"

    product_id:              Mapped[uuid.UUID]      = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    company_id:              Mapped[uuid.UUID]       = mapped_column(UUID(as_uuid=True), ForeignKey("companies.company_id"))
    product_name:            Mapped[str]            = mapped_column(Text, nullable=False)
    brand_name:              Mapped[Optional[str]]  = mapped_column(Text)
    epa_registration_number: Mapped[Optional[str]]  = mapped_column(String(64))
    formulation_name:        Mapped[Optional[str]]  = mapped_column(Text)
    formulation_type:        Mapped[Optional[str]]  = mapped_column(String(16))
    signal_word:             Mapped[Optional[str]]  = mapped_column(String(16))
    use_classification:      Mapped[Optional[str]]  = mapped_column(String(32))
    product_url:             Mapped[Optional[str]]  = mapped_column(Text)
    is_active:               Mapped[bool]           = mapped_column(Boolean, nullable=False, default=True)
    first_seen_at:           Mapped[datetime]       = mapped_column(DateTime(timezone=True), server_default=func.now())
    last_confirmed_at:       Mapped[datetime]       = mapped_column(DateTime(timezone=True), server_default=func.now())
    created_at:              Mapped[datetime]       = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at:              Mapped[datetime]       = mapped_column(DateTime(timezone=True), server_default=func.now())

    company:     Mapped["Company"]              = relationship(back_populates="herbicides")
    documents:   Mapped[List["Document"]]       = relationship(back_populates="product")
    use_rates:   Mapped[List["UseRate"]]        = relationship(back_populates="product")
    restrictions: Mapped[List["Restriction"]]   = relationship(back_populates="product")


# ---------------------------------------------------------------------------
# Herbicide ↔ Active Ingredients
# ---------------------------------------------------------------------------

class HerbicideActiveIngredient(Base):
    __tablename__ = "herbicide_active_ingredients"

    product_id:    Mapped[uuid.UUID]          = mapped_column(UUID(as_uuid=True), ForeignKey("herbicides.product_id", ondelete="CASCADE"), primary_key=True)
    ingredient_id: Mapped[uuid.UUID]          = mapped_column(UUID(as_uuid=True), ForeignKey("active_ingredients.ingredient_id"), primary_key=True)
    concentration: Mapped[Optional[Decimal]]  = mapped_column(Numeric(10, 4))
    units:         Mapped[str]                = mapped_column(String(16), nullable=False, default="%")


# ---------------------------------------------------------------------------
# Herbicide Modes of Action
# ---------------------------------------------------------------------------

class HerbicideModeOfAction(Base):
    __tablename__ = "herbicide_modes_of_action"

    product_id:     Mapped[uuid.UUID]      = mapped_column(UUID(as_uuid=True), ForeignKey("herbicides.product_id", ondelete="CASCADE"), primary_key=True)
    hrac_group:     Mapped[str]            = mapped_column(String(8), primary_key=True)
    wssa_group:     Mapped[Optional[int]]  = mapped_column(Integer)
    mode_of_action: Mapped[Optional[str]]  = mapped_column(Text)


# ---------------------------------------------------------------------------
# Herbicide ↔ Crops
# ---------------------------------------------------------------------------

class HerbicideCrop(Base):
    __tablename__ = "herbicide_crops"

    product_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("herbicides.product_id", ondelete="CASCADE"), primary_key=True)
    crop_id:    Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("crops.crop_id"), primary_key=True)


# ---------------------------------------------------------------------------
# Herbicide ↔ Weeds
# ---------------------------------------------------------------------------

class HerbicideWeed(Base):
    __tablename__ = "herbicide_weeds"

    product_id:   Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("herbicides.product_id", ondelete="CASCADE"), primary_key=True)
    weed_id:      Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("weeds.weed_id"), primary_key=True)
    control_type: Mapped[str]       = mapped_column(String(32), nullable=False, default="control")


# ---------------------------------------------------------------------------
# Use Rates
# ---------------------------------------------------------------------------

class UseRate(Base):
    __tablename__ = "use_rates"

    rate_id:             Mapped[uuid.UUID]          = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    product_id:          Mapped[uuid.UUID]          = mapped_column(UUID(as_uuid=True), ForeignKey("herbicides.product_id", ondelete="CASCADE"))
    crop_id:             Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("crops.crop_id"))
    weed_id:             Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("weeds.weed_id"))
    minimum_rate:        Mapped[Optional[Decimal]]  = mapped_column(Numeric(10, 4))
    maximum_rate:        Mapped[Optional[Decimal]]  = mapped_column(Numeric(10, 4))
    units:               Mapped[str]                = mapped_column(String(32), nullable=False, default="fl oz/acre")
    application_timing:  Mapped[Optional[str]]      = mapped_column(String(64))
    carrier_volume_min:  Mapped[Optional[Decimal]]  = mapped_column(Numeric(8, 2))
    carrier_volume_max:  Mapped[Optional[Decimal]]  = mapped_column(Numeric(8, 2))
    carrier_units:       Mapped[Optional[str]]      = mapped_column(String(16), default="GPA")
    adjuvant_notes:      Mapped[Optional[str]]      = mapped_column(Text)
    notes:               Mapped[Optional[str]]      = mapped_column(Text)

    product: Mapped["Herbicide"] = relationship(back_populates="use_rates")


# ---------------------------------------------------------------------------
# Restrictions
# ---------------------------------------------------------------------------

class Restriction(Base):
    __tablename__ = "restrictions"

    restriction_id:   Mapped[uuid.UUID]          = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    product_id:       Mapped[uuid.UUID]          = mapped_column(UUID(as_uuid=True), ForeignKey("herbicides.product_id", ondelete="CASCADE"))
    restriction_type: Mapped[str]                = mapped_column(String(64), nullable=False)
    crop_id:          Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("crops.crop_id"))
    restriction_text: Mapped[str]                = mapped_column(Text, nullable=False)
    value_numeric:    Mapped[Optional[Decimal]]  = mapped_column(Numeric(10, 2))
    value_units:      Mapped[Optional[str]]      = mapped_column(String(32))

    product: Mapped["Herbicide"] = relationship(back_populates="restrictions")


# ---------------------------------------------------------------------------
# Documents
# ---------------------------------------------------------------------------

class Document(Base):
    __tablename__ = "documents"

    document_id:        Mapped[uuid.UUID]          = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    product_id:         Mapped[uuid.UUID]          = mapped_column(UUID(as_uuid=True), ForeignKey("herbicides.product_id", ondelete="CASCADE"))
    document_type:      Mapped[str]                = mapped_column(String(64), nullable=False)
    document_title:     Mapped[Optional[str]]      = mapped_column(Text)
    state_code:         Mapped[Optional[str]]      = mapped_column(String(4))
    publication_date:   Mapped[Optional[date]]     = mapped_column(Date)
    revision_date:      Mapped[Optional[date]]     = mapped_column(Date)
    pdf_url:            Mapped[Optional[str]]      = mapped_column(Text)
    local_storage_path: Mapped[Optional[str]]      = mapped_column(Text)
    s3_key:             Mapped[Optional[str]]      = mapped_column(Text)
    checksum_sha256:    Mapped[Optional[str]]      = mapped_column(String(64))
    checksum_xxhash:    Mapped[Optional[str]]      = mapped_column(String(32))
    file_size_bytes:    Mapped[Optional[int]]      = mapped_column(BigInteger)
    is_superseded:      Mapped[bool]               = mapped_column(Boolean, nullable=False, default=False)
    superseded_by:      Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("documents.document_id"))
    extracted_at:       Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    extraction_status:  Mapped[str]                = mapped_column(String(16), nullable=False, default="pending")
    extraction_error:   Mapped[Optional[str]]      = mapped_column(Text)
    created_at:         Mapped[datetime]           = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at:         Mapped[datetime]           = mapped_column(DateTime(timezone=True), server_default=func.now())

    product: Mapped["Herbicide"] = relationship(back_populates="documents")


# ---------------------------------------------------------------------------
# Crawl Runs
# ---------------------------------------------------------------------------

class CrawlRun(Base):
    __tablename__ = "crawl_runs"

    run_id:        Mapped[uuid.UUID]          = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    company_id:    Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("companies.company_id"))
    started_at:    Mapped[datetime]           = mapped_column(DateTime(timezone=True), server_default=func.now())
    finished_at:   Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    status:        Mapped[str]                = mapped_column(String(16), nullable=False, default="running")
    pages_crawled: Mapped[int]                = mapped_column(Integer, nullable=False, default=0)
    pdfs_found:    Mapped[int]                = mapped_column(Integer, nullable=False, default=0)
    pdfs_new:      Mapped[int]                = mapped_column(Integer, nullable=False, default=0)
    pdfs_updated:  Mapped[int]                = mapped_column(Integer, nullable=False, default=0)
    error_message: Mapped[Optional[str]]      = mapped_column(Text)


# ---------------------------------------------------------------------------
# Extraction Jobs
# ---------------------------------------------------------------------------

class ExtractionJob(Base):
    __tablename__ = "extraction_jobs"

    job_id:        Mapped[uuid.UUID]          = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    document_id:   Mapped[uuid.UUID]          = mapped_column(UUID(as_uuid=True), ForeignKey("documents.document_id", ondelete="CASCADE"))
    started_at:    Mapped[datetime]           = mapped_column(DateTime(timezone=True), server_default=func.now())
    finished_at:   Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    status:        Mapped[str]                = mapped_column(String(16), nullable=False, default="pending")
    ai_model:      Mapped[Optional[str]]      = mapped_column(String(64))
    prompt_tokens: Mapped[Optional[int]]      = mapped_column(Integer)
    output_tokens: Mapped[Optional[int]]      = mapped_column(Integer)
    raw_json:      Mapped[Optional[dict]]     = mapped_column(JSONB)
    error_message: Mapped[Optional[str]]      = mapped_column(Text)
