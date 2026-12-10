"""Exploratory Stage 4 of Round 2: travel-budget sensitivity (free stroke 60 mm).

Runs in results/campaign_r2_s4/. Tuning follows rules RV4 and RV5 of Round 2 on the six
loose-fill classes; Case E step 1 reuses the Case C/D grid runs per class (Case E with
the guard off is the same controller as Case D); evaluation on the Stage 2 loose-fill
cells with seeds 2001-2002. Not used to judge the engineering targets.

    FRUITCRATE_ROUND=2 python scripts/run_stage4.py
"""
from __future__ import annotations

import json
import os
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
S4 = ROOT / "results" / "campaign_r2_s4"
os.environ.setdefault("FRUITCRATE_ROUND", "2")
os.environ["FRUITCRATE_OUT"] = str(S4)
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import numpy as np                              # noqa: E402
import pandas as pd                             # noqa: E402

from fruitcrate import campaign as C            # noqa: E402
import run_campaign as RC                       # noqa: E402

R2 = ROOT / "results" / "campaign_r2"
SMAX4 = 0.060


def setup() -> None:
    S4.mkdir(parents=True, exist_ok=True)
    if not (S4 / "settings.json").exists():
        s = json.loads((R2 / "settings.json").read_text())
        for k in ("schedule", "floor_classes", "guard_classes", "e_step1"):
            s.pop(k, None)
        s.update(smax=SMAX4, travel_range=SMAX4, stage="S4 travel-budget sensitivity (exploratory)")
        (S4 / "settings.json").write_text(json.dumps(s, indent=2))
    if not (S4 / "T_ref.csv").exists():       # Case A is unaffected by the free stroke
        shutil.copy(R2 / "T_ref.csv", S4 / "T_ref.csv")


def decide_e_from_cd() -> dict:
    o = RC._with_bri2(RC.read("T_cd"))
    o = o.assign(case="E")
    RC.SMAX = SMAX4
    # D references of the peak constraint: the C/D grid runs at the selected common setting
    s = C.load_settings()
    d = o[(o.zeta == s["zeta_CD"]) & (o.sky_floor == s["sky_floor"])]
    d.assign(case="D").to_csv(C.OUT / "T_dref.csv", index=False)
    b1, rows1 = RC._decide_e_step(o, ["zeta", "sky_floor"])
    pd.DataFrame(rows1).to_csv(C.OUT / "T_e1_decision.csv", index=False)
    step1 = {k: (v["zeta"], v["sky_floor"]) for k, v in b1.items()}
    C.save_settings(e_step1={k: list(v) for k, v in step1.items()})
    return step1


def tasks_e2(step1):
    out = []
    for key, (z, a) in step1.items():
        r, f, p = key.split("/")
        for c in C._train_conditions():
            for k in C.R2_GUARD_K[1:]:
                out.append(dict(stage="T", ripeness=r, fill=f, packing=p, zeta=float(z), sky_floor=float(a),
                                guard=True, guard_k=float(k), guard_vth_scale=float(k), cases=["E"], **c))
    return out


def decide_e2_s4() -> None:
    s = C.load_settings()
    step1 = {k: tuple(v) for k, v in s["e_step1"].items()}
    o1 = RC._with_bri2(RC.read("T_cd")).assign(case="E", guard_k=0.0)
    o2 = RC._with_bri2(RC.read("T_e2"))
    keep = []
    for key, (z, a) in step1.items():
        r, f, p = key.split("/")
        keep.append(o1[(o1.ripeness == r) & (o1.fill == f) & (o1.packing == p) & (o1.zeta == z) & (o1.sky_floor == a)])
    o = pd.concat(keep + [o2], ignore_index=True)
    b2, rows2 = RC._decide_e_step(o, ["guard_k"])
    pd.DataFrame(rows2).to_csv(C.OUT / "T_e2_decision.csv", index=False)
    C.save_settings(schedule={k: step1[k][0] for k in step1}, floor_classes={k: step1[k][1] for k in step1},
                    guard_classes={k: b2[k]["guard_k"] for k in step1})


def tasks_eval():
    out = []
    for rd in ("C", "D", "E"):
        for v in (10.0, 20.0, 30.0, 40.0):
            for s in C.EVAL_SEEDS[:2]:
                for pay in (0.25, 0.5, 1.0):
                    for r in ("MG", "PR", "FR"):
                        for f in ("partial", "full"):
                            out.append(dict(stage="S4E", road=rd, speed=v, payload=pay, ripeness=r, fill=f,
                                            packing="loose", seed=s, cases=list("ABCDE")))
    return out


def main() -> int:
    part = sys.argv[1] if len(sys.argv) > 1 else "all"
    setup()
    RC.SMAX = SMAX4
    if part in ("tune", "all"):
        C.execute("T_b", C.tasks_tune_b_r2(), procs=2, log_every=200)
        RC.decide_b2()
        C.execute("T_cd", C.tasks_tune_cd_r2(), procs=2, log_every=300)
        RC.decide_cd2()
        step1 = decide_e_from_cd()
        C.execute("T_e2", tasks_e2(step1), procs=2, log_every=100)
        decide_e2_s4()
        print("STAGE4_TUNE_DONE")
    if part in ("eval", "all"):
        C.execute("S4E", tasks_eval(), procs=2, log_every=100)
        print("STAGE4_DONE")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
