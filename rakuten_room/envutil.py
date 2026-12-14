"""Reading settings from the environment / a .env file (stdlib only)."""
from __future__ import annotations

import os


def load_dotenv(path: str = ".env") -> None:
    """Loads KEY=VALUE lines into os.environ without overriding existing values."""
    if not os.path.exists(path):
        return
    with open(path, encoding="utf-8-sig") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, value = line.partition("=")
            value = value.strip().strip("\"'")
            if value:
                os.environ.setdefault(key.strip(), value)


def env(*names: str) -> str:
    """First non-empty value among the given variable names."""
    for name in names:
        value = os.environ.get(name, "").strip().strip("\"'\u201c\u201d").strip()  # pasted values often carry quotes/spaces
        if value:
            return value
    return ""


def referer() -> str:
    """RAKUTEN_REFERER, or built from RAKUTEN_ALLOWED_SITE (the registered site)."""
    value = env("RAKUTEN_REFERER")
    if value:
        return value
    site = env("RAKUTEN_ALLOWED_SITE").strip().rstrip("/")
    if not site:
        return ""
    return site if "://" in site else f"https://{site}/"
