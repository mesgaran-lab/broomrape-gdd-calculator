"""
Taxonomy normalisation using:
  - GBIF Species API
  - USDA PLANTS API
  - World Flora Online

Resolves common names → accepted scientific names,
stores synonyms, and populates gbif_taxon_key / usda_symbol.
"""

from __future__ import annotations

import asyncio
import logging
from typing import Optional

import httpx

logger = logging.getLogger(__name__)

_GBIF_BASE = "https://api.gbif.org/v1"
_USDA_BASE = "https://plants.usda.gov/api"


class TaxonomyNormalizer:
    def __init__(self) -> None:
        self._http = httpx.AsyncClient(timeout=15, follow_redirects=True)

    async def sync_all(self) -> dict:
        """Sync all weeds and crops that lack authoritative names."""
        from hpid.database.connection import get_async_session
        from hpid.database.models import Weed, Crop
        from sqlalchemy import select

        synced_weeds = 0
        synced_crops = 0

        async with get_async_session() as session:
            # Weeds lacking accepted_name
            weed_result = await session.execute(
                select(Weed).where(Weed.accepted_name.is_(None))
            )
            weeds = weed_result.scalars().all()
            for weed in weeds:
                info = await self.lookup_weed(weed.common_name, weed.scientific_name)
                if info:
                    weed.accepted_name = info.get("accepted_name")
                    weed.gbif_taxon_key = info.get("gbif_taxon_key")
                    weed.usda_symbol = info.get("usda_symbol")
                    synced_weeds += 1

            # Crops lacking scientific_name
            crop_result = await session.execute(
                select(Crop).where(Crop.scientific_name.is_(None))
            )
            crops = crop_result.scalars().all()
            for crop in crops:
                info = await self.lookup_crop(crop.crop_name)
                if info:
                    crop.scientific_name = info.get("scientific_name")
                    crop.usda_symbol = info.get("usda_symbol")
                    synced_crops += 1

        return {"weeds_synced": synced_weeds, "crops_synced": synced_crops}

    async def lookup_weed(
        self, common_name: str, scientific_name: Optional[str] = None
    ) -> Optional[dict]:
        """Look up weed in GBIF and USDA PLANTS, return normalised data."""
        query = scientific_name or common_name
        try:
            # Try GBIF first
            gbif_data = await self._gbif_species_search(query)
            if gbif_data:
                return {
                    "accepted_name": gbif_data.get("accepted"),
                    "gbif_taxon_key": gbif_data.get("key"),
                    "usda_symbol": None,
                }

            # Fallback to USDA PLANTS
            usda_data = await self._usda_search(common_name)
            if usda_data:
                return {
                    "accepted_name": usda_data.get("scientific_name"),
                    "gbif_taxon_key": None,
                    "usda_symbol": usda_data.get("symbol"),
                }
        except Exception as exc:
            logger.debug("Taxonomy lookup failed for '%s': %s", common_name, exc)
        return None

    async def lookup_crop(self, common_name: str) -> Optional[dict]:
        """Look up crop in USDA PLANTS."""
        try:
            usda_data = await self._usda_search(common_name)
            if usda_data:
                return {
                    "scientific_name": usda_data.get("scientific_name"),
                    "usda_symbol": usda_data.get("symbol"),
                }
        except Exception as exc:
            logger.debug("Crop lookup failed for '%s': %s", common_name, exc)
        return None

    async def _gbif_species_search(self, name: str) -> Optional[dict]:
        resp = await self._http.get(
            f"{_GBIF_BASE}/species/match",
            params={"name": name, "kingdom": "Plantae", "verbose": "false"},
        )
        if resp.status_code != 200:
            return None
        data = resp.json()
        if data.get("matchType") in ("EXACT", "FUZZY") and data.get("status") == "ACCEPTED":
            return {
                "key": data.get("usageKey"),
                "accepted": data.get("scientificName"),
                "rank": data.get("rank"),
            }
        return None

    async def _usda_search(self, name: str) -> Optional[dict]:
        """Query USDA PLANTS API (returns first match)."""
        try:
            resp = await self._http.get(
                f"{_USDA_BASE}/plants",
                params={"q": name, "format": "json", "limit": 1},
            )
            if resp.status_code != 200:
                return None
            data = resp.json()
            items = data.get("data") or []
            if items:
                item = items[0]
                return {
                    "symbol": item.get("Symbol"),
                    "scientific_name": item.get("Scientific_Name_x"),
                }
        except Exception:
            pass
        return None

    async def close(self) -> None:
        await self._http.aclose()


# ---------------------------------------------------------------------------
# Well-known weed seed data for offline bootstrapping
# ---------------------------------------------------------------------------

