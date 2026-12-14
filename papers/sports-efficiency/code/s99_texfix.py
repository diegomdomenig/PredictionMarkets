"""Typographic clean-up of the generated tables: true minus signs, en-dash price bands.
Idempotent; run last."""
from __future__ import annotations

import re

from common import TABLES


def fix(s: str) -> str:
    s = re.sub(r"\b0?1-20\\textcent", r"1--20\\textcent", s)
    s = re.sub(r"\b(\d{2})-(\d{2})\\textcent", r"\1--\2\\textcent", s)
    # minus signs in numbers (not inside \cmidrule{2-3} or en dashes like 1--24)
    s = re.sub(r"(?<![\w{$\d.])-0\.0(?![\d])", "0.0", s)  # no negative zero
    s = re.sub(r"\\textminus\{\}0\.0(?![\d])", "0.0", s)
    s = re.sub(r"(?<![\w\-{$])-(?=\d)", r"\\textminus{}", s)
    return s


def main():
    for f in TABLES.glob("tab_*.tex"):
        f.write_text(fix(f.read_text()))


if __name__ == "__main__":
    main()
