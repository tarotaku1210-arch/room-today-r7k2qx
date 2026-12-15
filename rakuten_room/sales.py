"""Rakuten sale periods, read from a small text file that the user edits (all times are JST).

One sale per line:   sale name, start, end [, short name used in the sentence]
Dates:               2026-12-04 20:00   (a date alone means 00:00 for the start and 23:59 for the end)
Lines starting with # and empty lines are ignored. Nothing is guessed: with no lines, there is no sale.
"""
from __future__ import annotations

import dataclasses
import datetime as dt
import re
import unicodedata
from typing import Optional

JST = dt.timezone(dt.timedelta(hours=9))
_WHEN = re.compile(r"^(\d{4})[-/](\d{1,2})[-/](\d{1,2})(?:[ T]+(\d{1,2}):(\d{2}))?$")


@dataclasses.dataclass
class Sale:
    name: str
    label: str            # the short name used inside the one-line sentence
    start: dt.datetime
    end: dt.datetime

    @property
    def show_from(self) -> dt.datetime:
        """The sale line appears from the morning update (06:00 JST) of the day before the start date."""
        day_before = self.start.astimezone(JST).date() - dt.timedelta(days=1)
        return dt.datetime(day_before.year, day_before.month, day_before.day, 6, 0, tzinfo=JST)

    def to_json(self) -> dict:
        return {"name": self.name, "label": self.label, "start": self.start.isoformat(),
                "show_from": self.show_from.isoformat(), "end": self.end.isoformat()}


def parse_when(text: str, *, end: bool = False) -> dt.datetime:
    m = _WHEN.match(text.strip())
    if not m:
        raise ValueError(f"「{text}」は日時として読めません（例: 2026-12-04 20:00）")
    year, month, day = int(m.group(1)), int(m.group(2)), int(m.group(3))
    if m.group(4) is None:
        hour, minute = (23, 59) if end else (0, 0)
    else:
        hour, minute = int(m.group(4)), int(m.group(5))
    try:
        return dt.datetime(year, month, day, hour, minute, tzinfo=JST)
    except ValueError as e:
        raise ValueError(f"「{text}」は存在しない日時です") from e


def parse_sales(text: str) -> tuple[list[Sale], list[str]]:
    """Returns (sales, problems). A bad line is reported and skipped; it never stops the build."""
    sales: list[Sale] = []
    problems: list[str] = []
    for number, raw in enumerate(text.splitlines(), 1):
        line = unicodedata.normalize("NFKC", raw).strip()   # full-width digits / colons / commas are fine
        if not line or line.startswith("#"):
            continue
        parts = [p.strip() for p in re.split(r"[,、]", line)]
        if len(parts) < 3 or not parts[0]:
            problems.append(f"{number}行目: 「セール名, 開始, 終了」の3つをカンマで区切って書いてください")
            continue
        try:
            start, end = parse_when(parts[1]), parse_when(parts[2], end=True)
        except ValueError as e:
            problems.append(f"{number}行目: {e}")
            continue
        if end <= start:
            problems.append(f"{number}行目: 終了が開始より前になっています")
            continue
        label = parts[3] if len(parts) > 3 and parts[3] else parts[0]
        sales.append(Sale(name=parts[0], label=label, start=start, end=end))
    return sales, problems


def load_sales(path: str) -> tuple[list[Sale], list[str]]:
    try:
        with open(path, encoding="utf-8-sig") as f:
            return parse_sales(f.read())
    except OSError:
        return [], []


def relevant(sales: list[Sale], now: Optional[dt.datetime] = None, horizon_hours: int = 36) -> list[Sale]:
    """Sales that are shown now or will be shown within the horizon (the page decides again when it is
    opened). The 36 hours leave room for a morning update that GitHub starts late."""
    now = now or dt.datetime.now(JST)
    limit = now + dt.timedelta(hours=horizon_hours)
    return [s for s in sales if s.end > now and s.show_from < limit]