KNOWN_WEEDS: list[dict] = [
    {"common_name": "palmer amaranth",       "scientific_name": "Amaranthus palmeri"},
    {"common_name": "waterhemp",             "scientific_name": "Amaranthus tuberculatus"},
    {"common_name": "common ragweed",        "scientific_name": "Ambrosia artemisiifolia"},
    {"common_name": "giant ragweed",         "scientific_name": "Ambrosia trifida"},
    {"common_name": "barnyardgrass",         "scientific_name": "Echinochloa crus-galli"},
    {"common_name": "large crabgrass",       "scientific_name": "Digitaria sanguinalis"},
    {"common_name": "smooth crabgrass",      "scientific_name": "Digitaria ischaemum"},
    {"common_name": "yellow foxtail",        "scientific_name": "Setaria pumila"},
    {"common_name": "green foxtail",         "scientific_name": "Setaria viridis"},
    {"common_name": "giant foxtail",         "scientific_name": "Setaria faberi"},
    {"common_name": "common lambsquarters",  "scientific_name": "Chenopodium album"},
    {"common_name": "velvetleaf",            "scientific_name": "Abutilon theophrasti"},
    {"common_name": "common cocklebur",      "scientific_name": "Xanthium strumarium"},
    {"common_name": "morningglory",          "scientific_name": "Ipomoea spp."},
    {"common_name": "tall morningglory",     "scientific_name": "Ipomoea purpurea"},
    {"common_name": "ivyleaf morningglory",  "scientific_name": "Ipomoea hederacea"},
    {"common_name": "common sunflower",      "scientific_name": "Helianthus annuus"},
    {"common_name": "redroot pigweed",       "scientific_name": "Amaranthus retroflexus"},
    {"common_name": "common chickweed",      "scientific_name": "Stellaria media"},
    {"common_name": "field bindweed",        "scientific_name": "Convolvulus arvensis"},
    {"common_name": "wild oat",              "scientific_name": "Avena fatua"},
    {"common_name": "jointed goatgrass",     "scientific_name": "Aegilops cylindrica"},
    {"common_name": "downy brome",           "scientific_name": "Bromus tectorum"},
    {"common_name": "johnsongrass",          "scientific_name": "Sorghum halepense"},
    {"common_name": "yellow nutsedge",       "scientific_name": "Cyperus esculentus"},
    {"common_name": "purple nutsedge",       "scientific_name": "Cyperus rotundus"},
    {"common_name": "horseweed",             "scientific_name": "Conyza canadensis"},
    {"common_name": "marestail",             "scientific_name": "Conyza canadensis"},
    {"common_name": "volunteer corn",        "scientific_name": "Zea mays"},
    {"common_name": "blackgrass",            "scientific_name": "Alopecurus myosuroides"},
    {"common_name": "annual ryegrass",       "scientific_name": "Lolium rigidum"},
    {"common_name": "Italian ryegrass",      "scientific_name": "Lolium multiflorum"},
    {"common_name": "common purslane",       "scientific_name": "Portulaca oleracea"},
    {"common_name": "spotted spurge",        "scientific_name": "Euphorbia maculata"},
    {"common_name": "kochia",                "scientific_name": "Bassia scoparia"},
    {"common_name": "russian thistle",       "scientific_name": "Salsola tragus"},
    {"common_name": "wild mustard",          "scientific_name": "Sinapis arvensis"},
    {"common_name": "shepherd's purse",      "scientific_name": "Capsella bursa-pastoris"},
    {"common_name": "yellow starthistle",    "scientific_name": "Centaurea solstitialis"},
    {"common_name": "field pennycress",      "scientific_name": "Thlaspi arvense"},
]

KNOWN_CROPS: list[dict] = [
    {"crop_name": "corn",              "scientific_name": "Zea mays"},
    {"crop_name": "soybean",           "scientific_name": "Glycine max"},
    {"crop_name": "cotton",            "scientific_name": "Gossypium hirsutum"},
    {"crop_name": "wheat",             "scientific_name": "Triticum aestivum"},
    {"crop_name": "rice",              "scientific_name": "Oryza sativa"},
    {"crop_name": "grain sorghum",     "scientific_name": "Sorghum bicolor"},
    {"crop_name": "alfalfa",           "scientific_name": "Medicago sativa"},
    {"crop_name": "sugarcane",         "scientific_name": "Saccharum officinarum"},
    {"crop_name": "sugar beet",        "scientific_name": "Beta vulgaris"},
    {"crop_name": "sunflower",         "scientific_name": "Helianthus annuus"},
    {"crop_name": "canola",            "scientific_name": "Brassica napus"},
    {"crop_name": "barley",            "scientific_name": "Hordeum vulgare"},
    {"crop_name": "oat",               "scientific_name": "Avena sativa"},
    {"crop_name": "peanut",            "scientific_name": "Arachis hypogaea"},
    {"crop_name": "potato",            "scientific_name": "Solanum tuberosum"},
    {"crop_name": "tomato",            "scientific_name": "Solanum lycopersicum"},
    {"crop_name": "onion",             "scientific_name": "Allium cepa"},
    {"crop_name": "carrot",            "scientific_name": "Daucus carota"},
    {"crop_name": "lettuce",           "scientific_name": "Lactuca sativa"},
    {"crop_name": "apple",             "scientific_name": "Malus domestica"},
    {"crop_name": "grape",             "scientific_name": "Vitis vinifera"},
    {"crop_name": "citrus",            "scientific_name": "Citrus spp."},
    {"crop_name": "peach",             "scientific_name": "Prunus persica"},
    {"crop_name": "blueberry",         "scientific_name": "Vaccinium spp."},
    {"crop_name": "strawberry",        "scientific_name": "Fragaria ananassa"},
    {"crop_name": "dry bean",          "scientific_name": "Phaseolus vulgaris"},
    {"crop_name": "field pea",         "scientific_name": "Pisum sativum"},
    {"crop_name": "lentil",            "scientific_name": "Lens culinaris"},
    {"crop_name": "tobacco",           "scientific_name": "Nicotiana tabacum"},
    {"crop_name": "flax",              "scientific_name": "Linum usitatissimum"},
    {"crop_name": "mint",              "scientific_name": "Mentha spp."},
    {"crop_name": "turf",              "scientific_name": None},
    {"crop_name": "pasture",           "scientific_name": None},
    {"crop_name": "rangeland",         "scientific_name": None},
    {"crop_name": "non-crop",          "scientific_name": None},
    {"crop_name": "aquatic",           "scientific_name": None},
    {"crop_name": "forestry",          "scientific_name": None},
    {"crop_name": "right-of-way",      "scientific_name": None},
]
