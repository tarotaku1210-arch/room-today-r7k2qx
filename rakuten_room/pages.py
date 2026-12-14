"""Builds the phone page: today's 10 seasonal picks with captions, as one static HTML file.

Run daily by GitHub Actions (see room_today/), so it works without the PC being on.
Standard library only. Secrets (Rakuten keys) are read from the environment and are
never written into the page or the saved state. Posting stays manual: the page only
copies the caption and opens ROOM's post screen.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import sys
from typing import Callable, Optional

from rakuten_affiliate.api import RakutenApiError

from .api import DEFAULT_ENDPOINT, NEW_PLATFORM_ENDPOINT, Item, build_origin_headers, search_items
from .caption import unique_caption
from .envutil import env, referer
from .picks import pick_items
from .seasonal import seasonal_keywords
from .selectors import RoomSelectors

JST = dt.timezone(dt.timedelta(hours=9))
KEEP_DAYS = 30        # an item picked within this many days is not picked again
KEEP_CAPTIONS = 300   # recent captions remembered, so new ones are written differently
TEMPLATE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static", "mobile.html")


def _load_json(path: str, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def _save_json(path: str, data) -> None:
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    os.replace(tmp, path)


def render_page(data: dict) -> str:
    """The page HTML with the day's data embedded (safe inside a <script> element)."""
    with open(TEMPLATE, encoding="utf-8") as f:
        html = f.read()
    blob = json.dumps(data, ensure_ascii=False).replace("</", "<\\/").replace("<!--", "<\\!--")
    return html.replace("__DATA__", blob)


def run(
    out_dir: str,
    state_dir: str,
    *,
    search: Callable[..., list[Item]] = search_items,
    today: Optional[dt.date] = None,
    pause: float = 1.0,
    count: int = 10,
    base_tags: Optional[list[str]] = None,
) -> dict:
    today = today or dt.datetime.now(JST).date()
    app_id = env("RAKUTEN_APPLICATION_ID", "RAKUTEN_APP_ID")
    if not app_id:
        raise SystemExit("RAKUTEN_APP_ID is not set (add it as a repository secret)")
    access_key = env("RAKUTEN_ACCESS_KEY")
    creds = {
        "application_id": app_id, "affiliate_id": env("RAKUTEN_AFFILIATE_ID"), "access_key": access_key,
        "referer": referer(),
        "endpoint": env("RAKUTEN_ITEM_API_ENDPOINT") or (NEW_PLATFORM_ENDPOINT if access_key else DEFAULT_ENDPOINT),
    }

    picked_path = os.path.join(state_dir, "picked.json")
    captions_path = os.path.join(state_dir, "captions.json")
    picked: dict = _load_json(picked_path, {})
    recent = {c for c, d in picked.items()
              if (today - dt.date.fromisoformat(d)).days < KEEP_DAYS}
    used: list = _load_json(captions_path, [])

    keywords = seasonal_keywords(today)
    picks, errors = pick_items(
        lambda kw: search(kw, limit=30, sort="review-count", **creds), keywords,
        exclude=recent.__contains__, count=count, pause=pause)
    if not picks:
        message = errors[0][:300] if errors else "No results."
        if "REFERRER" in message.upper():
            sent = build_origin_headers(creds["referer"]) if creds["referer"] else {}
            origin = sent.get("Origin", "")
            message += (
                " | HINT: Rakuten did not accept the Referer. Check that the secret RAKUTEN_ALLOWED_SITE is exactly the "
                "same as the 'allowed website' registered in the Rakuten app (same value as RAKUTEN_ALLOWED_SITE in the "
                f"PC's .env). Sent: {'yes' if sent else 'NO Referer (secret empty?)'}"
                + (f", scheme={origin.split('://')[0]}, host length={len(origin.split('://')[1])} chars" if origin else "")
            )
        raise SystemExit("No items could be picked today. " + message)

    template = RoomSelectors().post_url_template
    items = []
    for item, keyword in picks:
        caption = unique_caption(item, used=used, hashtags=base_tags or [])
        used.append(caption)
        items.append({
            "code": item.code, "name": item.name, "price": item.price, "shop": item.shop,
            "image_url": item.image_url, "review_average": item.review_average,
            "review_count": item.review_count, "caption": caption, "keyword": keyword,
            "room_url": template.format(code=item.code),
        })

    data = {"date": today.isoformat(), "keywords": keywords, "items": items}
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, "index.html"), "w", encoding="utf-8") as f:
        f.write(render_page(data))
    with open(os.path.join(out_dir, "robots.txt"), "w", encoding="utf-8") as f:
        f.write("User-agent: *\nDisallow: /\n")

    for item, _ in picks:
        picked[item.code] = today.isoformat()
    picked = {c: d for c, d in picked.items() if (today - dt.date.fromisoformat(d)).days < KEEP_DAYS * 2}
    _save_json(picked_path, picked)
    _save_json(captions_path, used[-KEEP_CAPTIONS:])
    return {"count": len(items), "keywords": keywords, "errors": len(errors)}


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Build today's phone page (static HTML)")
    parser.add_argument("--out", default="site", help="Output folder for the page")
    parser.add_argument("--state", default="state", help="Folder that remembers picked items and captions")
    parser.add_argument("--count", type=int, default=10)
    args = parser.parse_args(argv)
    base_tags = [t.strip() for t in os.environ.get("ROOM_BASE_TAGS", "").split(",") if t.strip()]
    try:
        result = run(args.out, args.state, count=args.count, base_tags=base_tags)
    except RakutenApiError as e:  # pragma: no cover - run() turns these into "no items"
        print(f"Rakuten API error: {str(e)[:200]}", file=sys.stderr)
        return 1
    print(f"Built {result['count']} items for keywords: {', '.join(result['keywords'])}"
          + (f" ({result['errors']} keyword searches failed)" if result["errors"] else ""))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
