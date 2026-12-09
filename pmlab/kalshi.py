"""Kalshi REST client (public market data + optional signed requests).

Data older than the rolling cutoff (GET /historical/cutoff) lives under /historical/*.
"""
from __future__ import annotations

import base64
import os
import time
from datetime import datetime, timezone
from typing import Iterator

import requests
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ed25519, padding
from dotenv import load_dotenv

from . import ROOT, SECRETS
from .http import RateLimiter, get_json, load_private_key

BASE = "https://external-api.kalshi.com"
API = BASE + "/trade-api/v2"
MAX_CANDLES = 5000


def iso_to_ts(s: str) -> int:
    return int(datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp())


class Kalshi:
    def __init__(self, rate: float = 12.0, auth: bool = False):
        # Basic tier: 200 read tokens/s at 10 tokens/request = 20 req/s. Stay below.
        self.s = requests.Session()
        self.limiter = RateLimiter(rate)
        self.key_id = self.pk = None
        if auth:
            load_dotenv(ROOT / ".env")
            self.key_id = os.getenv("KALSHI_API_KEY_ID")
            self.pk = load_private_key(SECRETS / "kalshi_private_key.pem")

    # ---------------------------------------------------------- auth
    def sign_headers(self, method: str, path: str) -> dict:
        ts = str(int(time.time() * 1000))
        msg = (ts + method.upper() + path.split("?")[0]).encode()
        if isinstance(self.pk, ed25519.Ed25519PrivateKey):
            sig = self.pk.sign(msg)
        else:
            sig = self.pk.sign(msg, padding.PSS(mgf=padding.MGF1(hashes.SHA256()),
                                                salt_length=padding.PSS.DIGEST_LENGTH), hashes.SHA256())
        return {"KALSHI-ACCESS-KEY": self.key_id, "KALSHI-ACCESS-TIMESTAMP": ts,
                "KALSHI-ACCESS-SIGNATURE": base64.b64encode(sig).decode()}

    # ---------------------------------------------------------- core
    def get(self, path: str, **params):
        params = {k: v for k, v in params.items() if v is not None}
        hf = (lambda: self.sign_headers("GET", "/trade-api/v2" + path)) if self.pk else None
        return get_json(self.s, API + path, self.limiter, params=params, headers_fn=hf)

    def paginate(self, path: str, key: str, **params) -> Iterator[dict]:
        cursor = None
        while True:
            j = self.get(path, cursor=cursor, **params)
            if not j:
                return
            items = j.get(key) or []
            yield from items
            cursor = j.get("cursor")
            if not cursor or not items:
                return

    # ---------------------------------------------------------- endpoints
    def cutoff(self) -> dict:
        return self.get("/historical/cutoff")

    def sports_series(self) -> list[dict]:
        return self.get("/series", category="Sports")["series"]

    def markets(self, series: str, historical: bool, **params) -> Iterator[dict]:
        path = "/historical/markets" if historical else "/markets"
        yield from self.paginate(path, "markets", series_ticker=series, limit=1000, **params)

    def trades(self, ticker: str, historical: bool) -> Iterator[dict]:
        path = "/historical/trades" if historical else "/markets/trades"
        yield from self.paginate(path, "trades", ticker=ticker, limit=1000)

    def candles(self, series: str, ticker: str, start_ts: int, end_ts: int,
                historical: bool, period: int = 1) -> list[dict]:
        path = (f"/historical/markets/{ticker}/candlesticks" if historical
                else f"/series/{series}/markets/{ticker}/candlesticks")
        out, step = [], MAX_CANDLES * 60 * period - 60
        t = start_ts
        while t < end_ts:
            j = self.get(path, start_ts=t, end_ts=min(end_ts, t + step), period_interval=period)
            out.extend((j or {}).get("candlesticks") or [])
            t += step
        return out
