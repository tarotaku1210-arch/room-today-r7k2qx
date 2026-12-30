"""Seasonal search keywords (a rough guide by month, not measured demand data)."""
from __future__ import annotations

import datetime as dt
from typing import Optional

SEASONAL_KEYWORDS = {
    1: ["加湿器", "ヒーター", "毛布", "あったか インナー", "福袋", "花粉対策"],
    2: ["加湿器", "ホットカーペット", "花粉対策", "バレンタイン", "収納", "新生活"],
    3: ["新生活", "空気清浄機", "収納ボックス", "花粉対策", "コードレス掃除機", "ひな祭り"],
    4: ["新生活", "サーキュレーター", "空気清浄機", "日焼け止め", "お弁当箱", "衣替え"],
    5: ["除湿機", "扇風機", "日焼け止め", "梅雨対策", "母の日", "冷感"],
    6: ["除湿機", "扇風機", "梅雨対策", "ひんやり", "父の日", "レインブーツ"],
    7: ["扇風機", "ハンディファン", "冷感", "水筒", "虫よけ", "お中元"],
    8: ["ハンディファン", "扇風機", "冷感", "日焼け対策", "水筒", "防災グッズ"],
    9: ["モバイルバッテリー", "加湿器", "防災グッズ", "衣替え", "秋 インテリア", "ハロウィン"],
    10: ["加湿器", "ヒーター", "毛布", "ひざ掛け", "ハロウィン", "鍋"],
    11: ["ヒーター", "加湿器", "電気毛布", "毛布", "クリスマス", "お歳暮"],
    12: ["ヒーター", "加湿器", "クリスマス", "大掃除", "福袋", "おせち"],
}
# Keywords that are electronics: every month's list holds at least two (checked in the tests).
ELECTRONICS = {
    "加湿器", "ヒーター", "ホットカーペット", "電気毛布", "空気清浄機", "コードレス掃除機", "サーキュレーター",
    "除湿機", "扇風機", "ハンディファン", "モバイルバッテリー",
}


def seasonal_keywords(today: Optional[dt.date] = None) -> list[str]:
    return list(SEASONAL_KEYWORDS[(today or dt.date.today()).month])


# The phone page sticks to ONE genre (people who sell keep to one): winter bedding and loungewear.
# One search per keyword; the picker takes the results round-robin, so no single kind dominates the ten.
FOCUS_KEYWORDS = ["掛け布団", "毛布", "敷きパッド", "枕", "ルームウェア", "パジャマ", "着る毛布", "ルームソックス"]
# What a result must be (by the category engine) to be shown, so a stray 福袋 or gadget never slips in.
FOCUS_CATEGORIES = {"着る毛布", "電気毛布", "ブランケット・ひざ掛け", "寝具", "衣類"}


def focus_accepts(item) -> bool:
    from .categories import classify
    m = classify(item.name)
    if not (m and m.category.key in FOCUS_CATEGORIES):
        return False
    if m.category.key == "衣類":      # only loungewear / sleepwear / warm socks, not leggings or sweaters
        return any(w in item.name for w in ("ルームウェア", "部屋着", "パジャマ", "ナイトウェア", "ルームソックス", "ルームシューズ", "ルームパンツ", "靴下", "ソックス", "もこもこ"))
    return True
