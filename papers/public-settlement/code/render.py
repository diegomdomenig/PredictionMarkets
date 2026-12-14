"""Render PDF pages (paper or figures) to PNG for visual checks: render.py file.pdf [page ...] (scratch output)."""
import sys
from pathlib import Path

import fitz

f = Path(sys.argv[1])
out = Path(sys.argv[2]) if len(sys.argv) > 2 and not sys.argv[2].isdigit() else Path.cwd()
pages = [int(a) for a in sys.argv[2:] if a.isdigit()]
doc = fitz.open(f)
for i in (pages or range(len(doc))):
    pix = doc[i - 1 if pages else i].get_pixmap(dpi=110 if pages else 160)
    p = out / f"{f.stem}_p{(i if pages else i + 1)}.png"
    pix.save(p)
    print(p)
