"""One figure style for the report, matching the web tool's palette."""
from __future__ import annotations

import matplotlib as mpl
import matplotlib.pyplot as plt

from . import config as C

# Series colours validated (dataviz validate_palette.js, light surface #FBFAF6):
# lightness, chroma, CVD (dE 18.6) and contrast all PASS.
INK = "#1B1A17"        # text and neutral bars
DATA = "#0F6E99"       # observed data (petrol blue)
SIGNAL = "#C2410C"     # model / contrast series (vermilion)
SLATE = "#4A6670"      # secondary reference series
MUTED = "#6F6A60"
RULE = "#D8D2C4"
PAPER = "#FBFAF6"


def apply_style() -> None:
    mpl.rcParams.update({
        "figure.facecolor": PAPER, "axes.facecolor": PAPER,
        "savefig.facecolor": PAPER, "figure.dpi": 110, "savefig.dpi": 200,
        "font.family": "serif",
        "font.serif": ["Source Serif 4", "Source Serif Pro", "Georgia",
                       "DejaVu Serif"],
        "font.size": 10, "axes.titlesize": 11, "axes.titleweight": "bold",
        "axes.titlelocation": "left", "axes.labelcolor": INK,
        "axes.edgecolor": MUTED, "axes.linewidth": 0.8,
        "axes.spines.top": False, "axes.spines.right": False,
        "axes.grid": True, "grid.color": RULE, "grid.linewidth": 0.6,
        "xtick.color": MUTED, "ytick.color": MUTED,
        "lines.linewidth": 2.0, "legend.frameon": False,
        "axes.prop_cycle": mpl.cycler(color=[DATA, SIGNAL, SLATE]),
    })


def save(fig, name: str) -> None:
    C.FIGURES.mkdir(parents=True, exist_ok=True)
    fig.tight_layout()
    fig.savefig(C.FIGURES / f"{name}.png", bbox_inches="tight")
    fig.savefig(C.FIGURES / f"{name}.svg", bbox_inches="tight")
    plt.show()
