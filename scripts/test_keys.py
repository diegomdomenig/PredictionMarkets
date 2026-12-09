"""Smoke-test API credentials for Novig and Kalshi without printing secret values."""
import base64
import hashlib
import json
import os
import time
from pathlib import Path

import requests
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ed25519
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")

NOVIG_HOSTS = {"paper": "https://api.paper.novig.com", "production": "https://api.novig.com"}
KALSHI_HOSTS = [
    "https://api.elections.kalshi.com/trade-api/v2",
    "https://external-api.kalshi.com/trade-api/v2",
]


def short(resp: requests.Response, n: int = 300) -> str:
    return f"HTTP {resp.status_code}: {resp.text[:n]!r}"


# ---------------------------------------------------------------- shared
def load_private_key(path: Path):
    """Load a PEM, or a bare base64 PKCS#8 DER body, or a base64 raw 32-byte Ed25519 seed."""
    raw = path.read_bytes().strip()
    if b"BEGIN" in raw:
        return serialization.load_pem_private_key(raw, None), "PEM"
    if len(raw) % 4:
        raise ValueError(f"base64 body has {len(raw)} chars (not a multiple of 4) - looks truncated")
    der = base64.b64decode(raw)
    if len(der) == 32:
        return ed25519.Ed25519PrivateKey.from_private_bytes(der), "raw 32-byte Ed25519 seed (base64)"
    return serialization.load_der_private_key(der, None), f"PKCS#8 DER (base64, {len(der)} bytes)"


load_novig_key = load_private_key


def kalshi_headers(key_id, pk, method, path):
    """Kalshi signs timestamp + METHOD + path (no query). Ed25519 signs directly; RSA uses PSS/SHA-256."""
    ts = str(int(time.time() * 1000))
    msg = (ts + method.upper() + path.split("?")[0]).encode()
    if isinstance(pk, ed25519.Ed25519PrivateKey):
        sig = pk.sign(msg)
    else:
        from cryptography.hazmat.primitives import hashes
        from cryptography.hazmat.primitives.asymmetric import padding
        sig = pk.sign(msg, padding.PSS(mgf=padding.MGF1(hashes.SHA256()),
                                       salt_length=padding.PSS.DIGEST_LENGTH), hashes.SHA256())
    return {"KALSHI-ACCESS-KEY": key_id, "KALSHI-ACCESS-TIMESTAMP": ts,
            "KALSHI-ACCESS-SIGNATURE": base64.b64encode(sig).decode()}


# ---------------------------------------------------------------- Novig


def novig_call(host, key_id, key, method, path, query="", body=None):
    data = b"" if body is None else json.dumps(body, separators=(",", ":")).encode()
    ts = str(int(time.time() * 1000))
    canon = "\n".join(["NOVIG-V3", ts, method, path, query, hashlib.sha256(data).hexdigest()]).encode()
    if isinstance(key, ed25519.Ed25519PrivateKey):
        sig = key.sign(canon)
    else:  # P-256
        from cryptography.hazmat.primitives import hashes
        from cryptography.hazmat.primitives.asymmetric import ec
        sig = key.sign(canon, ec.ECDSA(hashes.SHA256()))
    headers = {"Novig-Key-Id": key_id, "Novig-Timestamp": ts,
               "Novig-Signature": base64.b64encode(sig).decode()}
    if data:
        headers["Content-Type"] = "application/json"
    url = host + path + (f"?{query}" if query else "")
    return requests.request(method, url, data=data or None, headers=headers, timeout=20)


def test_novig():
    print("=== NOVIG ===")
    key_id = os.getenv("NOVIG_API_KEY_ID")
    key_path = ROOT / "secrets" / "novig_private_key.pem"
    if not key_id or not key_path.exists():
        print("missing key id or private key file"); return
    try:
        key, fmt = load_novig_key(key_path)
        print(f"private key loaded: {type(key).__name__} ({fmt})")
    except Exception as e:  # noqa: BLE001
        print(f"could not parse private key: {type(e).__name__}: {e}"); return

    for env, host in NOVIG_HOSTS.items():
        try:
            r = novig_call(host, key_id, key, "POST", "/v3/echo", body={"hello": "world"})
            print(f"[{env}] POST /v3/echo -> {short(r)}")
        except Exception as e:  # noqa: BLE001
            print(f"[{env}] echo error: {e}")

    r = novig_call(NOVIG_HOSTS["paper"], key_id, key, "GET", "/v3/catalog/markets", "limit=3")
    print(f"[paper] GET /v3/catalog/markets (signed) -> HTTP {r.status_code}")
    if r.ok:
        for m in r.json().get("items", [])[:3]:
            print("   ", m.get("description"), "|", m.get("marketType"), "|", m.get("status"))

    # Public, unauthenticated production data
    r = requests.get(NOVIG_HOSTS["production"] + "/v3/public/catalog/markets", params={"limit": 3}, timeout=20)
    print(f"[production] GET /v3/public/catalog/markets (no auth) -> HTTP {r.status_code}")
    if r.ok:
        items = r.json().get("items", [])
        for m in items[:3]:
            print("   ", m.get("description"), "|", m.get("marketType"), "| vol", m.get("volume"))
        if items:
            mid = items[0]["marketId"]
            t = requests.get(f"{NOVIG_HOSTS['production']}/v3/public/catalog/markets/{mid}/trades",
                             params={"limit": 3}, timeout=20)
            print(f"[production] public trades for one market -> {short(t, 200)}")
    else:
        print("   ", short(r))


# ---------------------------------------------------------------- Kalshi
def test_kalshi():
    print("\n=== KALSHI ===")
    key_id = os.getenv("KALSHI_API_KEY_ID") or os.getenv("KALSHI_API_KEY")
    print(f"key id present: {bool(key_id)}")
    key_path = ROOT / "secrets" / "kalshi_private_key.pem"
    for host in KALSHI_HOSTS:
        try:
            r = requests.get(host + "/markets", params={"limit": 1}, timeout=20)
            print(f"public GET {host}/markets -> HTTP {r.status_code}")
        except Exception as e:  # noqa: BLE001
            print(f"public GET {host} error: {e}")
    if not key_path.exists():
        print("no Kalshi private key file -> cannot test authenticated endpoints")
        return
    try:
        pk, fmt = load_private_key(key_path)
        print(f"private key loaded: {type(pk).__name__} ({fmt})")
    except Exception as e:  # noqa: BLE001
        print(f"could not parse Kalshi private key: {type(e).__name__}: {e}")
        return
    path = "/trade-api/v2/portfolio/balance"
    r = requests.get("https://external-api.kalshi.com" + path, headers=kalshi_headers(key_id, pk, "GET", path), timeout=20)
    print(f"authenticated GET /portfolio/balance -> HTTP {r.status_code}"
          + ("" if r.ok else f" {r.text[:200]!r}"))


if __name__ == "__main__":
    test_novig()
    test_kalshi()
