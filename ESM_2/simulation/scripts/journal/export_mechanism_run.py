"""Re-run the representative Round 3 run of Fig. 5 for Cases A, D and E and export its time histories.

Scenario: Class D road, 20 km/h, 50 % payload, fully ripe fruit, partly filled crate, loose fill, seed 3004
(Stage 2 evaluation seed), with the Round 3 settings. Run from the 'simulation' folder:
    FRUITCRATE_ROUND=3 python scripts/journal/export_mechanism_run.py
Writes figure_data/mech_<case>.csv and figure_data/mech_events_<case>.csv.
"""
import os
import sys
from pathlib import Path

os.environ.setdefault("FRUITCRATE_ROUND", "3")
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from fruitcrate import campaign as C          # noqa: E402
from fruitcrate.simulate import build_road, run  # noqa: E402

SPEC = dict(stage="S2", road="D", speed=20.0, payload=0.5, ripeness="FR", fill="partial", packing="loose", seed=3004)
COLS = ["t", "zr", "ap", "rel_disp", "rel_vel", "travel", "cs", "guard_active"]


def main() -> None:
    out = ROOT / "figure_data"
    out.mkdir(exist_ok=True)
    settings = C.load_settings()
    for case in ("A", "D", "E"):
        cfg = C.make_cfg({**SPEC, "case": case}, settings)
        res = run(cfg, road=build_road(cfg))
        ts = res.timeseries
        ts[[c for c in COLS if c in ts.columns]].to_csv(out / f"mech_{case}.csv", index=False)
        res.events.to_csv(out / f"mech_events_{case}.csv", index=False)
        m = res.metrics
        print(case, "total impact energy %.6f J, impacts %d" % (m["total_impact_energy"], m["n_impacts"]))


if __name__ == "__main__":
    main()
