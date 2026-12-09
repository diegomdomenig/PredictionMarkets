"""Shared HTTP helpers: rate limiting, retries, key loading."""
from __future__ import annotations

import base64
import logging
import threading
import time
from pathlib import Path

import requests
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ed25519

log = logging.getLogger(__name__)


class RateLimiter:
    """Simple thread-safe limiter: at most `rate` calls per second."""

    def __init__(self, rate: float):
        self.interval = 1.0 / rate
        self._next = 0.0
        self._lock = threading.Lock()

    def wait(self) -> None:
        with self._lock:
            now = time.monotonic()
            if self._next > now:
                time.sleep(self._next - now)
                now = self._next
            self._next = now + self.interval


def get_json(session: requests.Session, url: str, limiter: RateLimiter, params=None,
             headers_fn=None, max_retries: int = 8, timeout: float = 30):
    """GET with rate limiting and exponential backoff on 429/5xx/network errors.

    Returns parsed JSON, or None on 404.
    """
    for attempt in range(max_retries):
        limiter.wait()
        try:
            headers = headers_fn() if headers_fn else None
            r = session.get(url, params=params, headers=headers, timeout=timeout)
        except requests.RequestException as e:
            wait = min(60, 2 ** attempt)
            log.warning("network error %s on %s; retry in %ss", e, url, wait)
            time.sleep(wait)
            continue
        if r.status_code == 404:
            return None
        if r.status_code == 429 or r.status_code >= 500:
            wait = float(r.headers.get("Retry-After") or min(60, 2 ** attempt))
            log.warning("HTTP %s on %s; retry in %ss", r.status_code, url, wait)
            time.sleep(wait)
            continue
        if r.status_code >= 400:
            raise requests.HTTPError(f"HTTP {r.status_code} {url} params={params}: {r.text[:300]}")
        return r.json()
    raise RuntimeError(f"giving up on {url} params={params}")


def load_private_key(path: Path):
    """Load a PEM, a bare base64 PKCS#8 DER body, or a base64 raw 32-byte Ed25519 seed."""
    raw = path.read_bytes().strip()
    if b"BEGIN" in raw:
        return serialization.load_pem_private_key(raw, None)
    if len(raw) % 4:
        raise ValueError(f"{path.name}: base64 body has {len(raw)} chars - looks truncated")
    der = base64.b64decode(raw)
    if len(der) == 32:
        return ed25519.Ed25519PrivateKey.from_private_bytes(der)
    return serialization.load_der_private_key(der, None)
