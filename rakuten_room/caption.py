"""Builds ROOM post captions in a fixed four-line form:

    1. 〇〇な人へ。            who it is for / the worry or use case
    2. one sentence on what gets easier, in our own words
    3. 「私なら〜したいです。」   the poster's own-preference line, pre-filled (editable); never claims use or purchase
    4. 3-4 hashtags            words people actually search for

Deliberately NOT in the text (ROOM guidelines): the shop's product name or copy,
price, review counts, claims about the body ("よく眠れる", "冷えが治る"),
requests to click, look-alike brand words.

Wording is composed from pools, seeded by the item code and a `variant` number.
`unique_caption` tries variants until the result differs enough from captions
already used, so posts don't read alike.
"""
from __future__ import annotations

import random
import re
from typing import Iterable, Optional

from .api import Item
from .categories import (GIFT_BENEFITS, GIFT_PAINS, GIFT_VOICES, NEUTRAL_BENEFITS, NEUTRAL_PAINS, NEUTRAL_TAGS,
                         NEUTRAL_VOICES, Match, classify)

CAPTION_FORMAT = 4  # bump when the caption layout changes; saved daily picks are rewritten on a mismatch
DEFAULT_TEMPLATE = "{pain}\n{benefit}\n{voice}\n{hashtags}"
MAX_LENGTH = 300  # keep well under ROOM's comment limit
MAX_NAME_LENGTH = 36
MIN_TAGS, MAX_TAGS = 3, 4

GIFT_WORDS = ("ギフト", "プレゼント", "贈り物", "内祝い", "御祝", "お祝い", "誕生日", "母の日", "父の日", "お歳暮", "お中元")

FEATURE_WORDS = [
    "大容量", "静音", "軽量", "コンパクト", "卓上", "充電式", "コードレス", "防水", "ギフト",
    "日本製", "国産", "無添加", "まとめ買い", "おしゃれ", "ふわふわ", "ワイヤレス",
    "抗菌", "速乾", "丸洗い", "折りたたみ", "薄型", "省エネ",
]

# --- product-name cleanup (custom templates only; the default form never shows the name) ----------
_PROMO_WORDS = ("クーポン", "OFF", "off", "オフ", "ポイント", "P\\d+倍", "倍", "送料", "楽天", "1位", "位", "限定", "セール",
                "SALE", "sale", "特価", "最安", "円", "お買い物マラソン", "スーパー", "SS", "半額", "割引", "まで", "対象",
                "期間", "レビュー", "あす楽", "即納", "在庫", "今だけ", "本日", "メール便", "ランキング", "受賞", "プレゼント")
_BRACKETS = [("【", "】"), ("［", "］"), ("[", "]"), ("＼", "／"), ("★", "★"), ("☆", "☆"), ("◆", "◆"),
             ("■", "■"), ("「", "」"), ("『", "』"), ("(", ")"), ("（", "）"), ("〈", "〉"), ("《", "》")]
_PROMO_RE = re.compile("|".join(_PROMO_WORDS))


def clean_name(name: str, limit: int = MAX_NAME_LENGTH) -> str:
    """Product title without shop promo text, cut at a natural break (no '…')."""
    text = " ".join(name.replace("　", " ").split())
    for left, right in _BRACKETS:
        pattern = re.escape(left) + (r"[^%s]*" % re.escape(right)) + re.escape(right)
        text = re.sub(pattern, lambda m: " " if _PROMO_RE.search(m.group(0)) else m.group(0), text)
    text = re.sub(r"[＼★☆◆■][^ ]*(?:%s)[^ ]*" % "|".join(_PROMO_WORDS), " ", text)
    text = " ".join(text.strip(" /／＼★☆◆■-").split()) or " ".join(name.split())
    if len(text) <= limit:
        return text
    cut = text.rfind(" ", 12, limit + 1)
    return text[:cut] if cut != -1 else text[:limit]


# --- composing: one category decides every line ---------------------------------------------
def _match(item: Item) -> Optional[Match]:
    return classify(item.name, getattr(item, "genre_path", "") or "")


def is_gift(item: Item, match: Optional[Match] = None) -> bool:
    """Gift wording only where it makes sense for the kind of product (not for a humidifier or a toaster)."""
    match = match if match is not None else _match(item)
    return any(w in item.name for w in GIFT_WORDS) and (match is None or match.category.gift_ok)


