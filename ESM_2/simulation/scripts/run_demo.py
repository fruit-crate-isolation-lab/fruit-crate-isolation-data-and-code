"""Demo: Cases A-E on one shared road realisation (Section 3.13-3.17).

Scenario: ISO 8608 Class D, 20 km/h, 50 % payload, fully ripe (FR), partial
fill, loose packing, seed 7, run_length 120 m (pothole at 40 m, hump at 80 m).
A second, impact scenario (same road and speed, FR, full fill, formed liner,
gap 0.75 mm, 60 m) shows the Bruise Risk Index and the impact-energy
exceedance curves when impacts do occur.

Writes results/demo_metrics.csv, results/demo_impact_metrics.csv,
results/demo_timeseries.png, results/demo_bri.png and
results/demo_exceedance.png. Run from the ``simulation`` folder:

    python scripts/run_demo.py            (add --save-runs to keep Parquet files)
"""
from __future__ import annotations

import math
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(HERE))

import _plotstyle as ps                                  # noqa: E402
from fruitcrate.metrics import (dominates, energy_grid, exceedance_curve,  # noqa: E402
                                percent_improvement, running_rms)
from fruitcrate.params import demo_config                # noqa: E402
from fruitcrate.simulate import run_cases                # noqa: E402
from fruitcrate.verify import impact_config              # noqa: E402

import matplotlib.pyplot as plt                          # noqa: E402

RESULTS = ROOT / "results"
CASES = ("A", "B", "C", "D", "E")
BANNER = "Illustrative output for one road realization; the study results are those of the campaign (Chapter 4)."


def _fmt(v: float, spec: str) -> str:
    if isinstance(v, float) and math.isnan(v):
        return "NaN"
    return format(v, spec)


def metrics_table(res: dict) -> pd.DataFrame:
    rows = []
    gap = res["A"].config.fruit.gap
    for c in CASES:
        r, m = res[c], res[c].metrics
        rows.append({
            "case": c, "description": ps.CASE_LABELS[c].split(" ", 1)[1],
            "run_name": r.name,
            "zeta": r.metadata["zeta"],
            "rms_accel_m_s2": m["rms_accel"],
            "peak_accel_m_s2": m["peak_accel"],
            "peak_accel_pothole_m_s2": m["peak_accel_pothole"],
            "peak_accel_hump_m_s2": m["peak_accel_hump"],
            "vdv_wk_m_s1.75_supplementary": m["vdv_wk"],
            "fruit_dose_exploratory_m_s1.75": m["fruit_dose_exploratory"],
            "rms_rel_disp_mm": 1e3 * m["rms_rel_disp"],
            "peak_rel_disp_mm": 1e3 * m["peak_rel_disp"],
            "peak_rel_disp_over_gap": m["peak_rel_disp"] / gap,
            "n_impacts": m["n_impacts"],
            "total_impact_energy_J": m["total_impact_energy"],
            "max_impact_energy_J": m["max_impact_energy"],
            "e0_floor_J": m["e0_floor"],
            "bri": m["bri"],
            "bri_m2_exploratory": m["bri_m2"],
            "eth_drop_derived_J": m["eth"],
            "n_above_eth": m["n_above_threshold"],
            "max_energy_over_eth": m["max_energy_over_eth"],
            **{f"n_gt_{lev:g}J": m[f"n_gt_{lev:g}J"] for lev in (1e-4, 1e-3, 1e-2, 1e-1, 1.0)},
            "rms_travel_mm": 1e3 * m["rms_travel"],
            "peak_travel_mm": 1e3 * m["peak_travel"],
            "n_bumpstop": m["n_bumpstop"],
            "settling_pothole_s": m["settling_pothole"],
            "settling_hump_s": m["settling_hump"],
            "rms_current_A": m["rms_current"],
            "peak_current_A": m["peak_current"],
            "control_energy_J": m["control_energy"],
            "tire_liftoff_count": m["tire_liftoff_count"],
            "tire_liftoff_time_s": m["tire_liftoff_time_s"],
            "max_tire_unload_ratio": m["max_tire_unload_ratio"],
            "mp_hat_final_kg": m.get("mp_hat_final", float("nan")),
            "improvement_rms_vs_A_pct": percent_improvement(m["rms_accel"], res["A"].metrics["rms_accel"]),
            "improvement_rms_vs_B_pct": percent_improvement(m["rms_accel"], res["B"].metrics["rms_accel"]),
            "runtime_s": r.runtime_s,
            "param_hash": r.metadata["param_hash"],
            "code_version": r.metadata["code_version"],
        })
    return pd.DataFrame(rows)


