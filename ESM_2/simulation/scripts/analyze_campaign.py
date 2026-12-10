"""Statistical analysis of the campaign (Section 3.19, Table 15, decision rules DR1-DR13).

Writes results/campaign_r<round>/analysis.json and summary CSV tables. Run after
scripts/run_campaign.py (or run_round3.py) has completed all stages; FRUITCRATE_ROUND selects the round (default 3).
"""
from __future__ import annotations

import json
import math
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from fruitcrate import campaign as CMP             # noqa: E402
from fruitcrate.metrics import energy_grid, exceedance_curve, dominates  # noqa: E402
from fruitcrate.params import PlatformParams      # noqa: E402

OUT = CMP.OUT
FIG = OUT / "figs"
SMAX = float(json.loads((OUT / "settings.json").read_text()).get("smax", 0.040)) if (OUT / "settings.json").exists() \
    else 0.040                                   # free stroke of the round (40 mm in Rounds 1-2, 60 mm in Round 3)
RNG = np.random.default_rng(20261017)
NBOOT = 10000
KEYS = ["road", "speed", "payload", "ripeness", "fill", "packing", "seed"]


def read(stage: str) -> pd.DataFrame:
    return pd.read_csv(OUT / f"{stage}.csv")


def gm(x) -> float:
    x = np.asarray(x, dtype=float)
    return float(np.exp(np.mean(np.log(x))))


def boot_ci_mean(d: np.ndarray, n: int = NBOOT) -> tuple[float, float]:
    """BCa 95 % CI of the mean of d (scipy.stats.bootstrap)."""
    d = np.asarray(d, dtype=float)
    if np.allclose(d, d[0]):
        return float(d[0]), float(d[0])
    res = stats.bootstrap((d,), np.mean, n_resamples=n, confidence_level=0.95, method="BCa",
                          random_state=RNG)
    return float(res.confidence_interval.low), float(res.confidence_interval.high)


def paired(ln_ratio: np.ndarray, label: str = "") -> dict:
    """Paired analysis of log-ratios (Section 3.19)."""
    d = np.asarray(ln_ratio, dtype=float)
    n = d.size
    out = {"n": int(n), "label": label}
    out["gm_ratio"] = float(np.exp(d.mean()))
    out["pct_improvement"] = 100.0 * (1.0 - out["gm_ratio"])
    lo, hi = boot_ci_mean(d)
    out["ratio_ci"] = [float(np.exp(lo)), float(np.exp(hi))]
    out["pct_ci"] = [100.0 * (1 - math.exp(hi)), 100.0 * (1 - math.exp(lo))]
    sd = d.std(ddof=1) if n > 1 else float("nan")
    out["dz"] = float(d.mean() / sd) if sd > 0 else float("nan")
    out["sd_log"] = float(sd) if n > 1 else float("nan")
    nz = d[np.abs(d) > 1e-12]
    out["n_ties"] = int(n - nz.size)
    if n >= 3 and sd > 0:
        sw = stats.shapiro(d)
        out["shapiro_p"] = float(sw.pvalue)
        if sw.pvalue < 0.05:
            if nz.size >= 1:
                w = stats.wilcoxon(d, zero_method="zsplit")
                out["test"] = "Wilcoxon signed-rank"
                out["p"] = float(w.pvalue)
                # Hodges-Lehmann estimator (median of Walsh averages)
                i, j = np.triu_indices(n)
                out["hodges_lehmann_ratio"] = float(np.exp(np.median((d[i] + d[j]) / 2.0)))
            else:
                out["test"], out["p"] = "none (all ties)", 1.0
        else:
            tt = stats.ttest_1samp(d, 0.0)
            out["test"] = "paired t"
            out["p"] = float(tt.pvalue)
    else:
        out["test"], out["p"] = "not applicable", float("nan")
    return out


def holm(ps: list[float]) -> list[float]:
    """Holm step-down adjustment (statsmodels, Section 3.19)."""
    from statsmodels.stats.multitest import multipletests
    return [float(x) for x in multipletests(list(ps), method="holm")[1]]


def with_bri(df: pd.DataFrame, keys: list[str]) -> pd.DataFrame:
    a = df[df.case == "A"].set_index(keys)[["total_impact_energy", "rms_accel", "peak_accel"]]
    a.columns = ["E_A", "rms_A", "peak_A"]
    o = df.join(a, on=keys)
    o["bri"] = (o.total_impact_energy + o.e0_floor) / (o.E_A + o.e0_floor)
    return o


def wide(df: pd.DataFrame, keys: list[str], col: str) -> pd.DataFrame:
    return df.pivot_table(index=keys, columns="case", values=col, aggfunc="first")


