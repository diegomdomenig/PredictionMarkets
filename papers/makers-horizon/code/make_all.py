"""Regenerate every table, figure and number macro of the paper, then compile the PDF.

    .venv/Scripts/python papers/makers-horizon/code/make_all.py            # analysis + compile
    .venv/Scripts/python papers/makers-horizon/code/make_all.py --no-tex   # analysis only

Prerequisites (raw data, not redistributed):
  data/structure/{universe,sample,ladders}.parquet, candles60/, trades/, trades_meta.csv, series.parquet,
  lip/history.parquet          -- models/structure/{universe,sample,fetch,lip_history}.py
  papers/makers-horizon/data/  -- code/topup.py draw && code/topup.py fetch   (2024-25 top-up)
  papers/makers-horizon/data/raw/fee_changes.json -- code/fetch_fee_changes.py (fee history, one request)
  data/kalshi/{markets,trades,games.parquet} -- sports archive (scripts/kalshi_backfill.py), for s6_sports.py
Steps run one at a time (memory < ~3 GB each).
"""
from __future__ import annotations

import subprocess
import sys
import time
from pathlib import Path

CODE = Path(__file__).resolve().parent
PAPER = CODE.parent
ROOT = PAPER.parents[1]
PY = sys.executable
STEPS = ["s1_data_closetime.py", "s2_calibration.py", "s3_taker_carry.py", "s4_population.py", "s5_simulation.py",
         "s6_sports.py", "s7_other.py", "texfix.py"]


def main():
    for st in STEPS:
        t0 = time.time()
        print(f"== {st}", flush=True)
        log = PAPER / "data" / f"{st[:-3]}.log"
        with open(log, "w") as fh:
            r = subprocess.run([PY, str(CODE / st)], cwd=CODE, stdout=fh, stderr=subprocess.STDOUT)
        if r.returncode:
            sys.exit(f"{st} failed, see {log}")
        print(f"   ok ({time.time() - t0:.0f}s, log {log.name})", flush=True)
    if "--no-tex" not in sys.argv:
        tec = ROOT / "tools" / "tectonic" / "tectonic.exe"
        subprocess.run([str(tec), "-X", "compile", "paper.tex"], cwd=PAPER, check=True)


if __name__ == "__main__":
    main()