def _pick_pain(match: Optional[Match], gift: bool, rng: random.Random) -> str:
    """Line 1: '〇〇な人へ。' from the product's own category; neutral wording when the kind is unknown."""
    pools = []
    if gift:
        pools += [GIFT_PAINS] * 2          # a gift item speaks to the giver first
    if match:
        pools += [match.category.pains] * (1 if gift else 3)
    return rng.choice(rng.choice(pools or [NEUTRAL_PAINS])) + "人へ。"


def _pick_benefit(match: Optional[Match], gift: bool, rng: random.Random) -> str:
    if gift and rng.random() < 0.5:
        return rng.choice(GIFT_BENEFITS)
    return rng.choice(match.category.benefits if match else NEUTRAL_BENEFITS)


def _pick_voice(item: Item, rng: random.Random, match: Optional[Match] = None) -> str:
    """Line 3: 'what I would do' in the poster's voice; a preference, not a claim of having used it."""
    match = match if match is not None else _match(item)
    if is_gift(item, match):
        return rng.choice(GIFT_VOICES)
    return rng.choice(match.category.voices if match else NEUTRAL_VOICES)


def suggest_hashtags(item: Item, base: Optional[list[str]] = None, *, limit: int = MAX_TAGS,
                     rng: Optional[random.Random] = None, match: Optional[Match] = None) -> list[str]:
    """Your own tags first (up to 2), then the product noun found in the title, then the category's search
    words, then features from the title. Tags of another kind of product never get in."""
    rng = rng or random.Random(item.code)
    match = match if match is not None else _match(item)
    own = [t.lstrip("#").strip() for t in (base or []) if t.strip("# ")]
    nouns = [n for n in (match.nouns if match else []) if len(n) >= 2][:2]
    rest = list(match.category.tags[1:]) if match else []
    rng.shuffle(rest)                                  # the first category tag is the main one: always kept
    category = list(match.category.tags[:1]) + rest if match else []
    features = [w for w in FEATURE_WORDS if w in item.name]
    fallback = list(NEUTRAL_TAGS) if not match else []
    tags: list[str] = []
    for t in own[:2] + nouns + category + features + fallback + own[2:]:
        if t and t not in tags:
            tags.append(t)
    return _combine_modifiers(tags, (nouns[0] if nouns else (match.category.tags[0] if match else "")))[:limit]


# A tag that is only a modifier ("おすすめ", "日本製") means nothing alone: it becomes "〇〇おすすめ" / "日本製〇〇",
# or is dropped when the product noun is unknown.
_MODIFIER_TAGS = set(FEATURE_WORDS) | {"おすすめ"}


def _combine_modifiers(tags: list, main: str) -> list:
    out: list = []
    for t in tags:
        if t in _MODIFIER_TAGS:
            if not main or main == t or t in main:
                continue
            t = main + t if t in ("おすすめ", "ギフト") else t + main
        if t not in out:
            out.append(t)
    return out


def _format_tags(hashtags: Optional[list[str]]) -> str:
    return " ".join(f"#{t.lstrip('#')}" for t in (hashtags or []) if t.strip("# "))


def _cap(text: str) -> str:
    return text if len(text) <= MAX_LENGTH else text[: MAX_LENGTH - 1] + "…"


def compose_caption(item: Item, *, hashtags: Optional[list[str]] = None, variant: int = 0,
                    auto_tags: bool = True) -> str:
    rng = random.Random(f"{item.code}:{variant}")
    match = _match(item)
    gift = is_gift(item, match)
    tag_list = suggest_hashtags(item, hashtags, rng=rng, match=match) if auto_tags else (hashtags or [])
    lines = [_pick_pain(match, gift, rng), _pick_benefit(match, gift, rng), _pick_voice(item, rng, match),
             _format_tags(tag_list)]
    return _cap("\n".join(ln for ln in lines if ln))


def build_caption(
    item: Item,
    *,
    template: str = DEFAULT_TEMPLATE,
    hashtags: Optional[list[str]] = None,
    variant: int = 0,
    auto_tags: bool = True,
) -> str:
    """Default template => the four-line form. A custom template may use {pain} {benefit}
    {voice} {hashtags} plus {name} {price} {review} {shop} (its content is the user's own call)."""
    if template == DEFAULT_TEMPLATE:
        return compose_caption(item, hashtags=hashtags, variant=variant, auto_tags=auto_tags)
    rng = random.Random(f"{item.code}:{variant}")
    match = _match(item)
    gift = is_gift(item, match)
    price = f"{item.price:,}円" if item.price is not None else ""
    review = (f"（レビュー {item.review_average:.1f} / {item.review_count}件）"
              if item.review_average is not None and item.review_count else "")
    tag_list = suggest_hashtags(item, hashtags, rng=rng, match=match) if auto_tags else (hashtags or [])
    text = template.format(
        pain=_pick_pain(match, gift, rng), benefit=_pick_benefit(match, gift, rng), voice=_pick_voice(item, rng, match),
        name=clean_name(item.name), price=price, review=review, shop=item.shop,
        hashtags=_format_tags(tag_list),
    )
    return _cap("\n".join(line.rstrip() for line in text.splitlines()).strip())


