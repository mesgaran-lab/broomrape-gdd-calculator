"""
Spider definitions for all 20 crop protection companies.

Each company gets a lightweight subclass of BaseHerbicideSpider
that configures start_urls, allowed_domains, and any site-specific
parsing logic.  JS-heavy sites set use_playwright = True.
"""

from __future__ import annotations

import re
from typing import Generator
from urllib.parse import urljoin

import scrapy
from scrapy.http import Response

from hpid.crawler.items import DocumentItem, HerbicideItem
from hpid.crawler.spiders.base_spider import BaseHerbicideSpider


# =============================================================================
# 1. Bayer Crop Science
# =============================================================================

class BayerSpider(BaseHerbicideSpider):
    name                = "bayer"
    company_short_name  = "bayer"
    allowed_domains     = ["cropscience.bayer.us"]
    start_urls          = [
        "https://www.cropscience.bayer.us/products/herbicides",
    ]
    herbicide_path_re   = re.compile(r"/products/herbicides/", re.I)
    use_playwright      = True

    def parse_product_page(self, response: Response) -> Generator:
        name = response.css("h1.product-name::text, h1::text").get("").strip()
        epa = (response.css("p:contains('EPA Reg')::text").re_first(r"[\d\-]+") or "")
        yield HerbicideItem(
            company_short_name=self.company_short_name,
            product_name=name,
            product_url=response.url,
            epa_reg_number=epa,
        )
        yield from self._extract_documents(response, product_name=name)


# =============================================================================
# 2. Syngenta Crop Protection
# =============================================================================

class SyngentaSpider(BaseHerbicideSpider):
    name                = "syngenta"
    company_short_name  = "syngenta"
    allowed_domains     = ["www.syngenta-us.com"]
    start_urls          = [
        "https://www.syngenta-us.com/herbicides",
        "https://www.syngenta-us.com/labels-and-sds",
    ]
    herbicide_path_re   = re.compile(r"/herbicides/[^/]+$", re.I)
    use_playwright      = True

    def parse_product_page(self, response: Response) -> Generator:
        name = response.css("h1::text").get("").strip()
        yield HerbicideItem(
            company_short_name=self.company_short_name,
            product_name=name,
            product_url=response.url,
        )
        yield from self._extract_documents(response, product_name=name)

        # Syngenta renders document tabs dynamically; follow label/SDS links
        for link in response.css("a[href*='label'], a[href*='sds']"):
            href = link.attrib["href"]
            url = urljoin(response.url, href)
            if url.lower().endswith(".pdf"):
                yield from self._extract_documents(response, product_name=name)


# =============================================================================
# 3. Corteva Agriscience
# =============================================================================

class CortevaSpider(BaseHerbicideSpider):
    name                = "corteva"
    company_short_name  = "corteva"
    allowed_domains     = ["www.corteva.us"]
    start_urls          = [
        "https://www.corteva.us/products-and-solutions/herbicides.html",
    ]
    herbicide_path_re   = re.compile(r"/products-and-solutions/[^/]+-herbicide", re.I)
    use_playwright      = True


# =============================================================================
# 4. BASF Agricultural Solutions
# =============================================================================

class BASFSpider(BaseHerbicideSpider):
    name                = "basf"
    company_short_name  = "basf"
    allowed_domains     = ["agriculture.basf.us"]
    start_urls          = [
        "https://agriculture.basf.us/crop-protection/herbicides.html",
    ]
    herbicide_path_re   = re.compile(r"/crop-protection/herbicides/", re.I)
    use_playwright      = True


# =============================================================================
# 5. FMC Agricultural Solutions
# =============================================================================

class FMCSpider(BaseHerbicideSpider):
    name                = "fmc"
    company_short_name  = "fmc"
    allowed_domains     = ["www.fmc.com"]
    start_urls          = [
        "https://www.fmc.com/en/agriculture-solutions/products/herbicides",
    ]
    herbicide_path_re   = re.compile(r"/agriculture-solutions/products/herbicide", re.I)
    use_playwright      = True


# =============================================================================
# 6. Valent USA
# =============================================================================

class ValentSpider(BaseHerbicideSpider):
    name                = "valent"
    company_short_name  = "valent"
    allowed_domains     = ["www.valent.com"]
    start_urls          = [
        "https://www.valent.com/products/herbicides/",
    ]
    herbicide_path_re   = re.compile(r"/products/[^/]+-herbicide|/herbicides/[^/]+/", re.I)


# =============================================================================
# 7. UPL North America
# =============================================================================

class UPLSpider(BaseHerbicideSpider):
    name                = "upl"
    company_short_name  = "upl"
    allowed_domains     = ["www.upl-ltd.com"]
    start_urls          = [
        "https://www.upl-ltd.com/us/products?category=herbicide",
    ]
    herbicide_path_re   = re.compile(r"/us/products/herbicide|/us/products/[^/]+/herbicide", re.I)
    use_playwright      = True


# =============================================================================
# 8. Nufarm Americas
# =============================================================================

class NufarmSpider(BaseHerbicideSpider):
    name                = "nufarm"
    company_short_name  = "nufarm"
    allowed_domains     = ["www.nufarm.com"]
    start_urls          = [
        "https://www.nufarm.com/us/products/herbicides/",
    ]
    herbicide_path_re   = re.compile(r"/us/products/herbicides/[^/]+", re.I)


# =============================================================================
# 9. Albaugh
# =============================================================================

