"""Run one stage of the simulation campaign and apply its decision rule.

    python scripts/run_campaign.py K        # contact-stiffness convergence (DR1)
    python scripts/run_campaign.py S1       # Stage 1 screening, selects fs (DR3)
    python scripts/run_campaign.py T        # tuning of Cases B, C, D and the Case E schedule (DR4-DR5)
    python scripts/run_campaign.py S2       # Stage 2 core factorial (+ guard ablation, DR7)
    python scripts/run_campaign.py S3       # Stage 3a-3d
    python scripts/run_campaign.py X        # solver cross-check (DR13)

Results are written to results/campaign_r<round>/ and decisions to its
settings.json; the round is selected with FRUITCRATE_ROUND (1 = first campaign,
2 = revised design of Section 3.15.2, the default). Round 2 adds stage S3e
(value of the fragility information, rule RV9).
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from fruitcrate import campaign as C          # noqa: E402
from fruitcrate.params import PlatformParams, fragility_classes  # noqa: E402

SMAX = float(C.load_settings().get("smax", 0.040))   # free stroke of the round (40 mm in Rounds 1-2)


def bri(e_x: pd.Series, e_a: pd.Series, e0: pd.Series) -> pd.Series:
    return (e_x + e0) / (e_a + e0)


def read(stage: str) -> pd.DataFrame:
    return pd.read_csv(C.OUT / f"{stage}.csv")


# ---------------------------------------------------------------------------
def decide_kimp() -> None:
    df = read("K")
    lv = sorted(df["kimp"].unique())
    g = df.groupby(["case", "kimp"]).agg(E=("total_impact_energy", "mean"), N=("n_impacts", "mean"),
                                           R=("rms_accel", "mean"), rt=("runtime_s", "mean"))
    print(g)
    chosen, table = None, []
    for k0, k1 in zip(lv[:-1], lv[1:]):
        ok = True
        row = {"kimp": k0, "kimp_doubled": k1}
        for c in ("A", "E"):
            a, b = g.loc[(c, k0)], g.loc[(c, k1)]
            dE = abs(b.E - a.E) / a.E * 100 if a.E > 0 else float("nan")
            dN = abs(b.N - a.N) / a.N * 100 if a.N > 0 else float("nan")
            dR = abs(b.R - a.R) / a.R * 100
            row.update({f"dE_{c}": dE, f"dN_{c}": dN, f"dR_{c}": dR})
            ok &= (dE < 5.0) and (dN < 5.0) and (dR < 1.0)
        row["pass"] = ok
        table.append(row)
    # smallest level from which every further doubling meets the criterion (results insensitive to
    # any further increase); identical to the first passing level when the sequence converges monotonically
    for i in range(len(table)):
        if all(r["pass"] for r in table[i:]):
            chosen = table[i]["kimp"]
            break
    tab = pd.DataFrame(table)
    print(tab.to_string())
    tab.to_csv(C.OUT / "K_decision.csv", index=False)
    if chosen is None:
        chosen = lv[-1]
        print("no level met the criterion; using the largest tested")
    C.save_settings(kimp=float(chosen), kimp_met=bool(tab["pass"].any()))
    print("kimp =", chosen)


def _bri_table(df: pd.DataFrame, keys: list[str]) -> pd.DataFrame:
    a = df[df.case == "A"].set_index(keys)["total_impact_energy"].rename("E_A")
    o = df[df.case != "A"].join(a, on=keys)
    o["bri"] = bri(o.total_impact_energy, o.E_A, o.e0_floor)
    o["lnbri"] = np.log(o["bri"])
    return o


def decide_fs() -> None:
    df = read("S1")
    keys = ["combo", "seed"]
    o = _bri_table(df, keys)
    g = o.groupby("fs").agg(gm_bri=("lnbri", lambda x: float(np.exp(np.mean(x)))),
                            mean_peak_travel=("peak_travel", "mean"), n=("lnbri", "size"))
    print(g)
    lo, hi = sorted(g.index)
    rel = abs(g.loc[lo, "gm_bri"] - g.loc[hi, "gm_bri"]) / min(g.loc[lo, "gm_bri"], g.loc[hi, "gm_bri"])
    if rel < 0.05:
        fs = float(g["mean_peak_travel"].idxmin())
        rule = "BRI within 5 %; lower mean peak stage travel"
    else:
        fs = float(g["gm_bri"].idxmin())
        rule = "lower geometric-mean BRI (Cases B-E)"
    g.to_csv(C.OUT / "S1_decision.csv")
    C.save_settings(fs=fs, fs_rule=rule, fs_rel_diff=float(rel))
    print("fs =", fs, "|", rule, f"(relative difference {rel*100:.1f} %)")


def _choose(cands: list[dict], key="obj") -> dict:
    feas = [c for c in cands if c["feasible"]]
    if feas:
        best = min(c[key] for c in feas)
        tied = [c for c in feas if c[key] <= best + 1e-12]
        return min(tied, key=lambda c: c["peak_rel"])
    return min(cands, key=lambda c: (c["violation"], c[key]))


def decide_bd() -> None:
    ref = read("T_ref")
    bd = read("T_bd")
    keys = ["ripeness", "fill", "packing", "road", "seed"]
    a = ref.set_index(keys)["total_impact_energy"].rename("E_A")
    bd = bd.join(a, on=keys)
    bd["lnbri"] = np.log(bri(bd.total_impact_energy, bd.E_A, bd.e0_floor))
    out = {}
    tables = []
    for case, col in (("B", "zeta_B"), ("D", "zeta_CD")):
        cands = []
        for z, g in bd[bd.case == case].groupby("zeta"):
            mt = float(g.peak_travel.max())
            cands.append({"zeta": float(z), "obj": float(g.lnbri.mean()), "peak_rel": float(g.peak_rel_disp.mean()),
                          "max_travel": mt, "feasible": mt <= SMAX, "violation": max(0.0, mt / SMAX - 1),
                          "gm_bri": float(np.exp(g.lnbri.mean())), "rms_accel": float(g.rms_accel.mean())})
        best = _choose(cands)
        out[col] = best["zeta"]
        t = pd.DataFrame(cands)
        t["case"] = case
        t["selected"] = t.zeta == best["zeta"]
        tables.append(t)
        print(case, "->", best)
    pd.concat(tables).to_csv(C.OUT / "T_bd_decision.csv", index=False)
    C.save_settings(**out)


def decide_e() -> None:
    ref = read("T_ref")
    dref = read("T_dref")
    te = read("T_e")
    keys = ["ripeness", "fill", "packing", "road", "seed"]
    a = ref.set_index(keys)["total_impact_energy"].rename("E_A")
    te = te.join(a, on=keys)
    te["lnbri"] = np.log(bri(te.total_impact_energy, te.E_A, te.e0_floor))
    dpk = dref.groupby(["ripeness", "fill", "packing"])["peak_accel"].mean()
    sched, rows = {}, []
    for (r, f, p), g0 in te.groupby(["ripeness", "fill", "packing"]):
        lim = 1.10 * float(dpk.loc[(r, f, p)])
        cands = []
        for z, g in g0.groupby("zeta"):
            pk, mt = float(g.peak_accel.mean()), float(g.peak_travel.max())
            viol = max(0.0, pk / lim - 1) + max(0.0, mt / SMAX - 1)
            cands.append({"ripeness": r, "fill": f, "packing": p, "zeta": float(z), "obj": float(g.lnbri.mean()),
                          "gm_bri": float(np.exp(g.lnbri.mean())), "peak_rel": float(g.peak_rel_disp.mean()),
                          "mean_peak_accel": pk, "peak_limit": lim, "max_travel": mt,
                          "feasible": viol == 0.0, "violation": viol,
                          "impact_free": bool((g.n_impacts == 0).all())})
        best = _choose(cands)
        sched[f"{r}/{f}/{p}"] = best["zeta"]
        for c in cands:
            c["selected"] = c["zeta"] == best["zeta"]
        rows += cands
    pd.DataFrame(rows).to_csv(C.OUT / "T_e_decision.csv", index=False)
    C.save_settings(schedule=sched)
    print(json.dumps(sched, indent=1))


# ---------------------------------------------------------------------------
# Round 2 decisions (rules RV4-RV5)
# ---------------------------------------------------------------------------
KEYS2 = ["ripeness", "fill", "packing", "road", "speed", "payload", "seed"]


def _with_bri2(df: pd.DataFrame) -> pd.DataFrame:
    ref = read("T_ref")
    a = ref.set_index(KEYS2)["total_impact_energy"].rename("E_A")
    o = df.join(a, on=KEYS2)
    o["lnbri"] = np.log(bri(o.total_impact_energy, o.E_A, o.e0_floor))
    return o


def _cand(g: pd.DataFrame, **kv) -> dict:
    mt = float(g.peak_travel.max())
    return {**kv, "obj": float(g.lnbri.mean()), "gm_bri": float(np.exp(g.lnbri.mean())),
            "peak_rel": float(g.peak_rel_disp.mean()), "max_travel": mt,
            "mean_peak_accel": float(g.peak_accel.mean()), "rms_accel": float(g.rms_accel.mean()),
            "feasible": mt <= SMAX, "violation": max(0.0, mt / SMAX - 1), "n": int(len(g))}


def _choose2(cands: list[dict]) -> dict:
    feas = [c for c in cands if c["feasible"]]
    if feas:
        best = min(c["obj"] for c in feas)
        tied = [c for c in feas if c["obj"] <= best + 1e-12]
        return min(tied, key=lambda c: c["peak_rel"])
    return min(cands, key=lambda c: (c["max_travel"], c["obj"]))


def decide_b2() -> None:
    o = _with_bri2(read("T_b"))
    cands = [_cand(g, zeta=float(z)) for z, g in o.groupby("zeta")]
    best = _choose2(cands)
    t = pd.DataFrame(cands)
    t["case"] = "B"
    t["selected"] = t.zeta == best["zeta"]
    t.to_csv(C.OUT / "T_b_decision.csv", index=False)
    C.save_settings(zeta_B=best["zeta"])
    print("B ->", best)


def decide_cd2() -> None:
    o = _with_bri2(read("T_cd"))
    cands = [_cand(g, zeta=float(z), sky_floor=float(a)) for (z, a), g in o.groupby(["zeta", "sky_floor"])]
    best = _choose2(cands)
    t = pd.DataFrame(cands)
    t["case"] = "D"
    t["selected"] = (t.zeta == best["zeta"]) & (t.sky_floor == best["sky_floor"])
    t.to_csv(C.OUT / "T_cd_decision.csv", index=False)
    C.save_settings(zeta_CD=best["zeta"], sky_floor=best["sky_floor"])
    print("C/D ->", best)


def _decide_e_step(o: pd.DataFrame, cols: list[str], extra: pd.DataFrame | None = None) -> tuple[dict, list]:
    dref = read("T_dref")
    dpk = dref.groupby(["ripeness", "fill", "packing"])["peak_accel"].mean()
    best_by, rows = {}, []
    for (r, f, p), g0 in o.groupby(["ripeness", "fill", "packing"]):
        lim = 1.10 * float(dpk.loc[(r, f, p)])
        cands = []
        for vals, g in g0.groupby(cols):
            vals = vals if isinstance(vals, tuple) else (vals,)
            c = _cand(g, ripeness=r, fill=f, packing=p, **{k: float(v) for k, v in zip(cols, vals)})
            viol = max(0.0, c["mean_peak_accel"] / lim - 1) + max(0.0, c["max_travel"] / SMAX - 1)
            c.update(peak_limit=lim, violation=viol, feasible=viol == 0.0,
                     impact_free=bool((g.n_impacts == 0).all()))
            cands.append(c)
        feas = [c for c in cands if c["feasible"]]
        if feas:
            b = min(c["obj"] for c in feas)
            best = min([c for c in feas if c["obj"] <= b + 1e-12], key=lambda c: c["peak_rel"])
        else:
            best = min(cands, key=lambda c: (c["violation"], c["obj"]))
        for c in cands:
            c["selected"] = all(c[k] == best[k] for k in cols)
        best_by[f"{r}/{f}/{p}"] = best
        rows += cands
    return best_by, rows


def decide_e2() -> None:
    """Rule RV5: step 1 (zeta, alpha) with the guard off; step 2 guard multiplier k."""
    o1 = _with_bri2(read("T_e1"))
    b1, rows1 = _decide_e_step(o1, ["zeta", "sky_floor"])
    pd.DataFrame(rows1).to_csv(C.OUT / "T_e1_decision.csv", index=False)
    step1 = {k: (v["zeta"], v["sky_floor"]) for k, v in b1.items()}
    C.save_settings(e_step1={k: list(v) for k, v in step1.items()})
    return step1


def decide_e2_step2() -> None:
    s = C.load_settings()
    step1 = {k: tuple(v) for k, v in s["e_step1"].items()}
    o1 = _with_bri2(read("T_e1"))
    o2 = _with_bri2(read("T_e2"))
    # step-1 winners enter step 2 as the k = 0 (guard off) candidate
    keep = []
    for key, (z, a) in step1.items():
        r, f, p = key.split("/")
        keep.append(o1[(o1.ripeness == r) & (o1.fill == f) & (o1.packing == p) & (o1.zeta == z) & (o1.sky_floor == a)])
    o = pd.concat(keep + [o2], ignore_index=True)
    b2, rows2 = _decide_e_step(o, ["guard_k"])
    pd.DataFrame(rows2).to_csv(C.OUT / "T_e2_decision.csv", index=False)
    sched = {k: step1[k][0] for k in step1}
    floor = {k: step1[k][1] for k in step1}
    guard = {k: b2[k]["guard_k"] for k in step1}
    C.save_settings(schedule=sched, floor_classes=floor, guard_classes=guard)
    print(json.dumps({k: (sched[k], floor[k], guard[k]) for k in sched}, indent=1))


def main_r2(st: str, procs: int) -> int:
    if st == "K":
        C.execute("K", C.tasks_kimp_r2(), procs=procs, log_every=10)
        decide_kimp()
    elif st == "S1":
        C.execute("S1", C.tasks_s1_r2(), procs=procs, log_every=12)
        decide_fs()
    elif st == "T":
        C.execute("T_ref", C.tasks_tune_ref_r2(), procs=procs, log_every=100)
        C.execute("T_b", C.tasks_tune_b_r2(), procs=procs, log_every=200)
        decide_b2()
        C.execute("T_cd", C.tasks_tune_cd_r2(), procs=procs, log_every=200)
        decide_cd2()
        C.execute("T_dref", C.tasks_tune_dref_r2(), procs=procs, log_every=100)
        C.execute("T_e1", C.tasks_tune_e1_r2(), procs=procs, log_every=300)
        step1 = decide_e2()
        C.execute("T_e2", C.tasks_tune_e2_r2(step1), procs=procs, log_every=200)
        decide_e2_step2()
    elif st == "S2":
        C.execute("S2", C.tasks_s2(), procs=procs, log_every=60)
        C.execute("S2G", C.tasks_s2_guard_r2(), procs=procs, log_every=60)
    elif st == "S3":
        C.execute("S3a", C.tasks_s3a(), procs=procs, log_every=100)
        C.execute("S3b", C.tasks_s3b(), procs=procs)
        C.execute("S3c", C.tasks_s3c(), procs=procs, log_every=200)
        C.execute("S3d", C.tasks_s3d(), procs=procs, log_every=40)
        C.execute("S3dS", C.tasks_s3d_sweep(), procs=procs, log_every=50)
        C.execute("S3e", C.tasks_s3e_r2(), procs=procs, log_every=27)
    elif st == "S3a":
        C.execute("S3a", C.tasks_s3a(), procs=procs, log_every=100)
    elif st == "S3rest":
        C.execute("S3b", C.tasks_s3b(), procs=procs)
        C.execute("S3c", C.tasks_s3c(), procs=procs, log_every=200)
        C.execute("S3d", C.tasks_s3d(), procs=procs, log_every=40)
        C.execute("S3dS", C.tasks_s3d_sweep(), procs=procs, log_every=50)
        C.execute("S3e", C.tasks_s3e_r2(), procs=procs, log_every=27)
    elif st == "X":
        C.execute("X", C.tasks_xcheck(), procs=procs, log_every=1)
    elif st in ("decide_b2", "decide_cd2", "decide_e2", "decide_e2_step2", "decide_kimp", "decide_fs"):
        globals()[st]()
    else:
        raise SystemExit(f"unknown stage {st}")
    return 0


def main() -> int:
    st = sys.argv[1]
    procs = int(sys.argv[2]) if len(sys.argv) > 2 else 2
    if C.ROUND >= 2:
        return main_r2(st, procs)
    if st == "K":
        C.execute("K", C.tasks_kimp(), procs=procs, log_every=10)
        decide_kimp()
    elif st == "S1":
        C.execute("S1", C.tasks_s1(), procs=procs, log_every=12)
        decide_fs()
    elif st == "T":
        C.execute("T_ref", C.tasks_tune_ref(), procs=procs)
        C.execute("T_bd", C.tasks_tune_bd(), procs=procs, log_every=200)
        decide_bd()
        C.execute("T_dref", C.tasks_tune_dref(), procs=procs)
        C.execute("T_e", C.tasks_tune_e(), procs=procs, log_every=200)
        decide_e()
    elif st == "S2":
        C.execute("S2", C.tasks_s2(), procs=procs, log_every=60)
        C.execute("S2G", C.tasks_s2_guard(), procs=procs, log_every=60)
    elif st == "S3":
        C.execute("S3a", C.tasks_s3a(), procs=procs, log_every=100)
        C.execute("S3b", C.tasks_s3b(), procs=procs)
        C.execute("S3c", C.tasks_s3c(), procs=procs, log_every=200)
        C.execute("S3d", C.tasks_s3d(), procs=procs, log_every=40)
        C.execute("S3dS", C.tasks_s3d_sweep(), procs=procs, log_every=50)
    elif st == "X":
        C.execute("X", C.tasks_xcheck(), procs=procs, log_every=1)
    elif st == "decide_kimp":
        decide_kimp()
    elif st == "decide_fs":
        decide_fs()
    elif st == "decide_bd":
        decide_bd()
    elif st == "decide_e":
        decide_e()
    else:
        raise SystemExit(f"unknown stage {st}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
