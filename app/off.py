"""Open Food Facts: open database met barcodes, reserve als AH niets vindt."""
import logging

import httpx

log = logging.getLogger("off")

URL = "https://world.openfoodfacts.org/api/v2/product/{gtin}.json"
FIELDS = "product_name_nl,product_name,generic_name_nl,brands,quantity,image_front_small_url,categories_tags"


async def by_barcode(gtin: str) -> dict | None:
    try:
        async with httpx.AsyncClient(timeout=8.0, headers={"User-Agent": "Costalot/1.0 (self-hosted)"}) as c:
            r = await c.get(URL.format(gtin=gtin), params={"fields": FIELDS})
        if r.status_code == 404:
            return None
        r.raise_for_status()
        data = r.json()
    except Exception as e:
        log.warning("Open Food Facts mislukt: %s", e)
        return None
    if data.get("status") != 1:
        return None
    p = data.get("product") or {}
    name = (p.get("product_name_nl") or p.get("product_name") or p.get("generic_name_nl") or "").strip()
    if not name:
        return None
    brand = (p.get("brands") or "").split(",")[0].strip()
    if brand and brand.lower() not in name.lower():
        name = f"{brand} {name}"
    return {
        "ah_id": None,
        "name": name,
        "brand": brand or None,
        "price": None,
        "unit": p.get("quantity"),
        "category": None,
        "image": p.get("image_front_small_url"),
        "source": "openfoodfacts",
    }
