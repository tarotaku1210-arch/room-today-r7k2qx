"""Rakuten's own genre name for a product ("家電 > 季節家電 > 加湿器"): the most reliable hint about
what kind of product it is. Best effort: the endpoint could not be checked from where this was written, so
any failure is reported once (a warning in the log) and the caption falls back to the title alone.
"""
from __future__ import annotations

import json
import os
import time
import urllib.parse
from typing import Callable, Optional

from rakuten_affiliate.api import Fetcher, RakutenApiError, _default_fetch

from .api import Item, build_origin_headers

GENRE_ENDPOINT = "https://app.rakuten.co.jp/services/api/IchibaGenre/Search/20140222"
GENRE_NEW_PLATFORM_ENDPOINT = "https://openapi.rakuten.co.jp/ichibagt/api/IchibaGenre/Search/20140222"


def _name(entry: dict) -> str:
    inner = entry.get("parent") or entry.get("current") or entry   # the older response wraps each entry
    return str(inner.get("genreName", "")).strip()


def parse_genre_path(payload: dict) -> str:
    parents = [_name(p) for p in payload.get("parents", [])]
    current = payload.get("current") or {}
    names = [n for n in parents + [_name(current)] if n]
    return " > ".join(names)


def fetch_genre_path(
    genre_id: str,
    *,
    application_id: str,
    access_key: str = "",
    referer: str = "",
    endpoint: str = GENRE_ENDPOINT,
    fetch: Fetcher = _default_fetch,
) -> str:
    params = {"format": "json", "applicationId": application_id, "genreId": genre_id}
    if access_key:
        params["accessKey"] = access_key
    body = fetch(f"{endpoint}?{urllib.parse.urlencode(params)}", build_origin_headers(referer))
    try:
        payload = json.loads(body)
    except json.JSONDecodeError as e:
        raise RakutenApiError("genre API: not JSON") from e
    if "error" in payload:
        raise RakutenApiError(f"genre API: {payload.get('error')}")
    return parse_genre_path(payload)


def enrich_genres(
    items: list,
    cache_path: str,
    *,
    application_id: str,
    access_key: str = "",
    referer: str = "",
    endpoint: Optional[str] = None,
    fetch: Fetcher = _default_fetch,
    pause: float = 1.0,
    sleep: Callable[[float], None] = time.sleep,
) -> Optional[str]:
    """Sets `genre_path` on every item that has a genre id. Returns a short problem description (or None).
    The first failure stops further lookups, so a wrong endpoint costs one request, not ten."""
    try:
        with open(cache_path, encoding="utf-8") as f:
            cache: dict = json.load(f)
    except (OSError, ValueError):
        cache = {}
    endpoint = endpoint or (GENRE_NEW_PLATFORM_ENDPOINT if access_key else GENRE_ENDPOINT)
    problem: Optional[str] = None
    asked = False
    for item in items:
        gid = getattr(item, "genre_id", "")
        if not gid:
            continue
        if gid not in cache and problem is None:
            if asked and pause:
                sleep(pause)
            asked = True
            try:
                cache[gid] = fetch_genre_path(gid, application_id=application_id, access_key=access_key,
                                              referer=referer, endpoint=endpoint, fetch=fetch)
            except RakutenApiError as e:
                problem = str(e)[:160]
        item.genre_path = cache.get(gid, "")
    try:
        os.makedirs(os.path.dirname(cache_path) or ".", exist_ok=True)
        with open(cache_path, "w", encoding="utf-8") as f:
            json.dump(cache, f, ensure_ascii=False)
    except OSError:
        pass
    return problem
