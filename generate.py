"""Entry point of the daily job: builds site/index.html (today's picks, for the phone)."""
from rakuten_room.pages import main

if __name__ == "__main__":
    raise SystemExit(main())