# ---------------------------------------------------------------------------
def computation() -> dict:
    times = json.loads((OUT / "stage_times.json").read_text())
    rows = []
    for st, info in times.items():
        df = read(st)
        sim = (2.0 + df.get("run_length", pd.Series(300.0, index=df.index)).fillna(300.0)
               / (df.speed / 3.6)).sum() if "speed" in df else float("nan")
        rows.append({"stage": st, "runs": int(len(df)), "wall_s": info["wall_s"],
                     "core_s": float(df.runtime_s.sum()), "mean_run_s": float(df.runtime_s.mean()),
                     "min_run_s": float(df.runtime_s.min()), "max_run_s": float(df.runtime_s.max()),
                     "simulated_s": float(sim)})
    t = pd.DataFrame(rows)
    t.to_csv(OUT / "table_computation.csv", index=False)
    tot = {"runs": int(t.runs.sum()), "wall_s": float(t.wall_s.sum()), "core_s": float(t.core_s.sum()),
           "simulated_s": float(t.simulated_s.sum()), "mean_run_s": float((t.core_s.sum()) / t.runs.sum())}
    disc = {"runs": 0, "core_s": 0.0}
    for d in sorted(OUT.glob("aborted_*")):
        for f in d.glob("*.csv"):
            if f.name.endswith("_decision.csv"):
                continue
            x = pd.read_csv(f)
            if "runtime_s" in x:
                disc["runs"] += int(len(x))
                disc["core_s"] += float(x.runtime_s.sum())
    return {"by_stage": rows, "total": tot, "discarded": disc}


def stage1() -> dict:
    df = with_bri(read("S1"), ["combo", "seed"])
    iso = df[df.case.isin(list("BCDE"))].copy()
    iso["lnbri"] = np.log(iso.bri)
    iso["lnrms"] = np.log(iso.rms_accel)
    eff = []
    for f, (lo, hi) in CMP.S1_LEVELS.items():
        for metric in ("lnbri", "lnrms"):
            g = iso.groupby(["combo", "seed"]).agg(m=(metric, "mean"), lev=(f, "first")).reset_index()
            x_hi = g[g.lev == hi].m.to_numpy()
            x_lo = g[g.lev == lo].m.to_numpy()
            e = x_hi.mean() - x_lo.mean()
            se = math.sqrt(x_hi.var(ddof=1) / x_hi.size + x_lo.var(ddof=1) / x_lo.size)
            eff.append({"factor": f, "metric": metric, "low": lo, "high": hi, "effect": float(e),
                        "ratio_high_low": float(math.exp(e)), "se": float(se),
                        "ci": [float(math.exp(e - 1.96 * se)), float(math.exp(e + 1.96 * se))]})
    pd.DataFrame(eff).to_csv(OUT / "table_stage1_effects.csv", index=False)
    s = json.loads((OUT / "settings.json").read_text())
    return {"effects": eff, "fs": s["fs"], "fs_rule": s["fs_rule"], "fs_rel_diff": s["fs_rel_diff"],
            "share_impact_free_A": float((df[df.case == "A"].n_impacts == 0).mean())}


def tuning() -> dict:
    s = json.loads((OUT / "settings.json").read_text())
    if CMP.ROUND >= 2:
        b = pd.read_csv(OUT / "T_b_decision.csv")
        cd = pd.read_csv(OUT / "T_cd_decision.csv")
        e1 = pd.read_csv(OUT / "T_e1_decision.csv")
        e2 = pd.read_csv(OUT / "T_e2_decision.csv")
        s1 = e1[e1.selected]
        s2 = e2[e2.selected]
        return {"zeta_B": s["zeta_B"], "zeta_CD": s["zeta_CD"], "sky_floor": s["sky_floor"],
                "schedule": s["schedule"], "floor_classes": s["floor_classes"], "guard_classes": s["guard_classes"],
                "b_table": b.to_dict("records"), "cd_table": cd.to_dict("records"),
                "e1_selected": s1.to_dict("records"), "e2_table": e2.to_dict("records"),
                "e2_selected": s2.to_dict("records"),
                "e_n_infeasible": int((~s2.feasible).sum()), "e_n_impact_free": int(s2.impact_free.sum()),
                "e_n_guard_on": int((s2.guard_k > 0).sum())}
    bd = pd.read_csv(OUT / "T_bd_decision.csv")
    te = pd.read_csv(OUT / "T_e_decision.csv")
    sel = te[te.selected]
    return {"zeta_B": s["zeta_B"], "zeta_CD": s["zeta_CD"], "schedule": s["schedule"],
            "bd_table": bd.to_dict("records"), "e_selected": sel.to_dict("records"),
            "e_n_infeasible": int((~sel.feasible).sum()), "e_n_impact_free": int(sel.impact_free.sum())}


