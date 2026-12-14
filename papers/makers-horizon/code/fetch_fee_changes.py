"""Fetch Kalshi's documented series fee changes once (one unauthenticated request) into data/raw/fee_changes.json.

    .venv/Scripts/python papers/makers-horizon/code/fetch_fee_changes.py

Endpoint: GET /series/fee_changes?show_historical=true (records start in September 2025). Not run by make_all.py,
which reads the stored file; rerun only to refresh it (later fee changes would then enter the fee history).
"""
from __future__ import annotations

import json
from pathlib import Path

from pmlab.kalshi import Kalshi

OUT = Path(__file__).resolve().parents[1] / "data" / "raw" / "fee_changes.json"


def main():
    k = Kalshi(rate=2, auth=False)
    r = k.get("/series/fee_changes", show_historical="true")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(r, indent=1), encoding="utf-8")
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
