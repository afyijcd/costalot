"""Adapter voor de onofficiële Albert Heijn mobiele API.

AH heeft geen publieke API. Dit is dezelfde API die de Appie-app gebruikt.
Hij kan zonder waarschuwing veranderen; daarom zit alles achter deze ene
module. Gaat er iets mis, dan geven de functies None/[] terug en valt de
rest van de app terug op Open Food Facts en de eigen productgeschiedenis.
"""
import logging
import os
import time

import httpx

log = logging.getLogger("ah")

BASE = os.environ.get("AH_BASE_URL", "https://api.ah.nl")
USER_AGENT = os.environ.get("AH_USER_AGENT", "Appie/8.22.3")
ENABLED = os.environ.get("AH_ENABLED", "1") not in ("0", "false", "no")

_token: str | None = None
_token_expires = 0.0
_client: httpx.AsyncClient | None = None


def _http() -> httpx.AsyncClient:
    global _client
    if _client is None:
        _client = httpx.AsyncClient(
            base_url=BASE,
            timeout=8.0,
            headers={
                "User-Agent": USER_AGENT,
                "X-Application": "AHWEBSHOP",
                "Accept": "application/json",
            },
        )
    return _client


async def _get_token(force=False) -> str | None:
    global _token, _token_expires
    if not force and _token and time.time() < _token_expires - 60:
        return _token
    r = await _http().post("/mobile-auth/v1/auth/token/anonymous", json={"clientId": "appie"})
    r.raise_for_status()
    data = r.json()
    _token = data["access_token"]
    _token_expires = time.time() + int(data.get("expires_in", 3600))
    return _token


async def _get(path: str, params=None):
    token = await _get_token()
    r = await _http().get(path, params=params, headers={"Authorization": f"Bearer {token}"})
    if r.status_code == 401:
        token = await _get_token(force=True)
        r = await _http().get(path, params=params, headers={"Authorization": f"Bearer {token}"})
    if r.status_code == 404:
        return None
    r.raise_for_status()
    return r.json()


def _image(p: dict) -> str | None:
    imgs = p.get("images") or []
    if not imgs:
        return None
    # Kies een plaatje rond de 200px breed: scherp genoeg, niet te zwaar.
    imgs = sorted(imgs, key=lambda i: abs((i.get("width") or 0) - 200))
    return imgs[0].get("url")


def to_product(p: dict) -> dict:
    """Zet een AH-product om naar ons eigen, simpele formaat."""
    price = p.get("currentPrice")
    if price is None:
        price = p.get("priceBeforeBonus")
    return {
        "ah_id": str(p.get("webshopId") or p.get("hqId") or "") or None,
        "name": (p.get("title") or "").strip(),
        "brand": p.get("brand"),
        "price": price,
        "price_before_bonus": p.get("priceBeforeBonus"),
        "bonus": bool(p.get("isBonus")) or bool(p.get("bonusMechanism")),
        "bonus_text": p.get("bonusMechanism"),
        "unit": p.get("salesUnitSize") or p.get("unitPriceDescription"),
        "category": p.get("mainCategory"),
        "image": _image(p),
        "source": "ah",
    }


async def search(query: str, size: int = 20) -> list[dict] | None:
    """Zoek producten. None = AH niet bereikbaar, [] = niets gevonden."""
    if not ENABLED:
        return None
    try:
        data = await _get(
            "/mobile-services/product/search/v2",
            params={"query": query, "sortOn": "RELEVANCE", "size": size, "page": 0},
        )
    except Exception as e:  # netwerk, 4xx/5xx, kapotte JSON
        log.warning("AH zoeken mislukt: %s", e)
        return None
    if not data:
        return []
    return [to_product(p) for p in data.get("products", []) if p.get("title")]


async def by_barcode(gtin: str) -> dict | None:
    if not ENABLED:
        return None
    try:
        data = await _get(f"/mobile-services/product/search/v1/gtin/{gtin}")
    except Exception as e:
        log.warning("AH barcode mislukt: %s", e)
        return None
    if not data:
        return None
    # Het antwoord is soms het product zelf, soms {"products": [...]}
    if "products" in data and data["products"]:
        data = data["products"][0]
    if not data.get("title"):
        return None
    return to_product(data)
