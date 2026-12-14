"""Regenerate every intermediate file, table and figure of the paper, in order, from local data only.

    .venv/Scripts/python papers/public-settlement/code/make_all.py            # everything (~1-2 h on a laptop)
    .venv/Scripts/python papers/public-settlement/code/make_all.py --paper    # only the table/figure scripts
    .venv/Scripts/python papers/public-settlement/code/make_all.py --compile  # also run tectonic on paper.tex

Run from the repository root. No step touches the network: the download sub-commands of the copied pipeline
(gas_backtest.py candles, rt_calibration.py meta/prices, carbonarc_analysis.py prices, carbonarc_logger.py without
--parse) are never called. Each step's stdout/stderr goes to papers/public-settlement/out/<log>.log. Steps run one at a
time (one heavy process, memory well under 4 GB).
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
import time
from pathlib import Path

CODE = Path(__file__).resolve().parent
PAPER = CODE.parent
ROOT = PAPER.parents[1]
OUT = PAPER / "out"
PY = str(ROOT / ".venv" / "Scripts" / "python.exe") if os.name == "nt" else sys.executable

WX = CODE / "wx"
NC = CODE / "nc"
CITIES6 = ["KXHIGHNY", "KXHIGHCHI", "KXHIGHMIA", "KXHIGHLAX", "KXHIGHAUS", "KXHIGHDEN"]

# (log name, script, args, working directory)
PIPELINE = [
    # --- weather: models (fitted on 2025 only) and market comparisons
    ("wx_basis", WX / "basis.py", [], ROOT),
    ("wx_nbm_model", WX / "nbm_model.py", [], ROOT),
    ("wx_intraday", WX / "intraday.py", [], ROOT),
    ("wx_intraday_param", WX / "intraday.py", ["param"], ROOT),
    ("wx_compare_all", WX / "compare_market.py", ["--all-hours"], ROOT),
    ("wx_compare_pre", WX / "compare_market.py", [], ROOT),
    ("wx_maker", WX / "maker_sim.py", ["--series", *CITIES6, "--tag", "live6"], ROOT),
    ("wx_maker_model", WX / "maker_sim.py", ["--series", *CITIES6, "--tag", "live6", "--use-model"], ROOT),
    ("wx_maker_fair", WX / "maker_sim.py", ["--series", *CITIES6, "--tag", "live6", "--fair"], ROOT),
    ("wx_update_lag", WX / "update_lag.py", [], ROOT),
    ("wx_cli_partial", WX / "cli_partial_event.py", [], ROOT),
    ("wx_basis_market", WX / "basis_market.py", [], ROOT),
    ("wx_basis_rev", WX / "basis_market.py", ["reverse"], ROOT),
    ("wx_late_explore", WX / "late_calib.py", ["--series", "KXHIGHNY", "KXHIGHCHI", "KXHIGHMIA", "KXHIGHLAX",
                                               "--tag", "explore"], ROOT),
    ("wx_late_holdout", WX / "late_calib.py", ["--series", "KXHIGHAUS", "KXHIGHDEN", "--tag", "holdout"], ROOT),
    # --- counts, indices, KPIs (cwd = code/nc so the local imports resolve)
    ("nc_ts_weekly", NC / "kalshi_counts.py", ["--series", "KXTRUTHSOCIAL", "--rebuild"], NC),
    ("nc_ts_weekly_lag60", NC / "kalshi_counts.py", ["--series", "KXTRUTHSOCIAL", "--rebuild", "--lag-min", "60"], NC),
    ("nc_ts_daily", NC / "kalshi_counts.py", ["--series", "KXTRUTHSOCIALD", "--rebuild"], NC),
    ("nc_poly_trump", NC / "count_backtest.py", ["--who", "trump", "--rebuild"], NC),
    ("nc_poly_elon", NC / "count_backtest.py", ["--who", "elon", "--rebuild"], NC),
    ("nc_eo", NC / "eo_backtest.py", [], NC),
    ("nc_gas", NC / "gas_backtest.py", ["report"], NC),
    ("nc_rt", NC / "rt_calibration.py", ["report"], NC),
    ("nc_carbonarc_parse", NC / "carbonarc_logger.py", ["--parse"], NC),
    ("nc_carbonarc_map", NC / "carbonarc_analysis.py", ["map"], NC),
    ("nc_carbonarc", NC / "carbonarc_analysis.py", ["report"], NC),
    ("nc_carbonarc_xfit", NC / "carbonarc_analysis.py", ["report", "--xfit"], NC),
    ("mentions_pilot", CODE / "mentions_pilot.py", [], ROOT),
]
# --- paper tables and figures (fast; read only the files written above)
PAPER_STEPS = [
    ("wx_forensics", CODE / "wx_forensics.py", [], ROOT),
    ("wx_market", CODE / "wx_market.py", [], ROOT),
    ("wx_micro", CODE / "wx_micro.py", [], ROOT),
    ("ts_analysis", CODE / "ts_analysis.py", [], ROOT),
    ("rt_analysis", CODE / "rt_analysis.py", [], ROOT),
    ("nowcast_misc", CODE / "nowcast_misc.py", [], ROOT),
    ("cross_family", CODE / "cross_family.py", [], ROOT),
    ("primary_tests", CODE / "primary_tests.py", [], ROOT),   # needs out/ev_*.csv from the scripts above
    ("samples", CODE / "samples.py", [], ROOT),
]

# the lag-60 Truth Social run overwrites nothing the main run needs: kalshi_counts writes bt_<series>[_lag60].parquet


def run(log: str, script: Path, args: list[str], cwd: Path):
    t = time.time()
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONWARNINGS="ignore")
    with open(OUT / f"{log}.log", "w", encoding="utf-8") as fh:
        r = subprocess.run([PY, "-W", "ignore", str(script), *args], cwd=cwd, stdout=fh, stderr=subprocess.STDOUT, env=env)
    print(f"{'ok ' if r.returncode == 0 else 'FAIL'} {log:22s} {time.time() - t:7.1f}s", flush=True)
    if r.returncode:
        sys.exit(f"step {log} failed; see out/{log}.log")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--paper", action="store_true", help="only the table/figure scripts")
    ap.add_argument("--compile", action="store_true", help="compile paper.tex with tectonic at the end")
    a = ap.parse_args()
    (OUT / "wx").mkdir(parents=True, exist_ok=True)
    (OUT / "nc" / "carbonarc").mkdir(parents=True, exist_ok=True)
    for step in ([] if a.paper else PIPELINE) + PAPER_STEPS:
        run(*step)
    if a.compile:
        tect = ROOT / "tools" / "tectonic" / "tectonic.exe"
        subprocess.run([str(tect), "-X", "compile", str(PAPER / "paper.tex")], cwd=ROOT, check=True)


if __name__ == "__main__":
    main()