# --- sale line: one short sentence put before line 1 while a Rakuten sale is on ------------------
# No numbers, point rates or prices: only "buy it while the sale is on". {sale} is the sale's short name.
SALE_TEMPLATES = [
    "{sale}のうちに買っておきたい{genre}", "{sale}にそろえておきたい{genre}", "{sale}のタイミングで選びたい{genre}",
    "{sale}の買い物リストに入れておきたい{genre}", "{sale}をきっかけに見直したい{genre}", "{sale}で選ぶならこれ",
]
SALE_TEMPLATES_BEFORE = [      # the day before the start: it has not begun yet
    "{sale}の前に見ておきたい{genre}", "{sale}に向けてそろえておきたい{genre}",
    "{sale}が始まる前に選んでおきたい{genre}", "{sale}の買い物リストに先に入れておきたい{genre}",
    "{sale}の前に、気になる{genre}をチェック",
]
_SALE_BANNED = re.compile(r"[0-9０-９]|倍|%|％|円|ポイント|ポイ活|割|半額|特価|OFF|off|クーポン|最安|激安|格安|安い|お得")


def sale_label(label: str) -> str:
    """The sale's short name for the sentence; one that carries numbers, rates or prices becomes 'セール'."""
    label = " ".join((label or "").split())
    return "セール" if not label or _SALE_BANNED.search(label) else label


def sale_line(item: Item, label: str, *, variant: int = 0, before_start: bool = False) -> str:
    """One sentence for the top of the caption. `before_start` is for the day before the sale begins."""
    rng = random.Random(f"sale:{item.code}:{variant}:{before_start}")
    match = _match(item)
    genre = match.category.genre if match else ("贈り物" if is_gift(item, match) else "アイテム")
    templates = SALE_TEMPLATES_BEFORE if before_start else SALE_TEMPLATES
    return rng.choice(templates).format(sale=sale_label(label), genre=genre)


# --- no-repeat guard ----------------------------------------------------------------------------
def _bigrams(text: str) -> set:
    body = "".join(ln for ln in text.splitlines() if not ln.lstrip().startswith("#"))
    body = re.sub(r"\s+", "", body)
    return {body[i:i + 2] for i in range(len(body) - 1)}


def similarity(a: str, b: str) -> float:
    """Jaccard similarity of character bigrams (hashtag lines ignored); 1.0 = identical."""
    x, y = _bigrams(a), _bigrams(b)
    return len(x & y) / len(x | y) if x and y else 0.0


def _body(caption: str) -> list[str]:
    lines = caption.splitlines()
    return lines[1:] if len(lines) >= 5 else lines          # drop a sale line, if one was added on top


def first_line(caption: str) -> str:
    """The '〇〇な人へ。' line, used to avoid repeating the same opening."""
    body = _body(caption)
    return body[0].strip() if body else ""


def unique_caption(
    item: Item,
    *,
    used: Iterable[str],
    template: str = DEFAULT_TEMPLATE,
    hashtags: Optional[list[str]] = None,
    threshold: float = 0.45,
    max_tries: int = 80,
    auto_tags: bool = True,
) -> str:
    """Tries variants until the caption is not too similar to any in `used`."""
    used = list(used)
    used_openings = {first_line(u) for u in used}
    used_benefits = {_body(u)[1].strip() for u in used if len(_body(u)) > 1}
    best, best_score = "", 4.0
    for variant in range(max_tries):
        caption = build_caption(item, template=template, hashtags=hashtags, variant=variant,
                                auto_tags=auto_tags)
        score = max((similarity(caption, u) for u in used), default=0.0)
        lines = _body(caption)
        if first_line(caption) in used_openings:
            score += 1.0  # same opening line as an earlier post: only as a last resort
        if len(lines) > 1 and lines[1].strip() in used_benefits:
            score += 0.5
        if score < threshold:
            return caption
        if score < best_score:
            best, best_score = caption, score
    return best