def stage2() -> dict:
    df = with_bri(read("S2"), KEYS)
    fruit = df[df.payload > 0]
    out: dict = {"n_runs": int(len(df))}
    # share of impact-free runs by case
    out["impact_free_share"] = {c: float((fruit[fruit.case == c].n_impacts == 0).mean()) for c in "ABCDE"}
    # GM by case and road
    summ = []
    for (rd, c), g in fruit.groupby(["road", "case"]):
        summ.append({"road": rd, "case": c, "gm_bri": gm(g.bri), "gm_rms": gm(g.rms_accel),
                     "gm_peak": gm(g.peak_accel), "mean_impacts": float(g.n_impacts.mean()),
                     "mean_E_mJ": float(1e3 * g.total_impact_energy.mean()),
                     "max_E_mJ": float(1e3 * g.max_impact_energy.max()),
                     "n_above_eth": int(g.n_above_threshold.sum()),
                     "mean_travel_mm": float(1e3 * g.peak_travel.mean()),
                     "n_bumpstop_runs": int((g.n_bumpstop > 0).sum()),
                     "mean_ctrl_energy_J": float(g.control_energy.mean())})
    pd.DataFrame(summ).to_csv(OUT / "table_s2_by_road_case.csv", index=False)
    out["by_road_case"] = summ
    # by speed (fruit cells): impacts per run, share of impact-free runs, GM ratios to Case A
    wr_a = wide(fruit, KEYS, "rms_accel")
    bysp = []
    for v in sorted(fruit.speed.unique()):
        g = fruit[fruit.speed == v]
        m = wr_a.index.get_level_values("speed") == v
        for c in "ABCDE":
            gc = g[g.case == c]
            bysp.append({"speed": float(v), "case": c, "mean_impacts": float(gc.n_impacts.mean()),
                         "impacts_FR_full": float(gc[(gc.ripeness == "FR") & (gc.fill == "full")].n_impacts.mean()),
                         "gm_rms_over_A": float(np.exp(np.log(wr_a[m][c] / wr_a[m]["A"]).mean())),
                         "gm_bri": gm(gc.bri)})
    out["by_speed"] = bysp
    bycl = []
    for (r, f, c), g in fruit.groupby(["ripeness", "fill", "case"]):
        bycl.append({"ripeness": r, "fill": f, "case": c, "mean_impacts": float(g.n_impacts.mean()),
                     "share_free": float((g.n_impacts == 0).mean()), "mean_E_mJ": float(1e3 * g.total_impact_energy.mean())})
    out["by_class"] = bycl
    # T1: B vs A per road (RMS and BRI)
    w_rms = wide(fruit, KEYS, "rms_accel")
    w_bri = wide(fruit, KEYS, "bri")
    t1 = {}
    for rd in ("C", "D", "E"):
        idx = w_rms.index.get_level_values("road") == rd
        t1[rd] = {"rms": paired(np.log(w_rms[idx].B / w_rms[idx].A), f"T1 RMS {rd}"),
                  "bri": paired(np.log(w_bri[idx].B / w_bri[idx].A), f"T1 BRI {rd}")}
    t1["all"] = {"rms": paired(np.log(w_rms.B / w_rms.A)), "bri": paired(np.log(w_bri.B / w_bri.A))}
    out["T1"] = t1
    # successive contrasts with Holm (per metric)
    fam = {}
    for metric, w in (("rms", w_rms), ("bri", w_bri)):
        res = [paired(np.log(w[b] / w[a]), f"{b} vs {a}") for a, b in (("A", "B"), ("B", "C"), ("C", "D"), ("D", "E"))]
        adj = holm([r["p"] for r in res])
        for r, p in zip(res, adj):
            r["p_holm"] = p
        fam[metric] = res
    out["contrasts"] = fam
    # T3
    sub = fruit[(fruit.ripeness == "FR") & (fruit.fill == "partial")]
    wE = wide(sub, KEYS, "total_impact_energy")
    w0 = wide(sub, KEYS, "e0_floor")
    lnr = np.log((wE.E + w0.E) / (wE.D + w0.D))
    t3 = paired(lnr.to_numpy(), "T3 BRI E vs D")
    wp = wide(sub, KEYS, "peak_accel")
    pk = paired(np.log(wp.E / wp.D).to_numpy(), "T3 peak E vs D")
    t3["peak"] = pk
    t3["noninferior_peak"] = bool(pk["ratio_ci"][1] < 1.10)
    both_free = (wE.D == 0) & (wE.E == 0)
    t3["share_impact_free_pairs"] = float(both_free.mean())
    if (~both_free).sum() >= 3:
        t3["with_impacts"] = paired(lnr[~both_free].to_numpy(), "T3 pairs with impacts")
    t3["met"] = bool(t3["ratio_ci"][1] < 1.0 and t3["noninferior_peak"])
    # exceedance curves pooled
    grid = energy_grid(float(sub.e0_floor.iloc[0]), n=301)
    curves = {}
    for c in "ABCDE":
        e = np.concatenate([np.array(json.loads(x)) for x in sub[sub.case == c].impact_energies] + [np.zeros(0)])
        curves[c] = (exceedance_curve(e, grid) / (len(sub) / 5)).tolist()
    t3["E_dominates_D"] = dominates(np.array(curves["E"]), np.array(curves["D"]))
    t3["D_dominates_E"] = dominates(np.array(curves["D"]), np.array(curves["E"]))
    t3["max_E_mJ"] = float(1e3 * sub.max_impact_energy.max())
    t3["eth_FR_J"] = float(sub.eth.iloc[0])
    t3["n_above_eth"] = int(sub.n_above_threshold.sum())
    out["T3"] = t3
    out["T3_curves"] = {"grid": grid.tolist(), "curves": curves}
    # T3 by factor (where E helps): GM ratio E/D by road, speed, payload
    byf = []
    for f in ("road", "speed", "payload"):
        for lev in sorted(sub[f].unique()):
            m = lnr[lnr.index.get_level_values(f) == lev]
            byf.append({"factor": f, "level": lev, "gm_ratio": float(np.exp(m.mean())), "n": int(m.size),
                        "ci": [float(np.exp(x)) for x in boot_ci_mean(m.to_numpy(), 2000)]})
    out["T3_by_factor"] = byf
    # E vs D over all fruit cells (by ripeness x fill)
    allE = wide(fruit, KEYS, "total_impact_energy")
    all0 = wide(fruit, KEYS, "e0_floor")
    lnr_all = np.log((allE.E + all0.E) / (allE.D + all0.D))
    cells = []
    for (r, f), m in lnr_all.groupby(level=["ripeness", "fill"]):
        cells.append({"ripeness": r, "fill": f, "gm_ratio": float(np.exp(m.mean())), "n": int(m.size),
                      "ci": [float(np.exp(x)) for x in boot_ci_mean(m.to_numpy(), 2000)],
                      "share_ties": float((np.abs(m) < 1e-12).mean())})
    out["E_vs_D_cells"] = cells
    # guard ablation
    if CMP.ROUND >= 2:
        out["guard"] = guard_r2(fruit)
    else:
        out["guard"] = guard_r1(fruit, sub)
    # where Case E stands relative to D and B over all fruit cells, by factor
    out["E_vs_D_by_factor"] = by_factor(fruit, "E", "D")
    out["E_vs_B_by_factor"] = by_factor(fruit, "E", "B")
    out["D_vs_B_by_factor"] = by_factor(fruit, "D", "B")
    out["E_vs_B_all"] = paired(np.log(w_bri.E / w_bri.B).to_numpy(), "E vs B")
    out["E_vs_A_all"] = paired(np.log(w_bri.E / w_bri.A).to_numpy(), "E vs A")
    out["E_vs_D_all"] = paired(np.log(w_bri.E / w_bri.D).to_numpy(), "E vs D")
    wpk = wide(fruit, KEYS, "peak_accel")
    out["E_vs_D_peak_all"] = paired(np.log(wpk.E / wpk.D).to_numpy(), "peak E vs D")
    out["E_vs_D_rms_all"] = paired(np.log(w_rms.E / w_rms.D).to_numpy(), "RMS E vs D")
    out["n_above_eth_all"] = int(fruit.n_above_threshold.sum())
    out["max_E_mJ_all"] = float(1e3 * fruit.max_impact_energy.max())
    # T2 secondary version on the Bruise Risk Index (fruit-bearing payloads)
    rows_b = []
    for c in ("C", "D"):
        lr_ = {}
        for p in (0.25, 0.5, 1.0):
            m = w_bri.index.get_level_values("payload") == p
            x = np.log(w_bri[m][c] / w_bri[m].B)
            lr_[p] = float(x.mean())
            rows_b.append({"case": c, "payload": p, "gm_ratio_vs_B": float(np.exp(x.mean()))})
        out.setdefault("T2_bri", {})[c] = {"spread": float(np.exp(max(lr_.values()) - min(lr_.values()))),
                                          "degradation": float(np.exp(max(v - lr_[0.5] for v in lr_.values())))}
    out["T2_bri_ratio"] = rows_b
    # the class in which impacts occur: fully ripe fruit in full crates
    full = fruit[(fruit.ripeness == "FR") & (fruit.fill == "full")]
    curves_f = {}
    for c in "ABCDE":
        e = np.concatenate([np.array(json.loads(x)) for x in full[full.case == c].impact_energies] + [np.zeros(0)])
        curves_f[c] = (exceedance_curve(e, grid) / (len(full) / 5)).tolist()
    out["FRfull_curves"] = {"grid": grid.tolist(), "curves": curves_f,
                            "E_dominates_D": dominates(np.array(curves_f["E"]), np.array(curves_f["D"])),
                            "D_dominates_E": dominates(np.array(curves_f["D"]), np.array(curves_f["E"])),
                            "B_dominates_D": dominates(np.array(curves_f["B"]), np.array(curves_f["D"])),
                            "max_E_mJ": float(1e3 * full.max_impact_energy.max())}
    out["T2_ratio"] = t2_ratio(df)
    out["T2_model"] = t2_mixed(df)
    return out


