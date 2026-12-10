"""Figure of Section 4.7: every comparison of Case E with Case D, with 95 % confidence intervals.

Reads results/campaign_r3/analysis.json (final design, Round 3) and results/campaign_r2/analysis.json
(Round 2, 40 mm stroke). Writes results/campaign_r3/figs/fig_case_e.png.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import _plotstyle as ps                     # noqa: E402
import matplotlib.pyplot as plt             # noqa: E402

R2 = ROOT / "results" / "campaign_r2"
R3 = ROOT / "results" / "campaign_r3"
NAMES = {"FR": "Fully ripe", "PR": "Partially ripe", "MG": "Mature green"}


def _cell(c: dict) -> dict:
    return {"gm_ratio": c["gm_ratio"], "ratio_ci": c.get("ratio_ci", c.get("ci"))}


def _group(A: dict, g: str, classes: bool) -> list[tuple[str, str, dict]]:
    s2 = A["stage2"]
    pk = {r["packing"]: r for r in A["stage3b"]["E_vs_D"]}
    d3 = A["stage3d"]["E_vs_D"]
    ed = {r["label"]: r for r in s2["contrasts"]["bri"]}["E vs D"]      # same interval as the contrast table
    out = [(g, "Stage 2, loose fill, all cells (E / D)", ed)]
    if classes:
        cells = {(c["ripeness"], c["fill"]): c for c in s2["E_vs_D_cells"]}
        for r in ("FR", "PR", "MG"):
            for f in ("partial", "full"):
                out.append((g, "  %s, %s (E / D)" % (NAMES[r], "partly filled" if f == "partial" else "full crate"),
                            _cell(cells[(r, f)])))
    out += [
        (g, "Stage 3b, loose fill (E / D)", pk["loose"]),
        (g, "Stage 3b, formed liner (E / D)", pk["liner"]),
        (g, "Stage 3b, no cushioning (E / D)", pk["none"]),
        (g, "Stage 3d, banana parameter sets (E / D)", d3["banana"]),
        (g, "Stage 3d, tomato parameter sets (E / D)", d3["tomato"]),
    ]
    if "stage3e" in A:
        out.append((g, "Stage 3e, correct class, 50 % payload (E / D)", A["stage3e"]["E_vs_D"]))
    out += [
        (g, "Guard on / off, fully ripe, partly filled\n(impact energy)", s2["guard"]["partial"]),
        (g, "Guard on / off, fully ripe, full crate\n(impact energy)", s2["guard"]["full"]),
    ]
    return out


def rows() -> list[tuple[str, str, dict]]:
    A3 = json.loads((R3 / "analysis.json").read_text())
    A2 = json.loads((R2 / "analysis.json").read_text())
    return (_group(A3, "Final design, Round 3 (60 mm stroke)", True)
            + _group(A2, "Second design, Round 2 (40 mm stroke)", False))


def main() -> int:
    data = rows()
    ps.apply()
    n = len(data)
    groups = list(dict.fromkeys(g for g, _, _ in data))
    fig, ax = plt.subplots(figsize=(7.4, 0.34 * n + 1.2))
    y, ticks, labels = 0.0, [], []
    heads = []
    for g in groups:
        ticks.append(y)
        labels.append(g)
        heads.append(len(labels) - 1)
        y -= 0.8
        for gg, lab, r in data:
            if gg != g:
                continue
            m, (lo, hi) = r["gm_ratio"], r["ratio_ci"]
            sig = hi < 1.0
            worse = lo > 1.0
            col = ps.CASE_COLORS["E"] if sig else (ps.INK if worse else ps.MUTED)
            ax.plot([lo, hi], [y, y], color=col, lw=1.6, solid_capstyle="round")
            ax.plot([m], [y], marker="o", ms=6, color=col, mec=ps.SURFACE, mew=1.2, zorder=3)
            txt = "%.3f [%.3f, %.3f]" % (m, lo, hi)
            if sig:
                txt += "   %.1f %% lower" % (100 * (1 - m))
            elif worse:
                txt += "   %.1f %% higher" % (100 * (m - 1))
            ax.annotate(txt, xy=(1.0, y), xycoords=("axes fraction", "data"), xytext=(6, 0),
                        textcoords="offset points", va="center", fontsize=7, color=ps.INK_2)
            ticks.append(y)
            labels.append(lab)
            y -= 1.0
        y -= 0.3
    ax.axvline(1.0, color=ps.INK_2, lw=0.8)
    ax.set_yticks(ticks, labels)
    for i, tl in enumerate(ax.get_yticklabels()):
        if i in heads:
            tl.set_fontweight("bold")
            tl.set_color(ps.INK)
            tl.set_fontsize(8)
    ax.annotate("Pink: 95 % CI entirely below 1.   Black: entirely above 1.   Grey: no significant difference.", xy=(0, 0),
                xycoords="axes fraction", xytext=(0, -40), textcoords="offset points", fontsize=7, color=ps.INK_2)
    ax.set_ylim(y + 0.5, 0.6)
    lo_all = min(r["ratio_ci"][0] for _, _, r in data)
    hi_all = max(r["ratio_ci"][1] for _, _, r in data)
    ax.set_xlim(min(0.78, lo_all - 0.02), max(1.04, hi_all + 0.02))
    ax.set_xlabel("Geometric-mean ratio with 95 % CI (below 1: the fragility information lowers the fruit loading)")
    ax.grid(axis="y", visible=False)
    ax.tick_params(axis="y", length=0)
    fig.tight_layout()
    ps.save(fig, R3 / "figs" / "fig_case_e.png", "Case E compared with Case D")
    print("ok fig_case_e")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
