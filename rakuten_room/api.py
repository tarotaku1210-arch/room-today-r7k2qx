"""Rakuten Ichiba item search client (keyword search) using only the stdlib.

Supports both response shapes of the Ichiba Item Search API: the older one
wraps every item as ``{"Item": {...}}`` and the 20220601 one returns the item
fields directly. The endpoint, access key and Referer are configurable for
the same reason as in ``rakuten_affiliate.api`` (the platform keeps changing).
"""
from __future__ import annotations

import json
import re
import urllib.parse
from dataclasses import dataclass
from typing import Any, Optional

from rakuten_affiliate.api import Fetcher, RakutenApiError, _default_fetch

DEFAULT_ENDPOINT = "https://app.rakuten.co.jp/services/api/IchibaItem/Search/20220601"
# New API platform (UUID-style application IDs that come with an access key).
NEW_PLATFORM_ENDPOINT = "https://openapi.rakuten.co.jp/ichibams/api/IchibaItem/Search/20260701"

SORTS = {
    "standard": "standard",
    "review-count": "-reviewCount",
    "review-average": "-reviewAverage",
    "price-asc": "+itemPrice",
    "price-desc": "-itemPrice",
    "updated": "-updateTimestamp",
}


@dataclass
class Item:
    code: str  # e.g. "shopcode:10000123" -- what ROOM's post page takes
    name: str
    price: Optional[int]
    url: str
    shop: str
    image_url: str
    review_average: Optional[float]
    review_count: Optional[int]
    caption: str
    rank: Optional[int] = None  # position in a ranking (None for keyword search)
    genre_id: str = ""          # Rakuten's own genre of the product (leaf)
    catchcopy: str = ""
    genre_path: str = ""        # e.g. "家電 > 季節家電 > 加湿器", filled in by rakuten_room.genres when available


def _opt(value: Any, cast: Any) -> Any:
    if value in (None, ""):
        return None
    try:
        return cast(value)
    except (TypeError, ValueError):
        return None


def _first_image(raw: Any) -> str:
    if not raw:
        return ""
    first = raw[0]
    if isinstance(first, dict):
        return first.get("imageUrl", "")
    return str(first)


def parse_items(payload: dict) -> list[Item]:
    items = []
    for entry in payload.get("Items", []):
        data = entry.get("Item", entry) if isinstance(entry, dict) else {}
        if not data.get("itemName") or not data.get("itemCode"):
            continue
        items.append(
            Item(
                code=data["itemCode"],
                name=data["itemName"],
                price=_opt(data.get("itemPrice"), int),
                url=data.get("affiliateUrl") or data.get("itemUrl", ""),
                shop=data.get("shopName", ""),
                image_url=_first_image(data.get("mediumImageUrls")),
                review_average=_opt(data.get("reviewAverage"), float),
                review_count=_opt(data.get("reviewCount"), int),
                caption=data.get("itemCaption", ""),
                rank=_opt(data.get("rank"), int),
                genre_id=str(data.get("genreId") or ""),
                catchcopy=data.get("catchcopy", "") or "",
            )
        )
    return items


# Ichiba Item Ranking: endpoints are unverified guesses (the official docs could not be
# checked); override with RAKUTEN_RANKING_API_ENDPOINT if they differ.
RANKING_ENDPOINT = "https://app.rakuten.co.jp/services/api/IchibaItem/Ranking/20220601"
RANKING_NEW_PLATFORM_ENDPOINT = "https://openapi.rakuten.co.jp/ichibaranking/api/IchibaItem/Ranking/20220601"


_HOST_RE = re.compile(r"^[a-z0-9]([a-z0-9-]*[a-z0-9])?(\.[a-z0-9]([a-z0-9-]*[a-z0-9])?)+$")


def build_origin_headers(referer: str) -> dict:
    """Referer/Origin headers from the registered site URL (ASCII/punycode only).
    The value itself is never put in an error message (logs may be public)."""
    if not referer:
        return {}
    parts = urllib.parse.urlsplit(referer if "://" in referer else f"https://{referer}")
    host = parts.hostname or ""
    try:
        host = host.encode("idna").decode("ascii")
    except UnicodeError:
        host = ""
    if not _HOST_RE.match(host):
        raise RakutenApiError(
            "RAKUTEN_ALLOWED_SITE / RAKUTEN_REFERER must be the site URL or domain registered in your "
            "Rakuten app (e.g. https://example.com/): letters, digits, dots and hyphens only, no spaces or quotes"
        )
    scheme = parts.scheme if parts.scheme in ("http", "https") else "https"
    origin = f"{scheme}://{host}"
    return {"Referer": origin + "/", "Origin": origin}


def search_items(
    keyword: str,
    *,
    application_id: str,
    affiliate_id: str = "",
    access_key: str = "",
    referer: str = "",
    endpoint: str = DEFAULT_ENDPOINT,
    limit: int = 10,
    sort: str = "standard",
    min_price: Optional[int] = None,
    max_price: Optional[int] = None,
    fetch: Fetcher = _default_fetch,
) -> list[Item]:
    params: dict = {
        "format": "json",
        "formatVersion": 2,
        "applicationId": application_id,
        "keyword": keyword,
        "hits": max(1, min(limit, 30)),
        "sort": SORTS.get(sort, sort),
        "imageFlag": 1,
        "availability": 1,
    }
    if affiliate_id:
        params["affiliateId"] = affiliate_id
    if access_key:
        params["accessKey"] = access_key
    if min_price is not None:
        params["minPrice"] = min_price
    if max_price is not None:
        params["maxPrice"] = max_price
    headers = build_origin_headers(referer)
    body = fetch(f"{endpoint}?{urllib.parse.urlencode(params)}", headers)
    try:
        payload = json.loads(body)
    except json.JSONDecodeError as e:
        raise RakutenApiError(f"Unexpected non-JSON response: {body[:200]}") from e
    if "error" in payload:
        raise RakutenApiError(f"{payload['error']}: {payload.get('error_description', '')}")
    return parse_items(payload)[:limit]


def fetch_ranking(
    genre_id: str = "",
    *,
    application_id: str,
    affiliate_id: str = "",
    access_key: str = "",
    referer: str = "",
    endpoint: str = RANKING_ENDPOINT,
    fetch: Fetcher = _default_fetch,
) -> list[Item]:
    """Best-selling items (overall, or one genre when `genre_id` is given), best first."""
    params: dict = {"format": "json", "formatVersion": 2, "applicationId": application_id}
    if genre_id:
        params["genreId"] = genre_id
    if affiliate_id:
        params["affiliateId"] = affiliate_id
    if access_key:
        params["accessKey"] = access_key
    body = fetch(f"{endpoint}?{urllib.parse.urlencode(params)}", build_origin_headers(referer))
    try:
        payload = json.loads(body)
    except json.JSONDecodeError as e:
        raise RakutenApiError(f"Unexpected non-JSON response: {body[:200]}") from e
    if "error" in payload:
        raise RakutenApiError(f"{payload['error']}: {payload.get('error_description', '')}")
    return sorted(parse_items(payload), key=lambda i: i.rank if i.rank is not None else 10**6)