def print_table(df: pd.DataFrame) -> None:
    cols = [("RMS acc", "rms_accel_m_s2", "m/s2", ".3f"),
            ("peak acc", "peak_accel_m_s2", "m/s2", ".2f"),
            ("VDV(Wk)", "vdv_wk_m_s1.75_supplementary", "m/s1.75", ".3f"),
            ("RMS rel", "rms_rel_disp_mm", "mm", ".4f"),
            ("impacts", "n_impacts", "-", "d"),
            ("E_tot", "total_impact_energy_J", "J", ".3g"),
            ("BRI", "bri", "-", ".3f"),
            ("pk travel", "peak_travel_mm", "mm", ".2f"),
            ("RMS i", "rms_current_A", "A", ".3f"),
            ("E_ctrl", "control_energy_J", "J", ".1f"),
            ("liftoffs", "tire_liftoff_count", "-", "d"),
            ("liftoff t", "tire_liftoff_time_s", "s", ".3f"),
            ("runtime", "runtime_s", "s", ".1f")]
    w = 10
    print("case " + "".join(f"{h:>{w}}" for h, *_ in cols))
    print("     " + "".join(f"{'[' + u + ']':>{w}}" for _, _, u, _ in cols))
    for _, row in df.iterrows():
        cells = []
        for _, key, _, spec in cols:
            v = row[key]
            cells.append(f"{_fmt(int(v) if spec == 'd' else float(v), spec):>{w}}")
        print(f"  {row['case']}  " + "".join(cells))


def _shade_events(ax, events, label: bool = False) -> None:
    for e in events:
        ax.axvspan(e.t_start, e.t_window_end, color=ps.SHADE, lw=0, zorder=0)
        if label:
            ax.text(e.t_start + 0.05, 0.97, f"{e.kind} window", transform=ax.get_xaxis_transform(),
                    va="top", ha="left", fontsize=7, color=ps.INK_2)


def plot_timeseries(res: dict, path: Path) -> None:
    ps.apply()
    cfg = res["A"].config
    events = res["A"].road.events
    t0 = cfg.solver.t_runin
    fig = plt.figure(figsize=(7.4, 9.0))
    gs = fig.add_gridspec(5, 2, height_ratios=[1.25, 0.75, 1, 1, 0.9], hspace=0.62, wspace=0.28,
                          top=0.90, bottom=0.075)
    ax0 = fig.add_subplot(gs[0, :])
    for c in CASES:
        ts = res[c].timeseries
        t = ts["t"].to_numpy()
        rr = running_rms(ts["ap"].to_numpy(), 500)
        m = t >= t0
        ax0.plot(t[m], rr[m], color=ps.CASE_COLORS[c], lw=1.1, label=f"Case {ps.CASE_LABELS[c]}")
    _shade_events(ax0, events, label=True)
    ax0.set_xlim(t0, t[-1])
    ax0.set_ylim(bottom=0)
    ax0.set_xlabel("Time [s]")
    ax0.set_ylabel("Running RMS of $\\ddot z_p$ [m/s$^2$]\n(0.5 s window)")
    ax0.legend(ncol=5, loc="lower left", bbox_to_anchor=(0.0, 1.0), handlelength=1.6,
               columnspacing=1.2, borderaxespad=0.3)
    ax0.set_ylim(0, 1.15 * ax0.get_ylim()[1])
    fig.text(0.06, 0.935, "Platform acceleration, full analysis window (run-in excluded)",
             fontsize=9, color=ps.INK, ha="left")

    for col, e in enumerate(events):
        lo, hi = e.t_start - 0.5, e.t_start + 2.5
        axes = [fig.add_subplot(gs[r, col]) for r in range(1, 5)]
        ts_a = res["A"].timeseries
        t = ts_a["t"].to_numpy()
        m = (t >= lo) & (t <= hi)
        ax = axes[0]
        ax.plot(t[m], 1e3 * ts_a["zr"].to_numpy()[m], color=ps.INK_2, lw=1.0)
        ax.set_ylabel("Road $z_r$ [mm]")
        ax.set_title(f"{e.kind.capitalize()} at {e.x_start:.0f} m", loc="left")
        ax = axes[1]
        for c in ("A", "E"):
            ts = res[c].timeseries
            ax.plot(t[m], ts["ap"].to_numpy()[m], color=ps.CASE_COLORS[c], lw=0.9,
                    label=f"Case {c}")
        ax.set_ylabel("$\\ddot z_p$ [m/s$^2$]")
        ax = axes[2]
        for c in ("B", "E"):
            ts = res[c].timeseries
            ax.plot(t[m], 1e3 * ts["travel"].to_numpy()[m], color=ps.CASE_COLORS[c], lw=0.9,
                    label=f"Case {c}")
        smax = 1e3 * cfg.platform.smax
        for s in (-smax, smax):
            ax.axhline(s, color=ps.MUTED, lw=0.6)
        ax.text(hi, smax, "bump stop ", ha="right", va="bottom", fontsize=6.5, color=ps.INK_2)
        ax.set_ylim(-1.2 * smax, 1.25 * smax)
        ax.set_ylabel("Stage travel [mm]")
        ax = axes[3]
        for c in ("C", "E"):
            ts = res[c].timeseries
            ax.plot(t[m], ts["cs"].to_numpy()[m], color=ps.CASE_COLORS[c], lw=0.9,
                    label=f"Case {c}")
        ax.set_ylabel("$c_s$ [N s/m]")
        ax.set_ylim(0, 1.15 * cfg.damper.cmax)
        ax.set_xlabel("Time [s]")
        if col == len(events) - 1:
            for ax in axes[1:]:
                ax.legend(loc="lower right", bbox_to_anchor=(1.0, 1.0), ncol=2,
                          handlelength=1.4, borderaxespad=0.2)
        for ax in axes:
            _shade_events(ax, [e])
            ax.set_xlim(lo, hi)
    fig.suptitle("Demo run: Class D, 20 km/h, 50 % payload, FR / partial fill / loose packing, "
                 "seed 7, 120 m", x=0.06, ha="left", fontsize=10, color=ps.INK, y=0.975)
    fig.text(0.06, 0.0, BANNER, fontsize=7, color=ps.INK_2, ha="left", va="bottom")
    ps.save(fig, path, "Demo time histories")


