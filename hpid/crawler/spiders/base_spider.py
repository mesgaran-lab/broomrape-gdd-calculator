"""Base spider shared by all company spiders."""

from __future__ import annotations

import re
from typing import Generator, Iterable
from urllib.parse import urljoin, urlparse

import scrapy
from scrapy.http import Response

from hpid.crawler.items import DocumentItem, HerbicideItem


# Document-type classifiers keyed by regex patterns found in URL / link text
_DOC_TYPE_PATTERNS: list[tuple[re.Pattern, str]] = [
    (re.compile(r"state.?label|state[\-_]specific",             re.I), "state_label"),
    (re.compile(r"supplemental.?label",                         re.I), "supplemental_label"),
    (re.compile(r"sln|special.?local.?need",                    re.I), "sln_label"),
    (re.compile(r"\bsds\b|safety.?data.?sheet|msds",            re.I), "sds"),
    (re.compile(r"technical.?bullet|tech.?bull",                re.I), "technical_bulletin"),
    (re.compile(r"product.?guide",                              re.I), "product_guide"),
    (re.compile(r"crop.?guide|use.?guide",                      re.I), "crop_guide"),
    (re.compile(r"tank.?mix",                                   re.I), "tank_mix_guide"),
    (re.compile(r"stewardship",                                 re.I), "stewardship"),
    (re.compile(r"resistance.?manage",                          re.I), "resistance_management"),
    (re.compile(r"\blabel\b",                                   re.I), "federal_label"),
]

_US_STATE_RE = re.compile(
    r"\b(AL|AK|AZ|AR|CA|CO|CT|DE|FL|GA|HI|ID|IL|IN|IA|KS|KY|LA|ME|MD|MA|"
    r"MI|MN|MS|MO|MT|NE|NV|NH|NJ|NM|NY|NC|ND|OH|OK|OR|PA|RI|SC|SD|TN|TX|"
    r"UT|VT|VA|WA|WV|WI|WY)\b"
)


class BaseHerbicideSpider(scrapy.Spider):
    """
    Reusable base for all company spiders.

    Subclasses set:
        company_short_name  – e.g. "bayer"
        start_urls          – seed URLs
        allowed_domains     – domains to follow
        herbicide_path_re   – regex to recognise a product page URL

    Optionally override:
        parse_product_page  – extract product metadata from a product page
    """

    company_short_name: str = "unknown"
    herbicide_path_re: re.Pattern = re.compile(r"herbicide|weed|product", re.I)
    use_playwright: bool = False  # set True for JS-heavy sites

    custom_settings = {
        "LOG_LEVEL": "INFO",
    }

    # ── Entry point ──────────────────────────────────────────────────────────

    def start_requests(self):
        meta = {}
        if self.use_playwright:
            meta["playwright"] = True
            meta["playwright_include_page"] = False
        for url in self.start_urls:
            yield scrapy.Request(url, callback=self.parse, meta=meta)

    # ── Default parse – follow links ──────────────────────────────────────────

    def parse(self, response: Response) -> Generator:
        # Yield any PDFs linked directly from this page
        yield from self._extract_documents(response)

        # Follow internal links
        for href in response.css("a::attr(href)").getall():
            url = urljoin(response.url, href)
            if self._is_internal(url) and self._not_pdf(url):
                yield scrapy.Request(url, callback=self.parse_product_page if self._is_product_page(url) else self.parse)

    def parse_product_page(self, response: Response) -> Generator:
        """Extract product item and all linked documents."""
        name = (
            response.css("h1::text").get()
            or response.css("title::text").get()
            or ""
        ).strip()

        yield HerbicideItem(
            company_short_name=self.company_short_name,
            product_name=name,
            product_url=response.url,
        )

        yield from self._extract_documents(response, product_name=name)

        # Follow any sub-links on the product page
        for href in response.css("a::attr(href)").getall():
            url = urljoin(response.url, href)
            if self._is_internal(url) and self._not_pdf(url):
                yield scrapy.Request(url, callback=self.parse)

    # ── Helpers ──────────────────────────────────────────────────────────────

    def _extract_documents(
        self, response: Response, product_name: str = ""
    ) -> Generator:
        for a in response.css("a[href]"):
            href = a.attrib["href"]
            url = urljoin(response.url, href)
            if not url.lower().endswith(".pdf"):
                continue

            link_text = " ".join(a.css("::text").getall()).strip()
            doc_type = _classify_document(url, link_text)
            state_code = _extract_state(url + " " + link_text)

            yield DocumentItem(
                company_short_name=self.company_short_name,
                product_name=product_name,
                product_url=response.url,
                document_type=doc_type,
                document_title=link_text or None,
                pdf_url=url,
                state_code=state_code,
                file_urls=[url],
            )

    def _is_internal(self, url: str) -> bool:
        parsed = urlparse(url)
        return any(
            parsed.netloc.endswith(d) or parsed.netloc == d
            for d in (self.allowed_domains or [])
        )

    def _not_pdf(self, url: str) -> bool:
        return not url.lower().endswith(".pdf")

    def _is_product_page(self, url: str) -> bool:
        return bool(self.herbicide_path_re.search(url))


# ── Module-level classifiers ─────────────────────────────────────────────────

def _classify_document(url: str, link_text: str) -> str:
    combined = url + " " + link_text
    for pattern, doc_type in _DOC_TYPE_PATTERNS:
        if pattern.search(combined):
            return doc_type
    return "federal_label"


def _extract_state(text: str) -> str | None:
    m = _US_STATE_RE.search(text)
    return m.group(1) if m else None