class AlbaughSpider(BaseHerbicideSpider):
    name                = "albaugh"
    company_short_name  = "albaugh"
    allowed_domains     = ["www.albaugh.com"]
    start_urls          = [
        "https://www.albaugh.com/products/?pest=herbicide",
    ]
    herbicide_path_re   = re.compile(r"/products/[^/]+/?$", re.I)


# =============================================================================
# 10. ADAMA
# =============================================================================

class ADAMASpider(BaseHerbicideSpider):
    name                = "adama"
    company_short_name  = "adama"
    allowed_domains     = ["www.adama.com"]
    start_urls          = [
        "https://www.adama.com/en-us/products/herbicides",
    ]
    herbicide_path_re   = re.compile(r"/en-us/products/herbicides/[^/]+", re.I)
    use_playwright      = True


# =============================================================================
# 11. Summit Agro
# =============================================================================

class SummitAgroSpider(BaseHerbicideSpider):
    name                = "summitagro"
    company_short_name  = "summitagro"
    allowed_domains     = ["www.summitagro-usa.com"]
    start_urls          = [
        "https://www.summitagro-usa.com/products/herbicides/",
    ]
    herbicide_path_re   = re.compile(r"/products/herbicides/[^/]+", re.I)


# =============================================================================
# 12. Atticus LLC
# =============================================================================

class AtticusSpider(BaseHerbicideSpider):
    name                = "atticus"
    company_short_name  = "atticus"
    allowed_domains     = ["atticusllc.com"]
    start_urls          = [
        "https://atticusllc.com/products/",
    ]
    herbicide_path_re   = re.compile(r"/products/[^/]+/?$", re.I)


# =============================================================================
# 13. Gowan
# =============================================================================

class GowanSpider(BaseHerbicideSpider):
    name                = "gowan"
    company_short_name  = "gowan"
    allowed_domains     = ["www.gowanco.com"]
    start_urls          = [
        "https://www.gowanco.com/products/herbicides",
    ]
    herbicide_path_re   = re.compile(r"/products/herbicides/[^/]+", re.I)


# =============================================================================
# 14. Helena Agri-Enterprises
# =============================================================================

class HelenaSpider(BaseHerbicideSpider):
    name                = "helena"
    company_short_name  = "helena"
    allowed_domains     = ["www.helenaagri.com"]
    start_urls          = [
        "https://www.helenaagri.com/products/herbicides/",
    ]
    herbicide_path_re   = re.compile(r"/products/herbicides/[^/]+", re.I)
    use_playwright      = True


# =============================================================================
# 15. Drexel Chemical
# =============================================================================

class DrexelSpider(BaseHerbicideSpider):
    name                = "drexel"
    company_short_name  = "drexel"
    allowed_domains     = ["www.drexchem.com"]
    start_urls          = [
        "https://www.drexchem.com/products/?type=herbicide",
    ]
    herbicide_path_re   = re.compile(r"/products/[^/]+/?$", re.I)


# =============================================================================
# 16. WinField United
# =============================================================================

class WinfieldSpider(BaseHerbicideSpider):
    name                = "winfield"
    company_short_name  = "winfield"
    allowed_domains     = ["www.winfieldunited.com"]
    start_urls          = [
        "https://www.winfieldunited.com/products/herbicides",
    ]
    herbicide_path_re   = re.compile(r"/products/herbicides/[^/]+", re.I)
    use_playwright      = True


# =============================================================================
# 17. Tenkoz
# =============================================================================

class TenkozSpider(BaseHerbicideSpider):
    name                = "tenkoz"
    company_short_name  = "tenkoz"
    allowed_domains     = ["www.tenkoz.com"]
    start_urls          = [
        "https://www.tenkoz.com/products/herbicides/",
    ]
    herbicide_path_re   = re.compile(r"/products/[^/]+/?$", re.I)


# =============================================================================
# 18. Sipcam Agro USA
# =============================================================================

class SipcamSpider(BaseHerbicideSpider):
    name                = "sipcam"
    company_short_name  = "sipcam"
    allowed_domains     = ["www.sipcamagrousa.com"]
    start_urls          = [
        "https://www.sipcamagrousa.com/products/herbicides/",
    ]
    herbicide_path_re   = re.compile(r"/products/herbicides/[^/]+", re.I)


# =============================================================================
# 19. AMVAC Chemical Corporation
# =============================================================================

class AMVACSpider(BaseHerbicideSpider):
    name                = "amvac"
    company_short_name  = "amvac"
    allowed_domains     = ["www.amvac.com"]
    start_urls          = [
        "https://www.amvac.com/products/herbicides/",
    ]
    herbicide_path_re   = re.compile(r"/products/herbicides/[^/]+", re.I)

    def parse_product_page(self, response: Response) -> Generator:
        name = response.css("h1::text, .product-title::text").get("").strip()
        epa = response.css("p:contains('EPA Reg')::text").re_first(r"[\d\-]+") or ""
        yield HerbicideItem(
            company_short_name=self.company_short_name,
            product_name=name,
            product_url=response.url,
            epa_reg_number=epa,
        )
        yield from self._extract_documents(response, product_name=name)


# =============================================================================
# 20. Loveland Products
# =============================================================================

class LovelandSpider(BaseHerbicideSpider):
    name                = "loveland"
    company_short_name  = "loveland"
    allowed_domains     = ["www.lovelandproducts.com"]
    start_urls          = [
        "https://www.lovelandproducts.com/products/herbicides/",
    ]
    herbicide_path_re   = re.compile(r"/products/herbicides/[^/]+", re.I)
    use_playwright      = True