def by_factor(fruit: pd.DataFrame, x: str, y: str) -> list[dict]:
    wE = wide(fruit, KEYS, "total_impact_energy")
    w0 = wide(fruit, KEYS, "e0_floor")
    lnr = np.log((wE[x] + w0[x]) / (wE[y] + w0[y]))
    rows = []
    for f in ("road", "speed", "payload", "ripeness", "fill"):
        for lev, m in lnr.groupby(level=f):
            lo, hi = boot_ci_mean(m.to_numpy(), 2000)
            rows.append({"factor": f, "level": lev, "gm_ratio": float(np.exp(m.mean())), "n": int(m.size),
                         "ci": [float(np.exp(lo)), float(np.exp(hi))], "share_ties": float((np.abs(m) < 1e-12).mean())})
    for (r, fl), m in lnr.groupby(level=["ripeness", "fill"]):
        lo, hi = boot_ci_mean(m.to_numpy(), 2000)
        rows.append({"factor": "class", "level": f"{r}/{fl}", "gm_ratio": float(np.exp(m.mean())), "n": int(m.size),
                     "ci": [float(np.exp(lo)), float(np.exp(hi))], "share_ties": float((np.abs(m) < 1e-12).mean())})
    return rows


def guard_r2(fruit: pd.DataFrame) -> dict:
    """Rule RV8: Case E with the guard toggled against the schedule (fully ripe cells)."""
    s = json.loads((OUT / "settings.json").read_text())
    g = read("S2G").set_index(KEYS)
    out = {}
    for fl in ("partial", "full"):
        sub = fruit[(fruit.ripeness == "FR") & (fruit.fill == fl)]
        e = sub[sub.case == "E"].set_index(KEYS)
        d = sub[sub.case == "D"].set_index(KEYS)
        tg = g[g.index.get_level_values("fill") == fl]
        k = float(s["guard_classes"][f"FR/{fl}/loose"])
        j = e.join(tg[["total_impact_energy", "peak_accel", "rms_accel", "guard_fraction"]], rsuffix="_t", how="inner")
        if k > 0:
            on_E, off_E, on_pk, off_pk = j.total_impact_energy, j.total_impact_energy_t, j.peak_accel, j.peak_accel_t
        else:
            on_E, off_E, on_pk, off_pk = j.total_impact_energy_t, j.total_impact_energy, j.peak_accel_t, j.peak_accel
        r = paired(np.log((on_E + j.e0_floor) / (off_E + j.e0_floor)).to_numpy(), f"guard on/off FR {fl}")
        r["effective"] = bool(r["ratio_ci"][1] < 1.0)
        r["scheduled_k"] = k
        r["peak_on_off"] = paired(np.log(on_pk / off_pk).to_numpy(), "peak on/off")
        jd = d.loc[j.index]
        r["noguard_vs_D"] = paired(np.log((off_E + j.e0_floor) / (jd.total_impact_energy + jd.e0_floor)).to_numpy(),
                                   "E without guard vs D")
        r["noguard_peak_vs_D"] = paired(np.log(off_pk / jd.peak_accel).to_numpy(), "peak E without guard vs D")
        out[fl] = r
    eall = fruit[fruit.case == "E"]
    out["guard_fraction_mean"] = float(eall.guard_fraction.mean())
    out["guard_fraction_max"] = float(eall.guard_fraction.max())
    return out


