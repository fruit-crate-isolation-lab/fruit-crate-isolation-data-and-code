"""Round 3: final design (60 mm free stroke) and confirmation campaign (rules RV12-RV15).

    python scripts/run_round3.py setup     # settings and reused Stage 4 tuning records
    python scripts/run_round3.py tune      # Case E schedule for the 12 remaining classes (rule RV13)
    python scripts/run_round3.py eval      # K check, Stage 2 (+ guard ablation), Stages 3a-3e, cross-check
                                           # (or eval1: K, Stage 2 and guard ablation; eval2: the rest)
    python scripts/run_round3.py all

Results are written to results/campaign_r3/.
"""
from __future__ import annotations

import json
import os
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
os.environ["FRUITCRATE_ROUND"] = "3"
os.environ.pop("FRUITCRATE_OUT", None)
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import pandas as pd                             # noqa: E402

from fruitcrate import campaign as C            # noqa: E402
from fruitcrate.params import fragility_classes  # noqa: E402
import run_campaign as RC                       # noqa: E402

R2 = ROOT / "results" / "campaign_r2"
S4 = ROOT / "results" / "campaign_r2_s4"
R3 = C.OUT
LOOSE = {"/".join(k) for k in C.STAGE2_CLASSES}
OTHER = [k for k in fragility_classes() if "/".join(k) not in LOOSE]


def setup() -> None:
    R3.mkdir(parents=True, exist_ok=True)
    if not (R3 / "settings.json").exists():
        s = json.loads((S4 / "settings.json").read_text())
        for k in ("note", "stage"):
            s.pop(k, None)
        s.update(round=3, smax=0.060, travel_range=0.060,
                 design="final design (rule RV12): 60 mm free stroke; tuning of Stage 4 reused (RV13)")
        (R3 / "settings.json").write_text(json.dumps(s, indent=2))
    # Case A references are independent of the free stroke (rigid mounting): Round 2 training runs
    if not (R3 / "T_ref.csv").exists():
        shutil.copy(R2 / "T_ref.csv", R3 / "T_ref.csv")
    # reused Stage 4 tuning records (rule RV13), kept under their own names
    for f in ("T_b.csv", "T_b_decision.csv", "T_cd.csv", "T_cd_decision.csv"):
        if not (R3 / f).exists():
            shutil.copy(S4 / f, R3 / f)
    if not (R3 / "T_e2_loose.csv").exists():
        shutil.copy(S4 / "T_e2.csv", R3 / "T_e2_loose.csv")
    RC.SMAX = 0.060


def tasks_dref_all():
    return C.tasks_tune_dref_r2()


def tasks_e1_other():
    return [dict(stage="T", ripeness=r, fill=f, packing=p, zeta=float(z), sky_floor=float(a), guard=False,
                 guard_k=0.0, cases=["E"], **c)
            for (r, f, p) in OTHER for c in C._train_conditions()
            for z in C.R2_ZETA for a in C.R2_FLOOR]


def tasks_e2_other(step1):
    out = []
    for (r, f, p) in OTHER:
        z, a = step1["/".join((r, f, p))]
        for c in C._train_conditions():
            for k in C.R2_GUARD_K[1:]:
                out.append(dict(stage="T", ripeness=r, fill=f, packing=p, zeta=float(z), sky_floor=float(a),
                                guard=True, guard_k=float(k), guard_vth_scale=float(k), cases=["E"], **c))
    return out


def _step1_rows() -> pd.DataFrame:
    """Step-1 candidates of all 18 classes: new runs (12 classes) and the Case D grid runs of the
    loose-fill classes (Case E with the guard off is the same controller as Case D)."""
    o_new = RC.read("T_e1")
    o_loose = RC.read("T_cd").assign(case="E", guard=False, guard_k=0.0)
    return RC._with_bri2(pd.concat([o_new, o_loose], ignore_index=True))


def decide_step1() -> dict:
    o = _step1_rows()
    b1, rows1 = RC._decide_e_step(o, ["zeta", "sky_floor"])
    pd.DataFrame(rows1).to_csv(C.OUT / "T_e1_decision.csv", index=False)
    step1 = {k: (v["zeta"], v["sky_floor"]) for k, v in b1.items()}
    s4 = json.loads((S4 / "settings.json").read_text())["e_step1"]
    for k in s4:      # identical data and rule: the loose-fill classes must reproduce Stage 4
        assert tuple(s4[k]) == tuple(step1[k]), (k, s4[k], step1[k])
    C.save_settings(e_step1={k: list(v) for k, v in step1.items()})
    return step1


