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
import shutil
import sys
from typing import Callable, Optional

from rakuten_affiliate.api import RakutenApiError

from .api import DEFAULT_ENDPOINT, NEW_PLATFORM_ENDPOINT, Item, build_origin_headers, search_items
from .caption import sale_line, unique_caption
from .envutil import env, referer
from .genres import enrich_genres
from .picks import pick_items
from .seasonal import FOCUS_KEYWORDS, focus_accepts
from .sales import Sale, load_sales, relevant
from .selectors import RoomSelectors

JST = dt.timezone(dt.timedelta(hours=9))
KEEP_DAYS = 30        # an item picked within this many days is not picked again
KEEP_CAPTIONS = 300   # recent captions remembered, so new ones are written differently
STATIC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")
TEMPLATE = os.path.join(STATIC, "mobile.html")          # the ROOM page
INSTA_TEMPLATE = os.path.join(STATIC, "insta.html")     # the Instagram page (a separate page, /insta/)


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


def write_site(out_dir: str, data: dict) -> None:
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, "index.html"), "w", encoding="utf-8") as f:
        f.write(render_page(data))
    with open(os.path.join(out_dir, "robots.txt"), "w", encoding="utf-8") as f:
        f.write("User-agent: *\nDisallow: /\n")


def run(
    out_dir: str,
    state_dir: str,
    *,
    search: Callable[..., list[Item]] = search_items,
    today: Optional[dt.date] = None,
    pause: float = 1.0,
    count: int = 10,
    base_tags: Optional[list[str]] = None,
    sales: Optional[list[Sale]] = None,
    now: Optional[dt.datetime] = None,
) -> dict:
    now = now or dt.datetime.now(JST)
    today = today or now.date()
    sales = relevant(sales or [], now)       # on now, or starting within 36 hours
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

    keywords = list(FOCUS_KEYWORDS)
    picks, errors = pick_items(
        lambda kw: search(kw, limit=30, sort="review-count", **creds), keywords,
        exclude=recent.__contains__, accept=focus_accepts, count=count, pause=pause)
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

    # Rakuten's genre name tells what the product really is (best effort; the title alone is the fallback)
    genre_problem = enrich_genres(
        [i for i, _ in picks], os.path.join(state_dir, "genres.json"), application_id=app_id,
        access_key=access_key, referer=creds["referer"], endpoint=env("RAKUTEN_GENRE_API_ENDPOINT") or None,
        pause=pause)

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
            # one short sentence per sale; the page puts the right one in front only while that sale is on
            "sale_lines": [{"pre": sale_line(item, sl.label, before_start=True), "on": sale_line(item, sl.label)}
                           for sl in sales],
        })

    data = {"date": today.isoformat(), "keywords": keywords, "items": items,
            "sales": [sl.to_json() for sl in sales]}
    write_site(out_dir, data)
    _save_json(os.path.join(state_dir, "last_data.json"), data)  # shown again if a later day cannot be built

    for item, _ in picks:
        picked[item.code] = today.isoformat()
    picked = {c: d for c, d in picked.items() if (today - dt.date.fromisoformat(d)).days < KEEP_DAYS * 2}
    _save_json(picked_path, picked)
    _save_json(captions_path, used[-KEEP_CAPTIONS:])
    return {"count": len(items), "keywords": keywords, "errors": len(errors), "genre_problem": genre_problem}


def _reuse_today(out_dir: str, state_dir: str, *, sales=None, now=None, **_ignored) -> Optional[dict]:
    """Extra scheduled runs (GitHub sometimes drops one) must not swap today's list for a new one:
    when today's list already exists, publish it again (with the current sale periods) and stop."""
    now = now or dt.datetime.now(JST)
    last = _load_json(os.path.join(state_dir, "last_data.json"), None)
    if not last or last.get("date") != now.date().isoformat() or not last.get("items"):
        return None
    last["sales"] = [sl.to_json() for sl in relevant(sales or [], now)]
    last.pop("stale", None)
    last.pop("error", None)
    write_site(out_dir, last)
    return {"count": len(last["items"]), "keywords": last.get("keywords", []), "errors": 0, "genre_problem": ""}


def build(out_dir: str, state_dir: str, *, ig_dir: str = "ig", keep_today: bool = False, **kwargs) -> tuple[bool, dict]:
    """Builds the whole site. If today's ROOM picks cannot be made (API trouble, wrong settings), the
    page still goes out with the last good list (marked as old) and the reason, so the other tabs
    keep working. Returns (room_ok, result)."""
    room_ok, result = True, {}
    try:
        result = _reuse_today(out_dir, state_dir, **kwargs) if keep_today else None
        result = result or run(out_dir, state_dir, **kwargs)
    except SystemExit as e:
        room_ok = False
        reason = " ".join(str(e.code).split())[:400]
        last = _load_json(os.path.join(state_dir, "last_data.json"), None)
        data = {"date": (last or {}).get("date") or dt.datetime.now(JST).date().isoformat(),
                "keywords": (last or {}).get("keywords", []), "items": (last or {}).get("items", []),
                "stale": bool(last), "error": reason}
        write_site(out_dir, data)
        result = {"count": len(data["items"]), "keywords": data["keywords"], "errors": 1}
    if os.path.isdir(ig_dir):  # a page of its own at /insta/, never mixed into the ROOM page
        dest = os.path.join(out_dir, "insta")
        shutil.copytree(ig_dir, dest, dirs_exist_ok=True)
        shutil.copyfile(INSTA_TEMPLATE, os.path.join(dest, "index.html"))
    return room_ok, result


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Build the phone site (static HTML)")
    parser.add_argument("--out", default="site", help="Output folder for the site")
    parser.add_argument("--state", default="state", help="Folder that remembers picked items and captions")
    parser.add_argument("--ig", default="ig", help="Folder with the Instagram posts (published as its own page, /insta/)")
    parser.add_argument("--sales", default="sales.txt", help="Text file with the sale periods (JST), edited by hand")
    parser.add_argument("--count", type=int, default=10)
    args = parser.parse_args(argv)
    base_tags = [t.strip() for t in os.environ.get("ROOM_BASE_TAGS", "").split(",") if t.strip()]
    sales, problems = load_sales(args.sales)
    for problem in problems[:10]:
        print(f"::warning file={args.sales}::{problem}")
    keep_today = os.environ.get("ROOM_KEEP_TODAY") == "1"
    room_ok, result = build(args.out, args.state, ig_dir=args.ig, keep_today=keep_today, count=args.count, base_tags=base_tags, sales=sales)
    if result.get("genre_problem"):
        print(f"::warning::Rakuten genre lookup failed ({result['genre_problem']}); captions use the product title only. "
              "Set RAKUTEN_GENRE_API_ENDPOINT if the endpoint differs.")
    if room_ok:
        print(f"Built {result['count']} ROOM items for keywords: {', '.join(result['keywords'])}"
              + (f" ({result['errors']} keyword searches failed)" if result["errors"] else ""))
    else:
        print("::warning::Today's ROOM picks could not be built; the page shows the last good list and the reason.")
    out_file = os.environ.get("GITHUB_OUTPUT")
    if out_file:
        with open(out_file, "a", encoding="utf-8") as f:
            f.write(f"room_ok={'true' if room_ok else 'false'}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