def guard_r1(fruit: pd.DataFrame, sub: pd.DataFrame) -> dict:
    g = read("S2G").set_index(KEYS)
    gE = sub[sub.case == "E"].set_index(KEYS)
    j = gE.join(g[["total_impact_energy", "peak_accel", "rms_accel"]], rsuffix="_ng", how="inner")
    lng = np.log((j.total_impact_energy + j.e0_floor) / (j.total_impact_energy_ng + j.e0_floor))
    ga = paired(lng.to_numpy(), "guard: E with / without guard")
    ga["effective"] = bool(ga["ratio_ci"][1] < 1.0)
    jd = j.join(sub[sub.case == "D"].set_index(KEYS)[["total_impact_energy", "e0_floor"]], rsuffix="_D")
    ga["noguard_vs_D"] = paired(np.log((jd.total_impact_energy_ng + jd.e0_floor) /
                                       (jd.total_impact_energy_D + jd.e0_floor_D)).to_numpy(), "E without guard vs D")
    jp = j.join(sub[sub.case == "D"].set_index(KEYS)[["peak_accel"]], rsuffix="_D")
    ga["noguard_peak_vs_D"] = paired(np.log(jp.peak_accel_ng / jp.peak_accel_D).to_numpy(), "peak: E without guard vs D")
    eall = fruit[fruit.case == "E"]
    ga["guard_fraction_mean"] = float(eall.guard_fraction.mean())
    ga["guard_fraction_max"] = float(eall.guard_fraction.max())
    return ga


def t2_ratio(df: pd.DataFrame) -> list[dict]:
    rows = []
    wr = wide(df, KEYS, "rms_accel")
    for c in ("C", "D"):
        for p in (0.0, 0.25, 0.5, 1.0):
            m = np.log(wr[wr.index.get_level_values("payload") == p][c] / wr[wr.index.get_level_values("payload") == p].B)
            rows.append({"case": c, "payload": p, "gm_ratio_vs_B": float(np.exp(m.mean())),
                         "ci": [float(np.exp(x)) for x in boot_ci_mean(m.to_numpy(), 2000)]})
    return rows


