"""CSS/text selectors used to drive Rakuten ROOM via Playwright.

ROOM has no official posting API and its DOM could not be verified from this
sandbox (no access to rakuten.co.jp pages), so these are best-effort defaults.
Override any value via ``room_selectors.json`` in the current directory; no
Python changes needed. Verify with ``rakuten-room post --headed`` first.
"""
from __future__ import annotations

import dataclasses
import json
import os


@dataclasses.dataclass
class RoomSelectors:
    login_url: str = "https://room.rakuten.co.jp/"
    logged_in_indicator: str = 'a[href*="/room_"], [class*="user-icon"], [class*="profile"]'
    # {code} is the Ichiba itemCode ("shopcode:10000123").
    post_url_template: str = "https://room.rakuten.co.jp/mix?itemcode={code}&scid=we_room_upc60"
    comment_input: str = "textarea"
    submit_button: str = 'button:has-text("投稿"), button:has-text("完了")'
    # Text/element that appears once the post succeeded; empty = skip the check.
    success_indicator: str = ""


def load_selectors(config_path: str = "room_selectors.json") -> RoomSelectors:
    selectors = RoomSelectors()
    if not os.path.exists(config_path):
        return selectors
    with open(config_path, encoding="utf-8") as f:
        overrides = json.load(f)
    known = {field.name for field in dataclasses.fields(RoomSelectors)}
    for key, value in overrides.items():
        if key in known:
            setattr(selectors, key, value)
    return selectors
