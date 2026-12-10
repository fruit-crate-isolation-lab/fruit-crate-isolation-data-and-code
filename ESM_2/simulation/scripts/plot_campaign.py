"""Result figures of the campaign (Chapter 4). Run after analyze_campaign.py.

FRUITCRATE_ROUND selects the round (default 3); Rounds 2 and 3 add the figures of the
Case E comparison by factor and of the value of the fragility information."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import _plotstyle as ps                     # noqa: E402
import matplotlib.pyplot as plt             # noqa: E402
from matplotlib.ticker import FuncFormatter  # noqa: E402

from fruitcrate import campaign as C        # noqa: E402

OUT = C.OUT
FIG = OUT / "figs"
A = json.loads((OUT / "analysis.json").read_text())
KEYS = ["road", "speed", "payload", "ripeness", "fill", "packing", "seed"]
RNG = np.random.default_rng(7)


def gm(x):
    return float(np.exp(np.mean(np.log(np.asarray(x, dtype=float)))))


def gm_ci(x, n=2000):
    x = np.log(np.asarray(x, dtype=float))
    b = [np.exp(RNG.choice(x, x.size).mean()) for _ in range(n)]
    return float(np.percentile(b, 2.5)), float(np.percentile(b, 97.5))


def fig_s2_by_case() -> None:
    df = pd.read_csv(OUT / "S2.csv")
    a = df[df.case == "A"].set_index(KEYS)[["total_impact_energy"]].rename(columns={"total_impact_energy": "E_A"})
    df = df.join(a, on=KEYS)
    df["bri"] = (df.total_impact_energy + df.e0_floor) / (df.E_A + df.e0_floor)
    fr = df[df.payload > 0]
    ps.apply()
    fig, axes = plt.subplots(1, 2, figsize=(7.4, 3.1))
    roads = ["C", "D", "E"]
    for ax, col, lab in ((axes[0], "rms_accel", "RMS platform acceleration [m/s$^2$]"),
                         (axes[1], "bri", "Bruise Risk Index [-]")):
        for j, c in enumerate("ABCDE"):
            xs, ys, lo, hi = [], [], [], []
            for i, rd in enumerate(roads):
                g = fr[(fr.case == c) & (fr.road == rd)][col]
                m = gm(g)
                l, h = gm_ci(g)
                xs.append(i + (j - 2) * 0.13)
                ys.append(m); lo.append(m - l); hi.append(h - m)
            ax.errorbar(xs, ys, yerr=[lo, hi], fmt="o", ms=4.5, color=ps.CASE_COLORS[c], lw=1.0,
                        capsize=0, label=f"Case {ps.CASE_LABELS[c]}")
        ax.set_xticks(range(3), [f"Class {r}" for r in roads])
        ax.set_ylabel(lab)
        ax.grid(axis="x", visible=False)
    axes[1].axhline(1.0, color=ps.MUTED, lw=0.6)
    axes[1].set_ylim(bottom=0)
    axes[0].set_ylim(bottom=0)
    axes[0].set_title("Vibration", loc="left")
    axes[1].set_title("Fruit impact loading (relative to Case A)", loc="left")
    h, l = axes[0].get_legend_handles_labels()
    fig.legend(h, l, ncol=5, loc="lower center", bbox_to_anchor=(0.5, -0.06), handlelength=1.2)
    fig.tight_layout(rect=(0, 0.06, 1, 1))
    ps.save(fig, FIG / "fig_s2_by_case.png", "Stage 2 geometric means by case and road class")


def fig_t3() -> None:
    t3 = A["stage2"]["FRfull_curves"]
    grid = np.array(t3["grid"])
    eth = A["stage2"]["T3"]["eth_FR_J"]
    ps.apply()
    fig, axes = plt.subplots(1, 2, figsize=(7.4, 3.2), gridspec_kw={"width_ratios": [1.0, 1.35]})
    df = pd.read_csv(OUT / "S2.csv")
    sub = df[(df.ripeness == "FR") & (df.fill == "full") & (df.payload > 0)]
    w = sub.pivot_table(index=KEYS, columns="case", values="total_impact_energy")
    e0 = sub.pivot_table(index=KEYS, columns="case", values="e0_floor")
    r = np.log10((w.E + e0.E) / (w.D + e0.D))
    ax = axes[0]
    speeds = sorted(sub.speed.unique())
    for i, v in enumerate(speeds):
        rv = r[r.index.get_level_values("speed") == v].to_numpy()
        jit = RNG.uniform(-0.18, 0.18, rv.size)
        ax.scatter(np.full(rv.size, i) + jit, rv, s=9, color=ps.CASE_COLORS["E"], alpha=0.65, lw=0)
        ax.plot([i - 0.25, i + 0.25], [rv.mean()] * 2, color=ps.INK, lw=1.4)
    ax.axhline(0, color=ps.MUTED, lw=0.7)
    ax.set_xticks(range(len(speeds)), [f"{int(v)}" for v in speeds])
    ax.set_xlabel("Speed [km/h]")
    ax.set_ylabel("log$_{10}$ (BRI$_E$ / BRI$_D$)")
    ax.set_title("Paired ratio, Case E vs D", loc="left")
    ax.grid(axis="x", visible=False)
    ax.text(0.02, 0.03, "below 0: E better", transform=ax.transAxes, fontsize=7, color=ps.INK_2)
    ax = axes[1]
    for c in "ABCDE":
        y = np.maximum(np.array(t3["curves"][c]), 1e-3)
        ax.step(grid, y, where="post", color=ps.CASE_COLORS[c], lw=1.2, label=f"Case {ps.CASE_LABELS[c]}")
    ax.set_xscale("log"); ax.set_yscale("log")
    ax.set_xlim(grid[0], grid[-1]); ax.set_ylim(1e-3 * 0.9, None)
    ax.axvline(eth, color=ps.INK_2, lw=0.7, ls="--")
    ax.text(eth / 1.1, ax.get_ylim()[1] / 1.6, f"drop-derived\nE$_{{th}}$ (FR) {eth:.2f} J", fontsize=6.5,
            color=ps.INK_2, ha="right", va="top")
    ax.set_xlabel("Impact-energy level e [J]")
    ax.set_ylabel("Impacts with E$_j$ > e [mean per run]")
    ax.set_title("Exceedance curves, fully ripe fruit, full crates", loc="left")
    ax.legend(loc="lower left", fontsize=6.8, handlelength=1.4)
    fig.tight_layout()
    ps.save(fig, FIG / "fig_t3.png", "Target T3 paired ratios and exceedance curves")


def fig_t4() -> None:
    cv = pd.DataFrame(A["stage3c"]["curve"])
    zr, zf = A["stage3c"]["z_rms"], A["stage3c"]["z_fruit"]
    ps.apply()
    fig, ax = plt.subplots(figsize=(7.4, 3.0))
    r = cv.gm_rms / cv.gm_rms.min()
    b = cv.gm_bri / cv.gm_bri.min()
    ax.plot(cv.zeta, r, marker="o", ms=4, color=ps.SERIES[0], lw=1.6, label="RMS platform acceleration")
    ax.plot(cv.zeta, b, marker="s", ms=4, color=ps.SERIES[1], lw=1.6, label="Bruise Risk Index")
    for z, col, nm, ha in ((zr, ps.SERIES[0], "ζ*$_{RMS}$", "left"), (zf, ps.SERIES[1], "ζ*$_{fruit}$", "right")):
        ax.axvline(z, color=col, lw=0.8, ls="--")
        ax.text(z, 0.45, (f" {nm} = {z:.2f}" if ha == "left" else f"{nm} = {z:.2f} "), color=ps.INK_2, fontsize=7,
                va="center", ha=ha, transform=ax.get_xaxis_transform(),
                bbox=dict(boxstyle="round,pad=0.2", fc=ps.SURFACE, ec="none"))
    ax.set_xlabel("Stage damping ratio ζ (Case D controller, fixed)")
    ax.set_ylabel("Geometric mean / its minimum [-]")
    ax.legend(loc="upper center", ncol=2)
    ax.set_ylim(0.95, 1.95)
    ax.set_title("Damping trade-off over 90 realizations (3 roads × 3 ripeness × 2 fill × 5 seeds)", loc="left")
    fig.tight_layout()
    ps.save(fig, FIG / "fig_t4.png", "Target T4 damping trade-off")


def fig_t2() -> None:
    rows = pd.DataFrame(A["stage2"]["T2_ratio"])
    ps.apply()
    fig, ax = plt.subplots(figsize=(7.4, 2.9))
    for k, c in enumerate(("C", "D")):
        g = rows[rows.case == c]
        x = np.arange(len(g)) + (k - 0.5) * 0.18
        lo = g.gm_ratio_vs_B - g.ci.apply(lambda v: v[0])
        hi = g.ci.apply(lambda v: v[1]) - g.gm_ratio_vs_B
        ax.errorbar(x, g.gm_ratio_vs_B, yerr=[lo, hi], fmt="o-", ms=5, lw=1.4, color=ps.CASE_COLORS[c],
                    capsize=0, label=f"Case {ps.CASE_LABELS[c]}")
    ax.set_xticks(range(4), ["Empty", "25 %", "50 %", "100 %"])
    ax.set_xlabel("Payload (tuning payload 50 %)")
    ax.set_ylabel("RMS acceleration relative to Case B [-]")
    ax.axhline(1.0, color=ps.MUTED, lw=0.6)
    ax.legend(loc="best")
    ax.grid(axis="x", visible=False)
    fig.tight_layout()
    ps.save(fig, FIG / "fig_t2.png", "Target T2 payload robustness")


def fig_t5() -> None:
    df = pd.read_csv(OUT / "S3a.csv")
    ps.apply()
    fig, ax = plt.subplots(figsize=(7.4, 3.0))
    labels = []
    for i, (sc, g) in enumerate(sorted(df.groupby("mc"))):
        w = g.pivot_table(index="sample", columns="case", values="peak_accel")
        r = (w.E / w.D).to_numpy()
        jit = RNG.uniform(-0.2, 0.2, r.size)
        ax.scatter(np.full(r.size, i) + jit, r, s=7, color=ps.CASE_COLORS["E"], alpha=0.55, lw=0)
        ax.plot([i - 0.28, i + 0.28], [gm(r)] * 2, color=ps.INK, lw=1.4)
        s = A["stage3a"][sc]
        labels.append(f"{sc}\nζ$_E$ = {s['zeta_E']:.1f}, ζ$_D$ = {s['zeta_D']:.1f}")
    ax.axhline(1.0, color=ps.MUTED, lw=0.7)
    ax.axhline(1.10, color=ps.INK_2, lw=0.7, ls="--")
    ax.text(len(labels) - 0.5, 1.10, "T3 limit 1.10 ", ha="right", va="bottom", fontsize=6.5, color=ps.INK_2)
    ax.set_xticks(range(len(labels)), labels, fontsize=7)
    ax.set_ylabel("Peak acceleration, Case E / Case D [-]")
    ax.set_title("Monte Carlo, 200 samples per scenario; no impact occurred in Cases D and E", loc="left")
    ax.grid(axis="x", visible=False)
    fig.tight_layout()
    ps.save(fig, FIG / "fig_t5.png", "Target T5 Monte Carlo")


def fig_t6() -> None:
    s3c = pd.read_csv(OUT / "S3c.csv")
    sw = pd.read_csv(OUT / "S3dS.csv")
    gD = s3c[s3c.road == "D"]
    ps.apply()
    fig, ax = plt.subplots(figsize=(7.4, 3.0))
    series = [("Mango (Class D cells of Stage 3c)", gD, ps.SERIES[0], "o"),
              ("Banana probe (nominal set)", sw[sw.commodity == "banana"], ps.SERIES[1], "s"),
              ("Tomato probe (nominal set)", sw[sw.commodity == "tomato"], ps.SERIES[2], "^")]
    for nm, g, col, mk in series:
        y = g.groupby("zeta").peak_rel_disp.apply(gm)
        ax.plot(y.index, 1e3 * y.values, marker=mk, ms=4, lw=1.5, color=col, label=nm)
        z = A["stage3d"]["sweep"][nm.split()[0].lower()]["z_opt"] if not nm.startswith("Mango") else A["stage3d"]["z_mango_D"]
        ax.plot([z], [1e3 * y.loc[z]], marker=mk, ms=8, mfc="none", mec=ps.INK, lw=0)
    ax.set_xlabel("Stage damping ratio ζ (Case D controller, fixed)")
    ax.set_ylabel("Peak relative fruit displacement [mm]")
    ax.set_ylim(0, 1.35 * ax.get_ylim()[1])
    ax.legend(loc="upper center", fontsize=7, ncol=3)
    ax.set_title("Peak relative fruit displacement against damping; open markers: selected optimum", loc="left")
    fig.tight_layout()
    ps.save(fig, FIG / "fig_t6.png", "Target T6 probe sweeps")


def fig_t3_r2() -> None:
    """Target T3 subset (fully ripe fruit, partly filled crates): paired ratios and exceedance curves."""
    t3 = A["stage2"]["T3_curves"]
    grid = np.array(t3["grid"])
    eth = A["stage2"]["T3"]["eth_FR_J"]
    ps.apply()
    fig, axes = plt.subplots(1, 2, figsize=(7.4, 3.2), gridspec_kw={"width_ratios": [1.0, 1.35]})
    df = pd.read_csv(OUT / "S2.csv")
    sub = df[(df.ripeness == "FR") & (df.fill == "partial") & (df.payload > 0)]
    w = sub.pivot_table(index=KEYS, columns="case", values="total_impact_energy")
    e0 = sub.pivot_table(index=KEYS, columns="case", values="e0_floor")
    r = np.log10((w.E + e0.E) / (w.D + e0.D))
    ax = axes[0]
    speeds = sorted(sub.speed.unique())
    for i, v in enumerate(speeds):
        rv = r[r.index.get_level_values("speed") == v].to_numpy()
        jit = RNG.uniform(-0.18, 0.18, rv.size)
        ax.scatter(np.full(rv.size, i) + jit, rv, s=9, color=ps.CASE_COLORS["E"], alpha=0.65, lw=0)
        ax.plot([i - 0.25, i + 0.25], [rv.mean()] * 2, color=ps.INK, lw=1.4)
    ax.axhline(0, color=ps.MUTED, lw=0.7)
    ax.set_xticks(range(len(speeds)), [f"{int(v)}" for v in speeds])
    ax.set_xlabel("Speed [km/h]")
    ax.set_ylabel("log$_{10}$ (BRI$_E$ / BRI$_D$)")
    ax.set_title("Paired ratio, Case E vs D", loc="left")
    ax.grid(axis="x", visible=False)
    ax.text(0.02, 0.03, "below 0: E better", transform=ax.transAxes, fontsize=7, color=ps.INK_2)
    ax = axes[1]
    for c in "ABCDE":
        y = np.maximum(np.array(t3["curves"][c]), 1e-3)
        ax.step(grid, y, where="post", color=ps.CASE_COLORS[c], lw=1.2, label=f"Case {ps.CASE_LABELS[c]}")
    ax.set_xscale("log"); ax.set_yscale("log")
    ax.set_xlim(grid[0], grid[-1]); ax.set_ylim(1e-3 * 0.9, None)
    ax.axvline(eth, color=ps.INK_2, lw=0.7, ls="--")
    ax.text(eth / 1.1, ax.get_ylim()[1] / 1.6, f"drop-derived\nE$_{{th}}$ (FR) {eth:.2f} J", fontsize=6.5,
            color=ps.INK_2, ha="right", va="top")
    ax.set_xlabel("Impact-energy level e [J]")
    ax.set_ylabel("Impacts with E$_j$ > e [mean per run]")
    ax.set_title("Exceedance curves, fully ripe fruit, partly filled crates", loc="left")
    ax.legend(loc="lower left", fontsize=6.8, handlelength=1.4)
    fig.tight_layout()
    ps.save(fig, FIG / "fig_t3.png", "Target T3 paired ratios and exceedance curves")


def fig_t5_r2() -> None:
    df = pd.read_csv(OUT / "S3a.csv")
    ps.apply()
    fig, axes = plt.subplots(1, 2, figsize=(7.4, 3.0))
    labels = []
    for i, (sc, g) in enumerate(sorted(df.groupby("mc"))):
        w = g.pivot_table(index="sample", columns="case", values="total_impact_energy")
        e0 = g.pivot_table(index="sample", columns="case", values="e0_floor")
        rb = ((w.E + e0.E) / (w.D + e0.D)).to_numpy()
        wp = g.pivot_table(index="sample", columns="case", values="peak_accel")
        rp = (wp.E / wp.D).to_numpy()
        for ax, r in ((axes[0], rb), (axes[1], rp)):
            jit = RNG.uniform(-0.2, 0.2, r.size)
            ax.scatter(np.full(r.size, i) + jit, r, s=6, color=ps.CASE_COLORS["E"], alpha=0.5, lw=0)
            ax.plot([i - 0.28, i + 0.28], [gm(r)] * 2, color=ps.INK, lw=1.4)
        labels.append(sc)
    axes[0].axhline(1.0, color=ps.MUTED, lw=0.7)
    axes[1].axhline(1.0, color=ps.MUTED, lw=0.7)
    axes[1].axhline(1.10, color=ps.INK_2, lw=0.7, ls="--")
    axes[1].text(len(labels) - 0.5, 1.10, "T3 limit 1.10 ", ha="right", va="bottom", fontsize=6.5, color=ps.INK_2)
    for ax, yl, tt in ((axes[0], "BRI, Case E / Case D [-]", "Bruise Risk Index ratio"),
                       (axes[1], "Peak acceleration, Case E / Case D [-]", "Peak platform acceleration ratio")):
        ax.set_xticks(range(len(labels)), labels, fontsize=7)
        ax.set_ylabel(yl)
        ax.set_title(tt, loc="left")
        ax.grid(axis="x", visible=False)
    fig.tight_layout()
    ps.save(fig, FIG / "fig_t5.png", "Target T5 Monte Carlo")


def fig_factor() -> None:
    """Case E relative to Case D and to Case B by factor level (Stage 2, fruit-bearing cells)."""
    ps.apply()
    fig, ax = plt.subplots(figsize=(7.4, 3.6))
    labs = {"road": "Class {}", "speed": "{:.0f} km/h", "payload": "{:.0f} % payload", "ripeness": "{}", "fill": "{} fill"}
    rn = {"MG": "Mature green", "PR": "Partially ripe", "FR": "Fully ripe", "partial": "Partial", "full": "Full"}
    for k, (key, col, nm) in enumerate((("E_vs_D_by_factor", ps.CASE_COLORS["D"], "Case E / Case D"),
                                        ("E_vs_B_by_factor", ps.CASE_COLORS["B"], "Case E / Case B"))):
        rows = [r for r in A["stage2"][key] if r["factor"] != "class"]
        y = np.arange(len(rows))[::-1]
        for yi, r in zip(y, rows):
            ax.plot(r["ci"], [yi + (0.15 if k == 0 else -0.15)] * 2, color=col, lw=1.6)
        ax.plot([r["gm_ratio"] for r in rows], y + (0.15 if k == 0 else -0.15), "o", ms=4.5, color=col, label=nm)
        if k == 0:
            ticks = []
            for r in rows:
                lv = r["level"]
                lv = rn.get(lv, lv) if isinstance(lv, str) else (100 * lv if r["factor"] == "payload" else lv)
                ticks.append(labs[r["factor"]].format(lv))
            ax.set_yticks(y, ticks, fontsize=7)
    ax.axvline(1.0, color=ps.MUTED, lw=0.8)
    ax.set_xscale("log")
    ax.set_xlabel("Geometric-mean Bruise Risk Index ratio with 95 % CI (below 1: Case E better)")
    ax.legend(loc="lower center", bbox_to_anchor=(0.5, 1.0), ncol=2, fontsize=7.5, frameon=False)
    ax.grid(axis="y", visible=False)
    fig.tight_layout()
    ps.save(fig, FIG / "fig_factor.png", "Case E relative to Cases D and B by factor level")


def fig_s3e() -> None:
    rows = A["stage3e"]["by_class"]
    ps.apply()
    fig, ax = plt.subplots(figsize=(7.4, 2.9))
    x = np.arange(len(rows))
    for k, (c, col, nm) in enumerate((("D", ps.CASE_COLORS["D"], "Case D (no fragility information)"),
                                      ("E", ps.CASE_COLORS["E"], "Case E, correct class"),
                                      ("Ex", ps.INK_2, "Case E, wrong ripeness entered"))):
        ax.bar(x + (k - 1) * 0.26, [r["gm_bri"][c] for r in rows], width=0.24, color=col, label=nm)
    rn = {"MG": "Mature green", "FR": "Fully ripe"}
    ax.set_xticks(x, [f"{rn[r['ripeness']]}, {r['fill']}" for r in rows], fontsize=7.5)
    ax.set_ylabel("Geometric-mean BRI [-]")
    ax.legend(fontsize=7, loc="upper left")
    ax.grid(axis="x", visible=False)
    fig.tight_layout()
    ps.save(fig, FIG / "fig_s3e.png", "Value of the fragility information")


def fig_guard() -> None:
    """Guard ablation (rule RV8): Case E with the guard on and off, fully ripe fruit, by fill and speed."""
    s2 = pd.read_csv(OUT / "S2.csv")
    g = pd.read_csv(OUT / "S2G.csv").set_index(KEYS)
    st = json.loads((OUT / "settings.json").read_text())
    ps.apply()
    fig, axes = plt.subplots(1, 2, figsize=(7.4, 3.1), sharey=True)
    for ax, fl in zip(axes, ("partial", "full")):
        e = s2[(s2.case == "E") & (s2.ripeness == "FR") & (s2.fill == fl)].set_index(KEYS)
        j = e.join(g[["total_impact_energy"]], rsuffix="_t", how="inner")
        k = float(st["guard_classes"][f"FR/{fl}/loose"])
        on, off = (j.total_impact_energy, j.total_impact_energy_t) if k > 0 else (j.total_impact_energy_t, j.total_impact_energy)
        r = np.log10((on + j.e0_floor) / (off + j.e0_floor))
        speeds = sorted(j.index.get_level_values("speed").unique())
        for i, v in enumerate(speeds):
            rv = r[r.index.get_level_values("speed") == v].to_numpy()
            jit = RNG.uniform(-0.18, 0.18, rv.size)
            ax.scatter(np.full(rv.size, i) + jit, rv, s=8, color=ps.CASE_COLORS["E"], alpha=0.6, lw=0)
            ax.plot([i - 0.25, i + 0.25], [rv.mean()] * 2, color=ps.INK, lw=1.4)
        ax.axhline(0, color=ps.MUTED, lw=0.7)
        ax.set_xticks(range(len(speeds)), [f"{int(v)}" for v in speeds])
        ax.set_xlabel("Speed [km/h]")
        ax.set_title(f"Fully ripe fruit, {'partly filled' if fl == 'partial' else 'full'} crates", loc="left")
        ax.grid(axis="x", visible=False)
    axes[0].set_ylabel("log$_{10}$ (impact energy, guard on / off)")
    axes[0].text(0.02, 0.03, "below 0: guard reduces impact energy", transform=axes[0].transAxes, fontsize=7,
                 color=ps.INK_2)
    fig.tight_layout()
    ps.save(fig, FIG / "fig_guard.png", "Guard ablation, Case E with the guard on and off")


def main() -> int:
    FIG.mkdir(parents=True, exist_ok=True)
    if C.ROUND >= 2:
        for f in (fig_s2_by_case, fig_guard, fig_t4, fig_t2, fig_t5_r2, fig_t6, fig_factor, fig_s3e):
            f()
            print("ok", f.__name__)
        return 0
    for f in (fig_s2_by_case, fig_t3, fig_t4, fig_t2, fig_t5, fig_t6):
        f()
        print("ok", f.__name__)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