def t2_mixed(df: pd.DataFrame) -> dict:
    import statsmodels.formula.api as smf
    d = df[df.case.isin(["C", "D"])].copy()
    d["lnrms"] = np.log(d.rms_accel)
    d["realization"] = d.road + "_" + d.speed.astype(str) + "_" + d.seed.astype(str)
    d["pay"] = d.payload.astype(str)
    d["cell"] = (d.road + d.speed.astype(str) + d.pay + d.ripeness + d.fill)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        m1 = smf.mixedlm("lnrms ~ C(case) * C(pay) + C(road) + C(speed)", d, groups=d["realization"]).fit(reml=False)
        m0 = smf.mixedlm("lnrms ~ C(case) + C(pay) + C(road) + C(speed)", d, groups=d["realization"]).fit(reml=False)
    lr = 2 * (m1.llf - m0.llf)
    dfree = len(m1.fe_params) - len(m0.fe_params)
    p = float(stats.chi2.sf(lr, dfree))
    # performance relative to passive isolation (Case B, unaffected by control) at each payload;
    # spread = max/min of the GM ratio X/B across payloads; degradation = largest increase of X/B
    # relative to its value at the 50 % tuning payload
    bb = df[df.case == "B"].copy()
    bb["pay"] = bb.payload.astype(str)
    keys = ["road", "speed", "seed", "ripeness", "fill", "pay"]
    wb = bb.set_index(keys)["rms_accel"]
    spread, degr = {}, {}
    for c in ("C", "D"):
        x = d[d.case == c].set_index(keys)["rms_accel"]
        lr_ = np.log(x / wb).groupby(level="pay").mean()
        spread[c] = float(np.exp(lr_.max() - lr_.min()))
        degr[c] = float(np.exp((lr_ - lr_.loc["0.5"]).max()))
    return {"lr": float(lr), "df": int(dfree), "p": p, "payload_spread": spread, "degradation": degr}


def stage3a() -> dict:
    df = read("S3a")
    out = {}
    allr = []
    for sc, g in df.groupby("mc"):
        w = g.pivot_table(index="sample", columns="case", values="total_impact_energy")
        e0 = g.pivot_table(index="sample", columns="case", values="e0_floor")
        r = (w.E + e0.E) / (w.D + e0.D)
        nz = r[np.abs(np.log(r)) > 1e-12]
        k = int((nz < 1).sum())
        n = int(nz.size)
        bt = stats.binomtest(k, n, 0.5, alternative="greater") if n else None
        med = float(np.median(1 - r))
        bs = stats.bootstrap((np.asarray(1 - r),), np.median, n_resamples=4000, method="percentile",
                             random_state=RNG) if not np.allclose(r, r.iloc[0]) else None
        wr = g.pivot_table(index="sample", columns="case", values="rms_accel")
        wp = g.pivot_table(index="sample", columns="case", values="peak_accel")
        out[sc] = {"n_samples": int(len(r)), "n_nonties": n, "k_E_better": k,
                   "share_E_better": float(k / n) if n else float("nan"),
                   "binom_p": float(bt.pvalue) if bt else float("nan"),
                   "gm_ratio": gm(r), "median_improvement_pct": 100 * med,
                   "median_ci_pct": [100 * float(bs.confidence_interval.low), 100 * float(bs.confidence_interval.high)] if bs else [100 * med, 100 * med],
                   "share_impact_free": float(((w.D == 0) & (w.E == 0)).mean()),
                   "gm_rms_E_over_D": gm(wr.E / wr.D), "gm_peak_E_over_D": gm(wp.E / wp.D),
                   "peak_ci": [float(np.exp(x)) for x in boot_ci_mean(np.log((wp.E / wp.D).to_numpy()), 4000)],
                   "share_peak_over_110": float(((wp.E / wp.D) > 1.10).mean()),
                   "share_impact_free_all_cases": float((g.groupby("sample").n_impacts.sum() == 0).mean()),
                   "zeta_E": float(g[g.case == "E"].zeta_used.iloc[0]), "zeta_D": float(g[g.case == "D"].zeta_used.iloc[0]),
                   "retained": bool(bt is not None and bt.pvalue < 0.05)}
        allr.append(r)
    r = pd.concat(allr)
    nz = r[np.abs(np.log(r)) > 1e-12]
    bt = stats.binomtest(int((nz < 1).sum()), int(nz.size), 0.5, alternative="greater")
    out["pooled"] = {"n_nonties": int(nz.size), "k_E_better": int((nz < 1).sum()), "binom_p": float(bt.pvalue),
                     "gm_ratio": gm(r)}
    return out