def _impact_energies(r) -> np.ndarray:
    ev = r.events
    return ev.loc[ev["counted"], "energy"].to_numpy(dtype=float)


def plot_bri(df: pd.DataFrame, df_imp: pd.DataFrame, gap: float, path: Path) -> None:
    ps.apply()
    fig, axes = plt.subplots(1, 3, figsize=(7.4, 2.9))
    x = np.arange(len(df))
    colors = [ps.CASE_COLORS[c] for c in df["case"]]
    for ax, d, title in ((axes[0], df, f"BRI, demo run (gap {gap*1e3:.1f} mm)"),
                         (axes[1], df_imp, "BRI, impact run (gap 0.75 mm)")):
        v = d["bri"].to_numpy(dtype=float)
        ax.bar(x, v, width=0.55, color=colors)
        for xi, vi in zip(x, v):
            ax.text(xi, vi, f"{vi:.2f}", ha="center", va="bottom", fontsize=7, color=ps.INK_2)
        ax.axhline(1.0, color=ps.MUTED, lw=0.6)
        ax.set_ylim(0, 1.25 * max(1.0, float(np.nanmax(v))))
        ax.set_title(title, loc="left")
        ax.set_ylabel("BRI (Eq. 31) [-]")
    if int(df["n_impacts"].sum()) == 0:
        axes[0].text(0.5, 0.42, "impact-free run:\nBRI = 1 in every case;\n"
                     "relative fruit motion\ncarries the comparison",
                     transform=axes[0].transAxes, ha="center", va="center", fontsize=7,
                     color=ps.INK_2, linespacing=1.4,
                     bbox=dict(boxstyle="round,pad=0.3", fc=ps.SURFACE, ec=ps.AXIS, lw=0.5))
    ax = axes[2]
    util = 100.0 * df["peak_rel_disp_over_gap"].to_numpy(dtype=float)
    ax.bar(x, util, width=0.55, color=colors)
    for xi, v in zip(x, util):
        ax.text(xi, v, f"{v:.0f}", ha="center", va="bottom", fontsize=7, color=ps.INK_2)
    ax.axhline(100.0, color=ps.MUTED, lw=0.6)
    ax.text(len(df) - 0.5, 100.0, "gap closed", ha="right", va="bottom", fontsize=6.5,
            color=ps.INK_2)
    ax.set_ylim(0, 115)
    ax.set_title(f"Demo run: peak |z$_f$ - z$_p$| / gap", loc="left")
    ax.set_ylabel("Gap used [%]")
    for ax in axes:
        ax.set_xticks(x, list(df["case"]))
        ax.set_xlabel("Case")
        ax.grid(axis="x", visible=False)
    fig.suptitle("Bruise Risk Index (cumulative impact energy relative to Case A) and relative fruit motion",
                 x=0.02, ha="left", fontsize=9.5, y=1.02)
    fig.tight_layout()
    fig.text(0.02, -0.04, BANNER, fontsize=7, color=ps.INK_2, ha="left")
    ps.save(fig, path, "Demo fruit damage indicators")


