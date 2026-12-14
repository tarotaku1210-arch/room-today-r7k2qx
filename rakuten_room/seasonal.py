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