def decide_step2() -> None:
    s = C.load_settings()
    step1 = {k: tuple(v) for k, v in s["e_step1"].items()}
    o1 = _step1_rows()
    o2 = RC._with_bri2(pd.concat([RC.read("T_e2"), pd.read_csv(R3 / "T_e2_loose.csv")], ignore_index=True))
    keep = []
    for key, (z, a) in step1.items():
        r, f, p = key.split("/")
        keep.append(o1[(o1.ripeness == r) & (o1.fill == f) & (o1.packing == p) & (o1.zeta == z) & (o1.sky_floor == a)])
    o = pd.concat(keep + [o2], ignore_index=True)
    b2, rows2 = RC._decide_e_step(o, ["guard_k"])
    pd.DataFrame(rows2).to_csv(C.OUT / "T_e2_decision.csv", index=False)
    sched = {k: step1[k][0] for k in step1}
    floor = {k: step1[k][1] for k in step1}
    guard = {k: b2[k]["guard_k"] for k in step1}
    s4 = json.loads((S4 / "settings.json").read_text())
    for k in s4["guard_classes"]:
        assert s4["guard_classes"][k] == guard[k], (k, s4["guard_classes"][k], guard[k])
    C.save_settings(schedule=sched, floor_classes=floor, guard_classes=guard)
    print(json.dumps({k: (sched[k], floor[k], guard[k]) for k in sched}, indent=1))


def check_kimp() -> None:
    """Contact-stiffness check of rule DR1 as a verification (RV15): the stiffness is not changed."""
    df = RC.read("K")
    g = df.groupby(["case", "kimp"]).agg(E=("total_impact_energy", "mean"), N=("n_impacts", "mean"),
                                           R=("rms_accel", "mean"))
    lv = sorted(df["kimp"].unique())
    rows = []
    for k0, k1 in zip(lv[:-1], lv[1:]):
        row = {"kimp": k0, "kimp_doubled": k1}
        ok = True
        for c in ("A", "E"):
            a, b = g.loc[(c, k0)], g.loc[(c, k1)]
            dE = abs(b.E - a.E) / a.E * 100 if a.E > 0 else float("nan")
            dN = abs(b.N - a.N) / a.N * 100 if a.N > 0 else float("nan")
            dR = abs(b.R - a.R) / a.R * 100
            row.update({f"dE_{c}": dE, f"dN_{c}": dN, f"dR_{c}": dR})
            ok &= (dE < 5.0) and (dN < 5.0) and (dR < 1.0)
        row["pass"] = ok
        rows.append(row)
    t = pd.DataFrame(rows)
    t.to_csv(C.OUT / "K_decision.csv", index=False)
    print(t)


def main() -> int:
    part = sys.argv[1] if len(sys.argv) > 1 else "all"
    setup()
    if part in ("tune", "all"):
        C.execute("T_dref", tasks_dref_all(), procs=2, log_every=100)
        C.execute("T_e1", tasks_e1_other(), procs=2, log_every=300)
        step1 = decide_step1()
        C.execute("T_e2", tasks_e2_other(step1), procs=2, log_every=100)
        decide_step2()
        print("ROUND3_TUNE_DONE", flush=True)
    if part in ("eval", "eval1", "all"):
        C.execute("K", C.tasks_kimp_r2(), procs=2, log_every=10)
        check_kimp()
        C.execute("S2", C.tasks_s2(), procs=2, log_every=60)
        C.execute("S2G", C.tasks_s2_guard_r2(), procs=2, log_every=60)
        print("ROUND3_EVAL1_DONE", flush=True)
    if part in ("eval", "eval2", "all"):
        C.execute("S3a", C.tasks_s3a(), procs=2, log_every=100)
        C.execute("S3b", C.tasks_s3b(), procs=2)
        C.execute("S3c", C.tasks_s3c(), procs=2, log_every=200)
        C.execute("S3d", C.tasks_s3d(), procs=2, log_every=40)
        C.execute("S3dS", C.tasks_s3d_sweep(), procs=2, log_every=50)
        C.execute("S3e", C.tasks_s3e_r2(), procs=2, log_every=27)
        import xcheck                          # solver cross-check with history NRMSE (rule DR13)
        xcheck.main()
        print("ROUND3_DONE", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
