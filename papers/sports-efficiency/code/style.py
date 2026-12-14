"""One figure style for the whole paper: serif text, thin lines, colour-blind-safe palette (validated with the
dataviz skill's validator: all-pairs CVD dE >= 11, normal-vision dE >= 20), distinguishable in grayscale through
markers and line styles."""
from __future__ import annotations

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

BLUE, ORANGE, TEAL, GREY, INK = "#1b5fa8", "#e0612a", "#009a7c", "#6b6b6b", "#1a1a1a"
PALETTE = [BLUE, ORANGE, TEAL]
MARKERS = ["o", "s", "^", "D"]
LINES = ["-", "--", ":", "-."]
TEXT_W = 6.5  # inches (1in margins on US letter)


def setup():
    plt.rcParams.update({
        "font.family": "serif",
        "font.serif": ["Times New Roman", "Times", "DejaVu Serif"],
        "mathtext.fontset": "stix",
        "font.size": 9, "axes.labelsize": 9, "axes.titlesize": 9, "legend.fontsize": 8,
        "xtick.labelsize": 8, "ytick.labelsize": 8,
        "axes.linewidth": 0.6, "xtick.major.width": 0.6, "ytick.major.width": 0.6,
        "xtick.major.size": 3, "ytick.major.size": 3,
        "axes.spines.top": False, "axes.spines.right": False,
        "axes.edgecolor": INK, "axes.labelcolor": INK, "xtick.color": INK, "ytick.color": INK, "text.color": INK,
        "lines.linewidth": 1.2, "lines.markersize": 4,
        "legend.frameon": False, "legend.handlelength": 2.2,
        "axes.grid": False,
        "savefig.bbox": "tight", "savefig.pad_inches": 0.02,
        "pdf.fonttype": 42,
        "errorbar.capsize": 0,
    })


def hline(ax, y=0.0):
    ax.axhline(y, color=GREY, lw=0.6, zorder=0)


def panel_label(ax, s):
    ax.text(-0.02, 1.04, s, transform=ax.transAxes, fontsize=9, fontweight="bold", ha="right", va="bottom")
