"""Solver cross-check (decision rule DR13): compiled RK4 versus reference LSODA.

Three Stage 2 scenarios x Cases A and E, identical road files. Writes
results/campaign_r<round>/X.csv (one row per run, as the other stages) and
results/campaign_r<round>/xcheck_nrmse.json (normalized RMS difference of the platform
acceleration history and scalar-metric differences).
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from fruitcrate import campaign as C          # noqa: E402
from fruitcrate.simulate import build_road, run  # noqa: E402

METRICS = ("rms_accel", "peak_accel", "vdv_wk", "rms_rel_disp", "total_impact_energy", "n_impacts",
           "rms_travel", "control_energy")


def main() -> int:
    s = C.load_settings()
    rows, nr = [], []
    t0 = time.time()
    for i, sc in enumerate(C.XCHECK, 1):
        for case in ("A", "E"):
            spec = dict(stage="X", packing="loose", seed=C.EVAL_SEEDS[0], case=case, scen=i, **sc)
            cfg = C.make_cfg(spec, s)
            road = build_road(cfg)
            res = {}
            for m in ("RK4", "LSODA"):
                r = run(cfg.updated(solver={"method": m}), road=road)
                res[m] = r
                row = C._row({**spec, "method": m, "cases": [case]}, case, r)
                row["task_key"] = f"X{i}{case}{m}"
                rows.append(row)
            a = res["RK4"].timeseries["ap"].to_numpy()
            b = res["LSODA"].timeseries["ap"].to_numpy()
            nrmse = float(np.sqrt(np.mean((a - b) ** 2)) / np.sqrt(np.mean(b ** 2)) * 100)
            md = {}
            for k in METRICS:
                x, y = float(res["RK4"].metrics[k]), float(res["LSODA"].metrics[k])
                md[k] = abs(x - y) / abs(y) * 100 if y else (0.0 if x == 0 else float("inf"))
            nr.append({"scen": i, "case": case, "nrmse_ap_pct": nrmse, "metric_diff_pct": md,
                       "worst_metric_pct": max(md.values()),
                       "runtime_rk4_s": res["RK4"].runtime_s, "runtime_lsoda_s": res["LSODA"].runtime_s,
                       "pass": nrmse < 2.0 and max(md.values()) < 2.0})
            print(nr[-1], flush=True)
    wall = time.time() - t0
    pd.DataFrame(rows).to_csv(C.OUT / "X.csv", index=False)
    (C.OUT / "xcheck_nrmse.json").write_text(json.dumps(nr, indent=1))
    log = C.OUT / "stage_times.json"
    times = json.loads(log.read_text()) if log.exists() else {}
    times["X"] = {"wall_s": wall, "runs": len(rows), "procs": 1, "finished": time.strftime("%Y-%m-%d %H:%M:%S")}
    log.write_text(json.dumps(times, indent=2))
    print("all pass:", all(x["pass"] for x in nr), f"wall {wall:.0f} s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
