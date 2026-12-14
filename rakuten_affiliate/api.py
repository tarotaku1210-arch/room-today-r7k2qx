"""Rakuten Travel hotel search client (keyword search) using only the stdlib.

The Rakuten Web Service API has been changing (new platform, access keys,
Referer checks). The endpoint and headers are therefore configurable so the
tool keeps working without code changes. Pass ``affiliate_id`` and the
returned URLs are already affiliate URLs.
"""
from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from typing import Any, Callable, Optional

DEFAULT_ENDPOINT = "https://app.rakuten.co.jp/services/api/Travel/KeywordHotelSearch/20170426"

# fetch(url, headers) -> response body text. Injectable for tests.
Fetcher = Callable[[str, dict], str]


class RakutenApiError(RuntimeError):
    pass


@dataclass
class Hotel:
    name: str
    url: str  # affiliate URL when affiliate_id was supplied
    plan_url: str
    image_url: str
    min_charge: Optional[int]
    review_average: Optional[float]
    review_count: Optional[int]
    address: str
    access: str
    special: str


def _default_fetch(url: str, headers: dict) -> str:
    request = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return response.read().decode("utf-8")
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", errors="replace")
        raise RakutenApiError(f"Rakuten API returned HTTP {e.code}: {detail}") from e
    except urllib.error.URLError as e:
        host = urllib.parse.urlsplit(url).hostname
        raise RakutenApiError(f"Could not reach Rakuten API ({host}): {e.reason}") from e


def _basic_info(entry: dict) -> dict:
    # Each hotel is a list like [{"hotelBasicInfo": {...}}, {"roomInfo": ...}].
    items = entry.get("hotel", [])
    for item in items:
        if isinstance(item, dict) and "hotelBasicInfo" in item:
            return item["hotelBasicInfo"]
    return {}


def _opt(value: Any, cast: Callable[[Any], Any]) -> Any:
    if value in (None, ""):
        return None
    try:
        return cast(value)
    except (TypeError, ValueError):
        return None


def parse_hotels(payload: dict) -> list[Hotel]:
    hotels = []
    for entry in payload.get("hotels", []):
        info = _basic_info(entry)
        if not info.get("hotelName"):
            continue
        hotels.append(
            Hotel(
                name=info["hotelName"],
                url=info.get("hotelInformationUrl", ""),
                plan_url=info.get("planListUrl") or info.get("hotelInformationUrl", ""),
                image_url=info.get("hotelImageUrl") or info.get("hotelThumbnailUrl") or "",
                min_charge=_opt(info.get("hotelMinCharge"), int),
                review_average=_opt(info.get("reviewAverage"), float),
                review_count=_opt(info.get("reviewCount"), int),
                address=f"{info.get('address1', '')}{info.get('address2', '')}",
                access=info.get("access", ""),
                special=info.get("hotelSpecial", ""),
            )
        )
    return hotels


def search_hotels(
    keyword: str,
    *,
    application_id: str,
    affiliate_id: str = "",
    access_key: str = "",
    referer: str = "",
    endpoint: str = DEFAULT_ENDPOINT,
    limit: int = 3,
    fetch: Fetcher = _default_fetch,
) -> list[Hotel]:
    params = {
        "format": "json",
        "applicationId": application_id,
        "keyword": keyword,
        "hits": max(1, min(limit, 30)),
        "datumType": 1,
    }
    if affiliate_id:
        params["affiliateId"] = affiliate_id
    if access_key:
        params["accessKey"] = access_key
    headers = {"Referer": referer} if referer else {}
    body = fetch(f"{endpoint}?{urllib.parse.urlencode(params)}", headers)
    try:
        payload = json.loads(body)
    except json.JSONDecodeError as e:
        raise RakutenApiError(f"Unexpected non-JSON response: {body[:200]}") from e
    if "error" in payload:
        raise RakutenApiError(f"{payload['error']}: {payload.get('error_description', '')}")
    return parse_hotels(payload)[:limit]
