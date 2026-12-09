"""Polymarket (international) public read APIs: Gamma (metadata) and Data API v2 (price history)."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Iterator

import requests

from .http import RateLimiter, get_json

GAMMA = "https://gamma-api.polymarket.com"
DATA_API = "https://data-api.polymarket.com"
SPORTS_TAG_ID = 1
MAX_OFFSET = 4900  # Gamma rejects offset >= ~5000 (use narrower windows instead)


def _iso(d: datetime) -> str:
    return d.strftime("%Y-%m-%dT%H:%M:%SZ")


class Polymarket:
    def __init__(self, rate: float = 15.0):
        self.s = requests.Session()
        self.limiter = RateLimiter(rate)

    def _get(self, url, **params):
        return get_json(self.s, url, self.limiter, params={k: v for k, v in params.items() if v is not None})

    def sports(self) -> list[dict]:
        return self._get(GAMMA + "/sports")

    def events_ending_between(self, lo: datetime, hi: datetime, tag_id: int = SPORTS_TAG_ID,
                              window: timedelta = timedelta(hours=12)) -> Iterator[dict]:
        """All events whose endDate is in [lo, hi), paged in time windows to stay under the offset cap."""
        t = lo
        while t < hi:
            t2 = min(hi, t + window)
            off = 0
            while True:
                j = self._get(GAMMA + "/events", tag_id=tag_id, end_date_min=_iso(t), end_date_max=_iso(t2),
                              limit=100, offset=off)
                if not isinstance(j, list) or not j:
                    break
                yield from j
                off += len(j)
                if off > MAX_OFFSET:
                    raise RuntimeError(f"window {t}..{t2} has >{MAX_OFFSET} events; shrink `window`")
            t = t2

    def price_history(self, token_id: str, start: int, end: int | None = None,
                      bucket_seconds: int = 60) -> list[dict]:
        """Points [{timestamp, price, resolution_seconds}], oldest first. Windows are capped at 15 days."""
        out, cursor = [], None
        while True:
            params = {"token_id": token_id, "start": start, "end": end, "bucket_seconds": bucket_seconds,
                      "cursor": cursor}
            j = self._get(DATA_API + "/v2/prices-history", **params) or {}
            out.extend(j.get("data") or [])
            cursor = (j.get("pagination") or {}).get("next_cursor")
            if not cursor:
                return out


def now_utc() -> datetime:
    return datetime.now(timezone.utc)
