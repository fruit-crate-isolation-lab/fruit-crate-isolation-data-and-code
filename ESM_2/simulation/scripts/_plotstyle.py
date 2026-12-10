"""Shared matplotlib styling for the result figures (300 dpi PNG)."""
from __future__ import annotations

from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

AUTHOR = ""
DISCLAIMER = "Output of the simulation package (final study settings)."

SURFACE = "#ffffff"
INK = "#0b0b0b"
INK_2 = "#52514e"
MUTED = "#898781"
GRID = "#e1e0d9"
AXIS = "#c3c2b7"
SHADE = "#efeee9"

# Fixed categorical order (validated: adjacent CVD dE >= 9.1, normal-vision >= 19.6).
CASE_COLORS = {"A": "#2a78d6", "B": "#eb6834", "C": "#1baf7a", "D": "#eda100", "E": "#e87ba4"}
CASE_LABELS = {"A": "A rigid", "B": "B passive", "C": "C skyhook",
               "D": "D adaptive", "E": "E fragility-aware"}
SERIES = ["#2a78d6", "#eb6834", "#1baf7a"]


def apply() -> None:
    plt.rcParams.update({
        "figure.facecolor": SURFACE, "axes.facecolor": SURFACE,
        "savefig.facecolor": SURFACE, "font.family": "sans-serif",
        "font.sans-serif": ["DejaVu Sans", "Arial", "Helvetica"],
        "font.size": 8.5, "axes.titlesize": 9, "axes.labelsize": 8.5,
        "axes.labelcolor": INK_2, "axes.titlecolor": INK, "text.color": INK,
        "xtick.color": MUTED, "ytick.color": MUTED, "xtick.labelcolor": INK_2,
        "ytick.labelcolor": INK_2, "xtick.labelsize": 7.5, "ytick.labelsize": 7.5,
        "axes.edgecolor": AXIS, "axes.linewidth": 0.6,
        "axes.spines.top": False, "axes.spines.right": False,
        "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.5,
        "grid.linestyle": "-", "axes.axisbelow": True,
        "lines.linewidth": 1.0, "lines.solid_capstyle": "round",
        "lines.solid_joinstyle": "round",
        "legend.frameon": False, "legend.fontsize": 7.5,
        "xtick.major.width": 0.6, "ytick.major.width": 0.6,
        "xtick.major.size": 3, "ytick.major.size": 3,
    })


def save(fig: Any, path: Path, title: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=300, bbox_inches="tight",
                metadata={"Title": title, "Description": DISCLAIMER})
    plt.close(fig)