def stage3b() -> dict:
    df = with_bri(read("S3b"), KEYS)
    rows = []
    for (p, c), g in df.groupby(["packing", "case"]):
        rows.append({"packing": p, "case": c, "gm_bri": gm(g.bri), "gm_rms": gm(g.rms_accel),
                     "mean_E_mJ": float(1e3 * g.total_impact_energy.mean()), "mean_impacts": float(g.n_impacts.mean()),
                     "share_impact_free": float((g.n_impacts == 0).mean())})
    pd.DataFrame(rows).to_csv(OUT / "table_s3b.csv", index=False)
    ed = []
    for p, g in df.groupby("packing"):
        wE = wide(g, KEYS, "total_impact_energy")
        w0 = wide(g, KEYS, "e0_floor")
        ed.append({"packing": p, **paired(np.log((wE.E + w0.E) / (wE.D + w0.D)).to_numpy(), f"E vs D {p}")})
    return {"table": rows, "E_vs_D": ed}


def sweep_optimum(g: pd.DataFrame, col: str, tie: str | None = None) -> float:
    m = g.groupby("zeta").agg(v=(col, lambda x: float(np.mean(np.log(x)))),
                              t=(tie or col, "mean"))
    best = m.v.min()
    tied = m[m.v <= best + 1e-12]
    return float(tied.t.idxmin()) if tie else float(tied.index[0])


def stage3c() -> dict:
    sc = read("S3c")
    s2 = read("S2")
    a = s2[(s2.case == "A") & (s2.speed == 20.0) & (s2.payload == 0.5)].set_index(KEYS)[["total_impact_energy"]]
    a.columns = ["E_A"]
    sc = sc.join(a, on=KEYS)
    sc["bri"] = (sc.total_impact_energy + sc.e0_floor) / (sc.E_A + sc.e0_floor)
    sc["real"] = sc.road + sc.ripeness + sc.fill + sc.seed.astype(str)
    curve = sc.groupby("zeta").agg(gm_rms=("rms_accel", gm), gm_bri=("bri", gm),
                                   gm_peak=("peak_accel", gm), mean_E_mJ=("total_impact_energy", lambda x: 1e3 * x.mean()),
                                   peak_rel_mm=("peak_rel_disp", lambda x: 1e3 * x.mean()),
                                   max_travel_mm=("peak_travel", lambda x: 1e3 * x.max())).reset_index()
    curve.to_csv(OUT / "table_s3c_curve.csv", index=False)
    z_rms = sweep_optimum(sc, "rms_accel")
    z_fr = sweep_optimum(sc, "bri", "peak_rel_disp")
    reals = sc.real.unique()
    diffs = []
    by = {k: g for k, g in sc.groupby("real")}
    for _ in range(2000):
        pick = RNG.choice(reals, size=reals.size, replace=True)
        g = pd.concat([by[k] for k in pick])
        diffs.append(sweep_optimum(g, "bri", "peak_rel_disp") - sweep_optimum(g, "rms_accel"))
    diffs = np.array(diffs)
    ci = [float(np.percentile(diffs, 2.5)), float(np.percentile(diffs, 97.5))]
    per_road = {}
    for rd, g in sc.groupby("road"):
        per_road[rd] = {"z_rms": sweep_optimum(g, "rms_accel"), "z_fruit": sweep_optimum(g, "bri", "peak_rel_disp")}
    # mango Class D optimum for T6 (impact energy objective)
    gD = sc[sc.road == "D"].copy()
    gD["Ef"] = gD.total_impact_energy + gD.e0_floor
    z_mango_D = sweep_optimum(gD, "Ef", "peak_rel_disp")
    return {"curve": curve.to_dict("records"), "z_rms": z_rms, "z_fruit": z_fr,
            "diff": z_fr - z_rms, "diff_ci": ci, "conflict": bool(ci[0] > 0 or ci[1] < 0),
            "per_road": per_road, "z_mango_D_energy": z_mango_D,
            "share_impact_free": float((sc.n_impacts == 0).mean())}


def stage3d(z_mango: float, sc_df: pd.DataFrame | None = None) -> dict:
    df = read("S3d")
    df["stable"] = (np.isfinite(df.rms_accel) & (df.peak_travel <= SMAX + 0.020) & np.isfinite(df.settling_hump))
    st = {c: float(g.stable.mean()) for c, g in df.groupby("case")}
    stE = {com: float(g[g.case == "E"].stable.mean()) for com, g in df.groupby("commodity")}
    keys = ["commodity", "f_mf", "f_kc", "f_gap", "seed"]
    w = df.pivot_table(index=keys, columns="case", values="total_impact_energy")
    w0 = df.pivot_table(index=keys, columns="case", values="e0_floor")
    ed = {}
    for com in ("banana", "tomato"):
        m = (w.index.get_level_values("commodity") == com)
        ed[com] = paired(np.log((w[m].E + w0[m].E) / (w[m].D + w0[m].D)).to_numpy(), f"{com} E vs D")
    sw = read("S3dS")
    sw["Ef"] = sw.total_impact_energy + sw.e0_floor
    opt = {}
    for com, g in sw.groupby("commodity"):
        z = sweep_optimum(g, "Ef", "peak_rel_disp")
        seeds = g.seed.unique()
        bd = []
        for _ in range(2000):
            pick = RNG.choice(seeds, size=seeds.size, replace=True)
            gg = pd.concat([g[g.seed == s] for s in pick])
            bd.append(sweep_optimum(gg, "Ef", "peak_rel_disp") - z_mango)
        opt[com] = {"z_opt": z, "shift": z - z_mango, "shift_ci": [float(np.percentile(bd, 2.5)), float(np.percentile(bd, 97.5))],
                    "share_impact_free": float((g.n_impacts == 0).mean()),
                    "curve": g.groupby("zeta").agg(gm_Ef=("Ef", gm), rms=("rms_accel", gm)).reset_index().to_dict("records")}
    return {"stable_share_by_case": st, "stable_share_E": stE, "n_runs": int(len(df)),
            "E_vs_D": ed, "sweep": opt, "z_mango_D": z_mango}


