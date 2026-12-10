"""Analysis of the exploratory Stage 4 (travel-budget sensitivity) of Round 2.

Writes results/campaign_r2_s4/analysis_s4.json.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
os.environ.setdefault("FRUITCRATE_ROUND", "2")
os.environ["FRUITCRATE_OUT"] = str(ROOT / "results" / "campaign_r2_s4")
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import numpy as np                       # noqa: E402
import pandas as pd                      # noqa: E402

import analyze_campaign as AC            # noqa: E402

OUT = AC.OUT
KEYS = AC.KEYS


def main() -> int:
    s = json.loads((OUT / "settings.json").read_text())
    df = AC.with_bri(pd.read_csv(OUT / "S4E.csv"), KEYS)
    w = AC.wide(df, KEYS, "bri")
    wp = AC.wide(df, KEYS, "peak_accel")
    wr = AC.wide(df, KEYS, "rms_accel")
    res = {"settings": {k: s[k] for k in ("fs", "kimp", "smax", "zeta_B", "zeta_CD", "sky_floor", "schedule",
                                          "floor_classes", "guard_classes")},
           "n_runs": int(len(df))}
    res["gm_bri"] = {c: AC.gm(w[c]) for c in "ABCDE"}
    res["impact_free_share"] = {c: float((df[df.case == c].n_impacts == 0).mean()) for c in "ABCDE"}
    res["bumpstop_share"] = {c: float((df[df.case == c].n_bumpstop > 0).mean()) for c in "ABCDE"}
    res["mean_travel_mm"] = {c: float(1e3 * df[df.case == c].peak_travel.mean()) for c in "ABCDE"}
    res["E_vs_D"] = AC.paired(np.log(w.E / w.D).to_numpy(), "E vs D")
    res["E_vs_B"] = AC.paired(np.log(w.E / w.B).to_numpy(), "E vs B")
    res["D_vs_B"] = AC.paired(np.log(w.D / w.B).to_numpy(), "D vs B")
    res["E_vs_A"] = AC.paired(np.log(w.E / w.A).to_numpy(), "E vs A")
    res["peak_E_vs_D"] = AC.paired(np.log(wp.E / wp.D).to_numpy(), "peak E vs D")
    res["rms_E_vs_D"] = AC.paired(np.log(wr.E / wr.D).to_numpy(), "RMS E vs D")
    cls = []
    for (r, f), m in w.groupby(level=["ripeness", "fill"]):
        mp = wp.loc[m.index]
        cls.append({"ripeness": r, "fill": f, **AC.paired(np.log(m.E / m.D).to_numpy(), f"E vs D {r} {f}"),
                    "peak": AC.paired(np.log(mp.E / mp.D).to_numpy(), "peak"),
                    "gm_bri": {c: AC.gm(m[c]) for c in "ABCDE"}})
    res["by_class"] = cls
    res["computation"] = AC.computation()
    res["E_vs_D_by_factor"] = AC.by_factor(df[df.payload > 0], "E", "D")
    (OUT / "analysis_s4.json").write_text(json.dumps(res, indent=1, default=float))
    print("wrote", OUT / "analysis_s4.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
