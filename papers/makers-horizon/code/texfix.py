"""Typographic pass over generated LaTeX fragments: proper minus signs and en-dashes in numeric ranges.
Run by make_all.py after the analysis scripts (idempotent)."""
from __future__ import annotations

import re

from common import TAB


def fix(s: str, ranges: bool) -> str:
    s = re.sub(r"(?<![\w\\-])-(?=\d)", r"\\textminus{}", s)
    if ranges:
        s = re.sub(r"(?<=\d)-(?=\d)", "--", s)
        s = re.sub(r"(?<=[a-z<])-(?=\d)", "--", s)    # e.g. 1d-1w, 1w-1m
        s = re.sub(r"(?<=\d[hdwm])-(?=\d)", "--", s)
    return s


def main():
    for f in TAB.glob("*.tex"):
        s = f.read_text(encoding="utf-8")
        f.write_text(fix(s, ranges=f.name.startswith("tab_")), encoding="utf-8")


if __name__ == "__main__":
    main()
