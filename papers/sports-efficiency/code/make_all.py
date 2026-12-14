"""Regenerate every table and figure of the paper from the data on disk, in order.

    cd papers/sports-efficiency/code && ../../../.venv/Scripts/python make_all.py [--from s10]

Heavy steps (DuckDB scans of the trade tape and candles) run one at a time with a 3 GB memory limit:
s02 (~1 min), s03 (~1 min), s04 (~10 min), s05 (~2 min), s06 (~4 min), s07 (<1 min). The analysis steps are
light except the bootstraps in s11 (~6 min) and s13 (~3 min). Total about 35 minutes.
"""
from __future__ import annotations

import subprocess
import sys
import time
from pathlib import Path

STEPS = ["s01_sample", "s02_trades", "s03_snapshots", "s04_decomp", "s05_inplay", "s06_jumps", "s07_maker",
         "s08_models", "s09_cross_venue", "s10_returns", "s11_calibration", "s12_decomp_results",
         "s13_inplay_results", "s14_jumps_results", "s15_maker_results", "s16_covariates", "s17_facts", "s18_appendix_tables", "s19_revision", "s99_texfix"]


def main():
    here = Path(__file__).resolve().parent
    start = sys.argv[sys.argv.index("--from") + 1] if "--from" in sys.argv else STEPS[0]
    for s in STEPS[STEPS.index(next(x for x in STEPS if x.startswith(start))):]:
        t = time.time()
        print(f"== {s}", flush=True)
        subprocess.run([sys.executable, str(here / f"{s}.py")], cwd=here, check=True)
        print(f"   done in {time.time() - t:.0f} s", flush=True)


if __name__ == "__main__":
    main()