def plot_exceedance(res_imp: dict, path: Path) -> dict:
    ps.apply()
    cfg = res_imp["A"].config
    m_a = res_imp["A"].metrics
    e0 = m_a["e0_floor"]
    grid = energy_grid(e0, n=601)
    eth_fr = cfg.fruit.eth
    eth_mg = cfg.fruit.__class__(ripeness="MG", mf=cfg.fruit.mf).eth
    fig, ax = plt.subplots(figsize=(7.4, 3.4))
    curves = {}
    for c in CASES:
        n = exceedance_curve(_impact_energies(res_imp[c]), grid)
        curves[c] = n
        ax.step(grid, np.maximum(n, 0.6), where="post", color=ps.CASE_COLORS[c], lw=1.2,
                label=f"Case {ps.CASE_LABELS[c]}")
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlim(e0, grid[-1])
    ymax = max(2.0, 1.6 * max(float(v.max()) for v in curves.values()))
    ax.set_ylim(0.6, ymax)
    ax.axvspan(eth_fr, eth_mg, color=ps.SHADE, lw=0, zorder=0)
    for e in (eth_fr, eth_mg):
        ax.axvline(e, color=ps.INK_2, lw=0.7, ls="--")
    ax.text(eth_fr / 1.08, 3.0, "drop-derived bruise\nthresholds Eth\n"
            f"{eth_fr:.2f} J (FR) to {eth_mg:.2f} J (MG)", fontsize=6.5, color=ps.INK_2,
            ha="right", va="center", linespacing=1.35)
    emax = max(float(r.metrics["max_impact_energy"]) for r in res_imp.values())
    ax.axvline(emax, color=ps.MUTED, lw=0.6, ls=":")
    ax.text(emax * 1.12, 3.0, f"largest simulated impact\n{emax*1e3:.2f} mJ = 1/{eth_fr/emax:,.0f} of Eth (FR)",
            fontsize=6.5, color=ps.INK_2, ha="left", va="center", linespacing=1.35)
    ax.set_xlabel("Impact-energy level e [J]  (grid from E0 = 1/2 m$_f$ v$_{det}^2$ to 2 J)")
    ax.set_ylabel("Impacts with E$_j$ > e [count per run]")
    ax.set_title("Impact-energy exceedance curves, impact run (FR, full fill, formed liner, 60 m)",
                 loc="left")
    ax.legend(ncol=3, loc="upper right", bbox_to_anchor=(0.97, 0.98), handlelength=1.6)
    fig.text(0.02, -0.07, BANNER + "  Counts of zero are drawn at the axis floor.",
             fontsize=7, color=ps.INK_2, ha="left")
    ps.save(fig, path, "Demo impact-energy exceedance curves")
    return {"e_max": emax, "eth_fr": eth_fr, "eth_mg": eth_mg,
            "E_dominates_D": dominates(curves["E"], curves["D"]),
            "D_dominates_E": dominates(curves["D"], curves["E"])}


