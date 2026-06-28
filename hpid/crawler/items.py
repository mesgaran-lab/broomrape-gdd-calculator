"""Scrapy item definitions."""

from __future__ import annotations

import scrapy


class HerbicideItem(scrapy.Item):
    """Represents a discovered herbicide product page."""
    company_short_name = scrapy.Field()
    product_name       = scrapy.Field()
    product_url        = scrapy.Field()
    epa_reg_number     = scrapy.Field()
    formulation_type   = scrapy.Field()
    raw_html           = scrapy.Field()


class DocumentItem(scrapy.Item):
    """Represents a discovered document (PDF)."""
    company_short_name = scrapy.Field()
    product_name       = scrapy.Field()
    product_url        = scrapy.Field()  # parent page
    document_type      = scrapy.Field()
    document_title     = scrapy.Field()
    pdf_url            = scrapy.Field()
    state_code         = scrapy.Field()
    file_urls          = scrapy.Field()  # for Scrapy FilesPipeline
    files              = scrapy.Field()  # populated by pipeline
