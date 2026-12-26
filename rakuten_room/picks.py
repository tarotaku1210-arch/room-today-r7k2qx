"""Chooses a day's worth of items from the season's keywords.

One search per seasonal keyword, then the items are taken round-robin across the
keywords, so the day's list mixes categories (electronics included) instead of
being ten items of one kind. Already-posted items are skipped.
"""
from __future__ import annotations

import time
from typing import Callable, Iterable, Optional

from rakuten_affiliate.api import RakutenApiError

from .api import Item


def pick_items(
    search_fn: Callable[[str], list[Item]],
    keywords: Iterable[str],
    *,
    exclude: Callable[[str], bool],
    count: int = 10,
    min_review: float = 4.0,
    min_review_count: int = 10,
    accept: Optional[Callable[[Item], bool]] = None,
    pause: float = 0.0,
    sleep: Callable[[float], None] = time.sleep,
) -> tuple[list[tuple[Item, str]], list[str]]:
    """Returns ([(item, keyword), ...], errors). `exclude(code)` is True for items to skip."""
    pools: list[tuple[str, list[Item]]] = []
    errors: list[str] = []
    for n, keyword in enumerate(keywords):
        if n and pause:
            sleep(pause)  # Rakuten asks for about one request per second
        try:
            found = search_fn(keyword)
        except RakutenApiError as e:
            errors.append(f"{keyword}: {e}")
            continue
        pools.append((keyword, [
            i for i in found
            if i.review_average is not None and i.review_average >= min_review
            and (i.review_count or 0) >= min_review_count and not exclude(i.code)
            and (accept is None or accept(i))
        ]))
    chosen: list[tuple[Item, str]] = []
    seen: set[str] = set()
    while len(chosen) < count and any(pool for _, pool in pools):
        for keyword, pool in pools:
            while pool and pool[0].code in seen:
                pool.pop(0)
            if pool and len(chosen) < count:
                item = pool.pop(0)
                seen.add(item.code)
                chosen.append((item, keyword))
    return chosen, errors
