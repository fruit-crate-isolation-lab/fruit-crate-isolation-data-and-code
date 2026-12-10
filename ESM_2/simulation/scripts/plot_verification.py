"""Verification figures (Section 3.20, checks 3 and 6).

Writes results/verification_transmissibility.png (simulated vs analytical
|Zp/Zr| and |Zf/Zr| of the linearised model) and
results/verification_road_psd.png (Welch PSD of Class D realisations vs the
ISO 8608 target). Run from the ``simulation`` folder:

    python scripts/plot_verification.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(HERE))

import _plotstyle as ps                                       # noqa: E402
from fruitcrate.params import ISO8608_GD0, demo_config        # noqa: E402
from fruitcrate.road import iso8608_psd                       # noqa: E402
from fruitcrate.verify import check_road_psd, check_transmissibility  # noqa: E402

import matplotlib.pyplot as plt                               # noqa: E402

RESULTS = ROOT / "results"


def plot_transmissibility(path: Path) -> None:
    res = check_transmissibility()
    d = res.data
    ps.apply()
    fig, ax = plt.subplots(figsize=(6.2, 3.8))
    names = ("platform |Z$_p$/Z$_r$|", "fruit |Z$_f$/Z$_r$|")
    for o, (name, col) in enumerate(zip(names, ps.SERIES[:2])):
        ax.loglog(d["f_dense"], d["ana_dense"][o], color=col, lw=1.4,
                  label=f"{name}, analytical (python-control)")
        ax.loglog(d["freqs"], d["sim"][o], ls="none", marker="o", ms=5.5, mfc="white",
                  mec=col, mew=1.3, label=f"{name}, time-domain simulation")
    ax.axhline(1.0, color=ps.MUTED, lw=0.6)
    ax.set_xlim(d["f_dense"][0], d["f_dense"][-1])
    ax.set_xlabel("Frequency [Hz]")
    ax.set_ylabel("Displacement transmissibility [-]")
    ax.grid(True, which="minor", color=ps.GRID, lw=0.3)
    ax.legend(loc="lower left", handlelength=1.8)
    errs = (np.abs(d["sim"] - d["ana_pts"]) / d["ana_pts"] * 100.0).ravel()
    ax.set_title(f"Linearised 4-DOF model (contact disabled, fixed c$_s$ = {d['cs']:.0f} N s/m): "
                 f"max error {max(errs):.3f} %", loc="left", fontsize=8.5)
    fig.text(0.01, -0.02, ps.DISCLAIMER, fontsize=6.5, color=ps.INK_2, ha="left")
    fig.tight_layout()
    ps.save(fig, path, "Verification: linear transmissibility")
    print(f"Wrote {path}  [{'PASS' if res.passed else 'FAIL'}]")


def plot_road_psd(path: Path) -> None:
    res = check_road_psd()
    rp = demo_config().road
    ps.apply()
    fig, ax = plt.subplots(figsize=(6.2, 3.8))
    ax.axvspan(0.011, 2.83, color=ps.SHADE, lw=0, zorder=0)
    ax.text(0.0125, 0.03, "ISO 8608 classification band 0.011-2.83 cycles/m",
            transform=ax.get_xaxis_transform(), fontsize=6.5, color=ps.INK_2)
    for (L, dd), col in zip(sorted(res.data.items(), reverse=True), ps.SERIES[:2]):
        m = dd["n"] > 0
        ax.loglog(dd["n"][m], dd["P"][m], color=col, lw=0.9,
                  label=f"Welch PSD, {L:.0f} m realisation (median ratio {dd['median_ratio']:.3f})")
    n = np.logspace(np.log10(0.005), np.log10(12.0), 200)
    ax.loglog(n, iso8608_psd(n, rp.road_class, rp.n0, rp.w), color=ps.INK, lw=1.4,
              label=f"ISO 8608 Class {rp.road_class} target, G$_d$(n$_0$) = "
                    f"{ISO8608_GD0[rp.road_class]*1e6:.0f}e-6 m$^3$")
    ax.set_xlim(0.005, 12.0)
    ax.set_ylim(1e-9, 1e-1)
    ax.set_xlabel("Spatial frequency n [cycles/m]")
    ax.set_ylabel("Displacement PSD G$_d$(n) [m$^3$]")
    ax.grid(True, which="minor", color=ps.GRID, lw=0.3)
    ax.legend(loc="upper right", handlelength=1.8)
    ax.set_title("Road generator check (seed 7, events off, random phases)", loc="left",
                 fontsize=8.5)
    fig.text(0.01, -0.02, ps.DISCLAIMER, fontsize=6.5, color=ps.INK_2, ha="left")
    fig.tight_layout()
    ps.save(fig, path, "Verification: road PSD")
    print(f"Wrote {path}  [{'PASS' if res.passed else 'FAIL'}]")


def main() -> int:
    plot_transmissibility(RESULTS / "verification_transmissibility.png")
    plot_road_psd(RESULTS / "verification_road_psd.png")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