def stage3e() -> dict:
    """Rule RV9: value of the fragility information."""
    df = with_bri(read("S3e"), KEYS)
    w = wide(df, KEYS, "bri")
    wp = wide(df, KEYS, "peak_accel")
    out = {"E_vs_D": paired(np.log(w.E / w.D).to_numpy(), "E vs D"),
           "Ex_vs_D": paired(np.log(w.Ex / w.D).to_numpy(), "Ex vs D"),
           "Ex_vs_E": paired(np.log(w.Ex / w.E).to_numpy(), "Ex vs E"),
           "peak_Ex_vs_E": paired(np.log(wp.Ex / wp.E).to_numpy(), "peak Ex vs E")}
    rows = []
    for (r, fl), m in w.groupby(level=["ripeness", "fill"]):
        rows.append({"ripeness": r, "fill": fl, "E_vs_D": float(np.exp(np.log(m.E / m.D).mean())),
                     "Ex_vs_D": float(np.exp(np.log(m.Ex / m.D).mean())),
                     "Ex_vs_E": float(np.exp(np.log(m.Ex / m.E).mean())),
                     "Ex_vs_E_ci": [float(np.exp(x)) for x in boot_ci_mean(np.log(m.Ex / m.E).to_numpy(), 2000)],
                     "gm_bri": {c: gm(m[c]) for c in ("D", "E", "Ex")}, "n": int(len(m))})
    out["by_class"] = rows
    return out


def xcheck() -> dict:
    df = read("X")
    rows = []
    keys = ["scen", "case"]
    a = df[df.method == "RK4"].set_index(keys)
    b = df[df.method == "LSODA"].set_index(keys)
    for k in a.index:
        r = {"scen": int(k[0]), "case": k[1], "runtime_rk4": float(a.loc[k].runtime_s), "runtime_lsoda": float(b.loc[k].runtime_s)}
        worst = 0.0
        for m in ("rms_accel", "peak_accel", "vdv_wk", "rms_rel_disp", "total_impact_energy", "rms_travel", "control_energy"):
            x, y = float(a.loc[k][m]), float(b.loc[k][m])
            d = abs(x - y) / abs(y) * 100 if y else (0.0 if x == 0 else float("inf"))
            r[f"diff_{m}_pct"] = d
            worst = max(worst, d)
        r["worst_pct"] = worst
        rows.append(r)
    t = pd.DataFrame(rows)
    t.to_csv(OUT / "table_xcheck.csv", index=False)
    nr = json.loads((OUT / "xcheck_nrmse.json").read_text()) if (OUT / "xcheck_nrmse.json").exists() else {}
    return {"rows": rows, "max_diff_pct": float(t.worst_pct.max()), "nrmse": nr,
            "speedup": float((t.runtime_lsoda / t.runtime_rk4).mean())}


def kimp() -> dict:
    t = pd.read_csv(OUT / "K_decision.csv")
    df = read("K")
    g = df.groupby(["case", "kimp"]).agg(E=("total_impact_energy", "mean"), N=("n_impacts", "mean"),
                                           R=("rms_accel", "mean"), rt=("runtime_s", "mean")).reset_index()
    s = json.loads((OUT / "settings.json").read_text())
    return {"table": t.to_dict("records"), "means": g.to_dict("records"), "kimp": s["kimp"]}


def main() -> int:
    FIG.mkdir(parents=True, exist_ok=True)
    res = {"computation": computation(), "kimp": kimp(), "tuning": tuning(),
           "stage2": stage2(), "stage3a": stage3a(), "stage3b": stage3b()}
    if (OUT / "S1.csv").exists():          # Round 3 does not repeat Stage 1 (rule RV15)
        res["stage1"] = stage1()
    res["stage3c"] = stage3c()
    res["stage3d"] = stage3d(res["stage3c"]["z_mango_D_energy"])
    if (OUT / "S3e.csv").exists():
        res["stage3e"] = stage3e()
    if (OUT / "X.csv").exists():
        res["xcheck"] = xcheck()
    (OUT / "analysis.json").write_text(json.dumps(res, indent=1, default=float))
    print("wrote", OUT / "analysis.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