def main() -> int:
    save_runs = "--save-runs" in sys.argv
    print("=" * 78)
    print(BANNER)
    print("=" * 78)
    cfg = demo_config("E")
    print(f"Scenario {cfg.run_name().replace('_E_', '_<case>_')}: Class {cfg.road.road_class}, "
          f"{cfg.road.speed_kmh:.0f} km/h, payload {cfg.platform.payload_frac*100:.0f} % "
          f"(mp = {cfg.platform.mp:.2f} kg), {cfg.fruit.ripeness}/{cfg.fruit.fill}/{cfg.fruit.packing}, "
          f"seed {cfg.seed}, {cfg.road.run_length:.0f} m + {cfg.solver.t_runin:.0f} s run-in "
          f"({cfg.t_total:.2f} s simulated)")
    print(f"parameter hash {cfg.param_hash()}, gap {cfg.fruit.gap*1e3:.1f} mm, "
          f"kc {cfg.fruit.kc:.0f} N/m, drop-derived Eth {cfg.fruit.eth:.2f} J (secondary check), "
          f"zeta_E(phi) = {cfg.controller.schedule[(cfg.fruit.ripeness, cfg.fruit.fill)]}")
    t0 = time.perf_counter()
    res = run_cases(cfg, CASES, out_dir=RESULTS / "runs" if save_runs else None, verbose=True)
    wall = time.perf_counter() - t0
    df = metrics_table(res)
    RESULTS.mkdir(parents=True, exist_ok=True)
    df.to_csv(RESULTS / "demo_metrics.csv", index=False, float_format="%.6g")
    print()
    print_table(df)
    print()
    print("RMS-acceleration improvement (Eq. 28), single realisation:")
    for _, r in df.iterrows():
        print(f"  Case {r['case']}: vs A {_fmt(r['improvement_rms_vs_A_pct'], '+.1f')} %, "
              f"vs B {_fmt(r['improvement_rms_vs_B_pct'], '+.1f')} %")
    if int(df["n_impacts"].sum()) == 0:
        print("Impact-free run: no counted impact in any case, so BRI = 1 for every case "
              f"(peak |zf-zp| in Case A = {df.loc[0, 'peak_rel_disp_mm']:.2f} mm vs gap "
              f"{cfg.fruit.gap*1e3:.1f} mm). Relative fruit displacement carries the comparison.")
    print("Tyre contact monitor (lift-off flagged where kt (zt - zr) > W0; tyre model unchanged): "
          + ", ".join(f"{r['case']}: {int(r['tire_liftoff_count'])} episode(s), "
                      f"{r['tire_liftoff_time_s']:.3f} s, max unload {r['max_tire_unload_ratio']:.2f} W0"
                      for _, r in df.iterrows()))
    for c in ("D", "E"):
        m = res[c].metrics
        print(f"Case {c}: final RLS payload estimate {m['mp_hat_final']:.2f} kg "
              f"(true mp {res[c].metadata['mp_true']:.2f} kg, load cell "
              f"{res[c].metadata['loadcell_mp']:.2f} kg); shock-mode time fraction "
              f"{m['shock_fraction']*100:.1f} %, guard-active fraction {m['guard_fraction']*100:.2f} %")
    print(f"Wall-clock: {wall:.1f} s for {len(CASES)} runs, mean "
          f"{df['runtime_s'].mean():.1f} s per run ({cfg.t_total:.1f} s simulated each)")
    print()
    cfg_i = impact_config("E")
    print(f"Impact scenario {cfg_i.run_name().replace('_E_', '_<case>_')}: gap "
          f"{cfg_i.fruit.gap*1e3:.2f} mm, {cfg_i.road.run_length:.0f} m")
    res_i = run_cases(cfg_i, CASES, verbose=True)
    df_i = metrics_table(res_i)
    df_i.to_csv(RESULTS / "demo_impact_metrics.csv", index=False, float_format="%.6g")
    print_table(df_i)
    print("BRI (Eq. 31): " + ", ".join(f"{r['case']} {r['bri']:.3f}" for _, r in df_i.iterrows())
          + "; exploratory squared-energy variant: "
          + ", ".join(f"{r['case']} {r['bri_m2_exploratory']:.3f}" for _, r in df_i.iterrows()))
    plot_timeseries(res, RESULTS / "demo_timeseries.png")
    plot_bri(df, df_i, cfg.fruit.gap, RESULTS / "demo_bri.png")
    ex = plot_exceedance(res_i, RESULTS / "demo_exceedance.png")
    print(f"Largest simulated impact {ex['e_max']*1e3:.3f} mJ; drop-derived Eth FR "
          f"{ex['eth_fr']:.2f} J (ratio 1/{ex['eth_fr']/ex['e_max']:,.0f}), MG {ex['eth_mg']:.2f} J; "
          f"impacts above Eth in any case: {int(df_i['n_above_eth'].sum())}")
    print(f"Exceedance dominance on the grid E0..2 J: E over D {ex['E_dominates_D']}, "
          f"D over E {ex['D_dominates_E']}")
    print(f"Wrote {RESULTS / 'demo_metrics.csv'}")
    print(f"Wrote {RESULTS / 'demo_impact_metrics.csv'}")
    print(f"Wrote {RESULTS / 'demo_timeseries.png'}")
    print(f"Wrote {RESULTS / 'demo_bri.png'}")
    print(f"Wrote {RESULTS / 'demo_exceedance.png'}")
    print(BANNER)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
