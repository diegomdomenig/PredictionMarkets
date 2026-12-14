"""Output folder for the copied nowcast scripts (paper replication), and the fixed data cutoff."""
from pathlib import Path

import pandas as pd

ONC = Path(__file__).resolve().parents[2] / "out" / "nc"
ONC.mkdir(parents=True, exist_ok=True)
# Factbase is appended to by a forward logger; everything in the paper uses posts created before this time.
FACTBASE_CUTOFF = pd.Timestamp("2026-12-13 12:00", tz="UTC")
