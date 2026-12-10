"""Simulation campaign of Chapter 3 (Sections 3.14-3.15, decision rules of Sections 3.15.1-3.15.2).

Three rounds are defined. Round 1 is the first campaign (bilateral fruit support,
clipped on-off skyhook, stiff guard; results/campaign_r1). Round 2 is the
revised design of Section 3.15.2 (unilateral fruit support, skyhook with an
off-state floor, soft predictive guard, multi-condition tuning, fresh
evaluation seeds; results/campaign_r2). Round 3 is the final design of
Section 3.15.3 (60 mm free stroke) evaluated on new seeds (rules RV12-RV15;
results/campaign_r3). The round is selected with the environment variable
FRUITCRATE_ROUND (default 3).

Each *task* is one scenario on one road realization (seed) with a list of
cases; the road and the sensor-noise sequences are shared by the cases of a
task, as Chapter 3 requires for paired comparisons. Tasks are executed in
parallel worker processes; each finished task appends its rows to a CSV file
so that an interrupted stage resumes where it stopped. Every row records the
computation time of its run, and every stage records its wall-clock time.
"""
from __future__ import annotations

import csv
import json
import math
import os
import time
from dataclasses import replace
from multiprocessing import Pool
from pathlib import Path
from typing import Any, Iterable

import numpy as np

from .params import (DEFAULT_SCHEDULE, FruitParams, PlatformParams, RoadParams, ScenarioConfig,
                     VehicleParams, fragility_classes)
from .simulate import build_road, run

ROUND = int(os.environ.get("FRUITCRATE_ROUND", "3"))
OUT = Path(__file__).resolve().parents[1] / "results" / f"campaign_r{ROUND}"
if os.environ.get("FRUITCRATE_OUT"):
    OUT = Path(os.environ["FRUITCRATE_OUT"])          # e.g. the exploratory Stage 4 of Round 2
SETTINGS = OUT / "settings.json"

# Decision rule DR2 (Round 1) and rule RV7 (Round 2): seeds
if ROUND == 1:
    TRAIN_SEEDS = (1, 2, 3)
    KIMP_SEEDS = tuple(range(101, 111))
    S1_SEEDS = (1001, 1002, 1003)
    EVAL_SEEDS = (1001, 1002, 1003, 1004, 1005)
    MC_SEED0 = 3001
elif ROUND == 2:
    TRAIN_SEEDS = (1, 2)
    KIMP_SEEDS = tuple(range(201, 211))
    S1_SEEDS = (2001, 2002, 2003)
    EVAL_SEEDS = (2001, 2002, 2003, 2004, 2005)
    MC_SEED0 = 5001
else:                                                   # Round 3, rule RV14
    TRAIN_SEEDS = (1, 2)
    KIMP_SEEDS = tuple(range(301, 311))
    S1_SEEDS = ()
    EVAL_SEEDS = (3001, 3002, 3003, 3004, 3005)
    MC_SEED0 = 6001
# Round 2 training conditions (rule RV4): Latin square over road x speed x payload
TRAIN_LATIN = (("C", 10.0, 0.25), ("C", 20.0, 0.5), ("C", 40.0, 1.0),
               ("D", 10.0, 0.5), ("D", 20.0, 1.0), ("D", 40.0, 0.25),
               ("E", 10.0, 1.0), ("E", 20.0, 0.25), ("E", 40.0, 0.5))
# Round 1 design values, pinned so that the first campaign stays reproducible
ROUND1_DESIGN = {"support": "bilateral", "sky_floor": 0.0, "guard_action": "stiff",
                 "guard_trigger": "predict", "guard_vth_scale": 1.0, "guard_horizon": 0.020,
                 "guard_travel_frac": 0.0, "accel_range_g": 2.0, "fault_ignore_saturation": False}

ROW_KEYS = ("rms_accel", "peak_accel", "peak_accel_pothole", "peak_accel_hump", "peak_accel_all",
            "vdv_wk", "fruit_dose_exploratory", "rms_rel_disp", "peak_rel_disp", "n_impacts",
            "total_impact_energy", "max_impact_energy", "impact_energy_sq_sum", "e0_floor",
            "n_gt_0.0001J", "n_gt_0.001J", "n_gt_0.01J", "n_gt_0.1J", "n_gt_1J", "eth",
            "n_above_threshold", "energy_above_threshold", "rms_travel", "peak_travel",
            "n_bumpstop", "settling_pothole", "settling_hump", "rms_current", "peak_current",
            "control_energy", "min_damper_power", "tire_liftoff_count", "tire_liftoff_time_s",
            "max_tire_unload_ratio", "mp_hat_final", "shock_fraction", "guard_fraction")


# ---------------------------------------------------------------------------
def load_settings() -> dict[str, Any]:
    if SETTINGS.exists():
        return json.loads(SETTINGS.read_text())
    return {}


def save_settings(**kv: Any) -> dict[str, Any]:
    s = load_settings()
    s.update(kv)
    OUT.mkdir(parents=True, exist_ok=True)
    SETTINGS.write_text(json.dumps(s, indent=2))
    return s


def schedule_from_settings(s: dict[str, Any]) -> dict[Any, float]:
    sch: dict[Any, float] = dict(DEFAULT_SCHEDULE)
    for key, z in s.get("schedule", {}).items():
        sch[tuple(key.split("/"))] = float(z)
    return sch


def make_cfg(spec: dict[str, Any], settings: dict[str, Any]) -> ScenarioConfig:
    """Scenario configuration from a task spec and the campaign settings.

    Case ``Ex`` is Case E told the opposite ripeness extreme (MG <-> FR; PR -> FR)
    by the operator (rule RV9); the plant keeps the true class."""
    reported = None
    if spec.get("case") == "Ex":
        rip = spec.get("ripeness", "FR")
        reported = ({"MG": "FR", "PR": "FR", "FR": "MG"}[rip], spec.get("fill", "partial"),
                    spec.get("packing", "loose"))
        spec = {**spec, "case": "E"}
    fr = dict(ripeness=spec.get("ripeness", "FR"), fill=spec.get("fill", "partial"),
              packing=spec.get("packing", "loose"))
    for k in ("mf", "kc_override", "gap_override", "cc_override", "eth_override"):
        if spec.get(k) is not None:
            fr[k] = float(spec[k])
    fr["kimp"] = float(spec.get("kimp", settings.get("kimp", 2.0e5)))
    fr["support"] = str(spec.get("support", settings.get("support", "unilateral")))
    road = dict(road_class=spec.get("road", "D"), speed_kmh=float(spec.get("speed", 20.0)),
                run_length=float(spec.get("run_length", 300.0)),
                washboard=bool(spec.get("washboard", False)))
    plat = dict(payload_frac=float(spec.get("payload", 0.5)),
                fs_nominal=float(spec.get("fs", settings.get("fs", 3.0))))
    if "smax" in settings:
        plat["smax"] = float(settings["smax"])
    elif ROUND < 3:
        plat["smax"] = 0.040                            # Rounds 1-2: 40 mm free stroke
    ctrl = dict(zeta_B=float(spec.get("zeta_B", settings.get("zeta_B", 0.3))),
                zeta_C=float(spec.get("zeta_CD", settings.get("zeta_CD", 0.7))),
                zeta_D=float(spec.get("zeta_CD", settings.get("zeta_CD", 0.7))),
                guard=bool(spec.get("guard", True)),
                schedule=schedule_from_settings(settings), class_schedules=False)
    for k in ("sky_floor", "guard_vth_scale", "guard_horizon", "guard_travel_frac"):
        if k in spec or k in settings:
            ctrl[k] = float(spec.get(k, settings.get(k)))
    for k in ("guard_action", "guard_trigger"):
        if k in spec or k in settings:
            ctrl[k] = str(spec.get(k, settings.get(k)))
    if "fault_ignore_saturation" in settings:
        ctrl["fault_ignore_saturation"] = bool(settings["fault_ignore_saturation"])
    sens = {}
    if "accel_range_g" in settings:
        sens["accel_range_g"] = float(settings["accel_range_g"])
    if "travel_range" in settings:
        sens["travel_range"] = float(settings["travel_range"])
    elif ROUND < 3:
        sens["travel_range"] = 0.040
    if "floor_classes" in settings and "sky_floor" not in spec and spec.get("case", "E") == "E":
        phi = reported or (fr["ripeness"], fr["fill"], fr["packing"])
        ctrl["sky_floor"] = float(settings["floor_classes"].get("/".join(phi), ctrl.get("sky_floor", 0.5)))
    if "guard_classes" in settings and "guard" not in spec and spec.get("case", "E") == "E":
        # Round 2 schedule: the guard is enabled per fragility class (rule RV5)
        phi = reported or (fr["ripeness"], fr["fill"], fr["packing"])
        k = float(settings["guard_classes"].get("/".join(phi), 1.0))
        if spec.get("guard_toggle"):
            k = 0.0 if k > 0.0 else 1.0
        ctrl["guard"] = k > 0.0
        if k > 0.0:
            ctrl["guard_vth_scale"] = k
    if reported is not None:
        ctrl["phi_reported"] = reported
    damp = dict(tau_a=float(spec.get("tau_a", 0.010)))
    veh = {k: float(spec[k]) for k in ("mt", "mv", "kt", "kv", "cv") if spec.get(k) is not None}
    plant = tuple((k, float(v)) for k, v in sorted(spec.get("plant", {}).items()))
    cfg = ScenarioConfig(case=spec.get("case", "E"), stage=spec.get("stage", "S2"),
                         seed=int(spec["seed"]), zeta_override=spec.get("zeta"),
                         plant=plant)
    cfg = cfg.updated(fruit=fr, road=road, platform=plat, controller=ctrl, damper=damp,
                      vehicle=veh, sensors=sens, solver={"method": spec.get("method", "RK4")})
    return cfg


def _row(spec: dict[str, Any], case: str, res) -> dict[str, Any]:
    m = res.metrics
    row = {k: v for k, v in spec.items() if k not in ("cases", "plant")}
    for k, v in spec.get("plant", {}).items():
        row[f"plant_{k}"] = v
    row["case"] = case
    row["zeta_used"] = res.metadata.get("zeta")
    for k in ROW_KEYS:
        v = m.get(k, float("nan"))
        row[k] = float(v) if v is not None else float("nan")
    ev = res.events
    e = ev.loc[ev["counted"], "energy"].to_numpy(dtype=float)
    row["impact_energies"] = json.dumps([float(f"{x:.6g}") for x in e])
    row["runtime_s"] = res.runtime_s
    row["param_hash"] = res.metadata.get("param_hash")
    return row


def run_task(args: tuple[dict[str, Any], dict[str, Any]]) -> list[dict[str, Any]]:
    """Worker: one scenario/seed, several cases on the same road."""
    spec, settings = args
    cfg0 = make_cfg({**spec, "case": spec["cases"][0]}, settings)
    road = build_road(cfg0)
    rows = []
    for c in spec["cases"]:
        cfg = make_cfg({**spec, "case": c}, settings)
        res = run(cfg, road=road)
        rows.append(_row(spec, c, res))
    return rows


def task_key(spec: dict[str, Any]) -> str:
    return json.dumps({k: spec[k] for k in sorted(spec)}, sort_keys=True, default=str)


def execute(stage: str, tasks: list[dict[str, Any]], settings: dict[str, Any] | None = None,
            procs: int = 2, log_every: int = 50) -> Path:
    """Run tasks (resumable), append rows to results/campaign_r<round>/<stage>.csv."""
    OUT.mkdir(parents=True, exist_ok=True)
    settings = load_settings() if settings is None else settings
    path = OUT / f"{stage}.csv"
    done: set[str] = set()
    if path.exists():
        with path.open(newline="") as fh:
            for r in csv.DictReader(fh):
                done.add(r["task_key"])
    todo = [t for t in tasks if task_key(t) not in done]
    n_runs = sum(len(t["cases"]) for t in todo)
    t0 = time.time()
    print(f"[{stage}] {len(tasks)} tasks, {len(todo)} to do ({n_runs} runs)", flush=True)
    header = None
    if path.exists():
        with path.open(newline="") as fh:
            header = next(csv.reader(fh), None)
    k = 0
    runs_done = 0
    with Pool(procs) as pool, path.open("a", newline="") as fh:
        writer = None
        for spec, rows in pool.imap_unordered(_run_with_spec, [(t, settings) for t in todo]):
            key = task_key(spec)
            for r in rows:
                r["task_key"] = key
            if writer is None:
                fields = header or list(rows[0].keys())
                for r in rows:
                    for f in r:
                        if f not in fields:
                            fields.append(f)
                writer = csv.DictWriter(fh, fieldnames=fields, extrasaction="ignore")
                if header is None:
                    writer.writeheader()
            writer.writerows(rows)
            fh.flush()
            k += 1
            runs_done += len(rows)
            if k % log_every == 0 or k == len(todo):
                el = time.time() - t0
                print(f"[{stage}] {k}/{len(todo)} tasks, {runs_done} runs, {el/60:.1f} min elapsed", flush=True)
    wall = time.time() - t0
    log = OUT / "stage_times.json"
    times = json.loads(log.read_text()) if log.exists() else {}
    prev = times.get(stage, {"wall_s": 0.0, "runs": 0})
    times[stage] = {"wall_s": prev["wall_s"] + wall, "runs": prev["runs"] + runs_done,
                    "procs": procs, "finished": time.strftime("%Y-%m-%d %H:%M:%S")}
    log.write_text(json.dumps(times, indent=2))
    print(f"[{stage}] finished in {wall/60:.1f} min", flush=True)
    return path


def _run_with_spec(args):
    spec, settings = args
    return spec, run_task((spec, settings))


# ---------------------------------------------------------------------------
# Task lists (Table 13 and decision rules DR1-DR13)
# ---------------------------------------------------------------------------
KIMP_LEVELS = (2.0e5, 4.0e5, 8.0e5, 1.6e6, 3.2e6)


def tasks_kimp() -> list[dict[str, Any]]:
    return [dict(stage="K", road="D", speed=20.0, payload=0.5, ripeness="FR", fill="full",
                 packing="liner", kimp=k, fs=3.0, seed=s, cases=["A", "E"])
            for k in KIMP_LEVELS for s in KIMP_SEEDS]


# 2^(8-4) Resolution IV: A road, B speed, C payload, D ripeness; E=BCD, F=ACD, G=ABC, H=ABD
S1_LEVELS = {"road": ("C", "E"), "speed": (10.0, 40.0), "payload": (0.25, 1.0),
             "ripeness": ("MG", "FR"), "fill": ("full", "partial"), "packing": ("liner", "none"),
             "fs": (2.5, 4.0), "tau_a": (0.005, 0.020)}


def s1_design() -> list[dict[str, Any]]:
    combos = []
    for i in range(16):
        a, b, c, d = [(-1 if (i >> k) & 1 == 0 else 1) for k in (3, 2, 1, 0)]
        e, f, g, h = b * c * d, a * c * d, a * b * c, a * b * d
        lv = dict(zip(S1_LEVELS, (a, b, c, d, e, f, g, h)))
        combos.append({k: S1_LEVELS[k][0 if v < 0 else 1] for k, v in lv.items()} | {"combo": i + 1})
    return combos


def tasks_s1() -> list[dict[str, Any]]:
    return [dict(stage="S1", seed=s, cases=list("ABCDE"), zeta_B=0.3, zeta_CD=0.7, **cmb)
            for cmb in s1_design() for s in S1_SEEDS]


TUNE_ROADS = ("C", "D", "E")
ZB_GRID = tuple(np.round(np.arange(0.1, 1.001, 0.1), 2))
Z_GRID = tuple(np.round(np.arange(0.1, 1.201, 0.1), 2))
STAGE2_CLASSES = [(r, f, "loose") for r in ("MG", "PR", "FR") for f in ("partial", "full")]


def tasks_tune_ref() -> list[dict[str, Any]]:
    """Case A references for all 18 classes."""
    return [dict(stage="T", road=rd, speed=20.0, payload=0.5, ripeness=r, fill=f, packing=p,
                 seed=s, cases=["A"])
            for (r, f, p) in fragility_classes() for rd in TUNE_ROADS for s in TRAIN_SEEDS]


def tasks_tune_bd() -> list[dict[str, Any]]:
    out = []
    for (r, f, p) in STAGE2_CLASSES:
        for rd in TUNE_ROADS:
            for s in TRAIN_SEEDS:
                for z in ZB_GRID:
                    out.append(dict(stage="T", road=rd, speed=20.0, payload=0.5, ripeness=r, fill=f,
                                    packing=p, seed=s, zeta=float(z), cases=["B"]))
                for z in Z_GRID:
                    out.append(dict(stage="T", road=rd, speed=20.0, payload=0.5, ripeness=r, fill=f,
                                    packing=p, seed=s, zeta=float(z), cases=["D"]))
    return out


def tasks_tune_e() -> list[dict[str, Any]]:
    return [dict(stage="T", road=rd, speed=20.0, payload=0.5, ripeness=r, fill=f, packing=p,
                 seed=s, zeta=float(z), cases=["E"])
            for (r, f, p) in fragility_classes() for rd in TUNE_ROADS for s in TRAIN_SEEDS
            for z in Z_GRID]


def tasks_tune_dref() -> list[dict[str, Any]]:
    """Case D at the tuned zeta for all 18 classes (peak-acceleration reference of Eq. 18)."""
    return [dict(stage="T", road=rd, speed=20.0, payload=0.5, ripeness=r, fill=f, packing=p,
                 seed=s, cases=["D"])
            for (r, f, p) in fragility_classes() for rd in TUNE_ROADS for s in TRAIN_SEEDS]


def tasks_s2() -> list[dict[str, Any]]:
    out = []
    for rd in ("C", "D", "E"):
        for v in (10.0, 20.0, 30.0, 40.0):
            for s in EVAL_SEEDS:
                for pay in (0.25, 0.5, 1.0):
                    for r in ("MG", "PR", "FR"):
                        for f in ("partial", "full"):
                            out.append(dict(stage="S2", road=rd, speed=v, payload=pay, ripeness=r,
                                            fill=f, packing="loose", seed=s, cases=list("ABCDE")))
                out.append(dict(stage="S2", road=rd, speed=v, payload=0.0, ripeness="MG", fill="full",
                                packing="loose", seed=s, cases=list("ABCDE")))
    return out


def tasks_s2_guard() -> list[dict[str, Any]]:
    return [dict(stage="S2G", road=rd, speed=v, payload=pay, ripeness="FR", fill="partial",
                 packing="loose", seed=s, guard=False, cases=["E"])
            for rd in ("C", "D", "E") for v in (10.0, 20.0, 30.0, 40.0)
            for pay in (0.25, 0.5, 1.0) for s in EVAL_SEEDS]


MC_SCENARIOS = {
    "MC1": dict(road="D", speed=20.0, payload=0.5, ripeness="FR", fill="partial"),
    "MC2": dict(road="E", speed=20.0, payload=1.0, ripeness="FR", fill="partial"),
    "MC3": dict(road="C", speed=40.0, payload=0.25, ripeness="PR", fill="full"),
    "MC4": dict(road="D", speed=20.0, payload=0.5, ripeness="MG", fill="full", washboard=True),
}
VEH_RANGES = {"mt": (35.0, 50.0), "mv": (170.0, 500.0), "kv": (40.0e3, 90.0e3),
              "cv": (1200.0, 3500.0), "kt": (170.0e3, 240.0e3)}


def _plausible(v: dict[str, float]) -> bool:
    fv = math.sqrt(v["kv"] / v["mv"]) / (2 * math.pi)
    zv = v["cv"] / (2 * math.sqrt(v["kv"] * v["mv"]))
    fw = math.sqrt((v["kt"] + v["kv"]) / v["mt"]) / (2 * math.pi)
    return (1.5 <= fv <= 3.5 and 0.15 <= zv <= 0.40 and 8.0 <= fw <= 15.0
            and 0.07 <= v["mt"] / v["mv"] <= 0.30)


def mc_sample(i: int) -> dict[str, Any]:
    rng = np.random.default_rng([MC_SEED0, i])
    while True:
        v = {k: float(rng.uniform(*r)) for k, r in VEH_RANGES.items()}
        if _plausible(v):
            break
    plant = {k: float(rng.uniform(0.85, 1.15)) for k in ("ks", "mf", "kc", "cc", "gap")}
    plant["tau_a"] = float(rng.uniform(0.5, 2.0))      # 5-20 ms around the assumed 10 ms
    plant["noise"] = float(rng.uniform(0.5, 2.0))
    return {**v, "plant": plant}


def tasks_s3a() -> list[dict[str, Any]]:
    out = []
    for name, sc in MC_SCENARIOS.items():
        for i in range(200):
            out.append(dict(stage="S3a", mc=name, sample=i, packing="loose", seed=MC_SEED0 + i,
                            cases=list("BCDE"), **sc, **mc_sample(i)))
    return out


def tasks_s3b() -> list[dict[str, Any]]:
    return [dict(stage="S3b", road="D", speed=20.0, payload=0.5, ripeness=r, fill=f, packing=p,
                 seed=s, cases=list("ABCDE"))
            for p in ("none", "loose", "liner") for r in ("MG", "FR") for f in ("partial", "full")
            for s in EVAL_SEEDS]


SWEEP = tuple(np.round(np.arange(0.05, 1.0001, 0.05), 2))


def tasks_s3c() -> list[dict[str, Any]]:
    return [dict(stage="S3c", road=rd, speed=20.0, payload=0.5, ripeness=r, fill=f, packing="loose",
                 seed=s, zeta=float(z), cases=["D"])
            for z in SWEEP for r in ("MG", "PR", "FR") for f in ("partial", "full")
            for rd in ("C", "D", "E") for s in EVAL_SEEDS]


PROBE_NOMINAL = {"banana": dict(mf=1.2, kc=9.0e3, gap=6.0e-3),
                 "tomato": dict(mf=0.10, kc=9.0e3, gap=6.0e-3)}


def nearest_class(kc: float, gap: float) -> tuple[str, str, str]:
    best, bd = None, float("inf")
    for (r, f, p) in fragility_classes():
        fp = FruitParams(ripeness=r, fill=f, packing=p)
        dist = abs(math.log(kc / fp.kc)) + abs(math.log(gap / fp.gap))
        if dist < bd - 1e-12:
            best, bd = (r, f, p), dist
    return best  # type: ignore[return-value]


def _probe_spec(com: str, km: float, kk: float, kg: float) -> dict[str, Any]:
    nom = PROBE_NOMINAL[com]
    mf, kc, gap = nom["mf"] * km, nom["kc"] * kk, nom["gap"] * kg
    r, f, p = nearest_class(kc, gap)
    return dict(commodity=com, f_mf=km, f_kc=kk, f_gap=kg, mf=mf, kc_override=kc, gap_override=gap,
                ripeness=r, fill=f, packing=p)


def tasks_s3d() -> list[dict[str, Any]]:
    out = []
    for com in PROBE_NOMINAL:
        for km in (0.5, 1.0, 2.0):
            for kk in (0.5, 1.0, 2.0):
                for kg in (0.5, 1.0, 2.0):
                    for s in EVAL_SEEDS[:3]:
                        out.append(dict(stage="S3d", road="D", speed=20.0, payload=0.5, seed=s,
                                        cases=list("ABCDE"), **_probe_spec(com, km, kk, kg)))
    return out


def tasks_s3d_sweep() -> list[dict[str, Any]]:
    return [dict(stage="S3dS", road="D", speed=20.0, payload=0.5, seed=s, zeta=float(z), cases=["D"],
                 **_probe_spec(com, 1.0, 1.0, 1.0))
            for com in PROBE_NOMINAL for z in SWEEP for s in EVAL_SEEDS]


XCHECK = [dict(road="D", speed=20.0, payload=0.5, ripeness="FR", fill="partial"),
          dict(road="E", speed=40.0, payload=1.0, ripeness="MG", fill="full"),
          dict(road="C", speed=10.0, payload=0.25, ripeness="PR", fill="partial")]


def tasks_xcheck() -> list[dict[str, Any]]:
    return [dict(stage="X", packing="loose", seed=EVAL_SEEDS[0], method=m, cases=["A", "E"], scen=i + 1, **sc)
            for i, sc in enumerate(XCHECK) for m in ("RK4", "LSODA")]


# ---------------------------------------------------------------------------
# Round 2 (revised design, Section 3.15.2, rules RV1-RV10)
# ---------------------------------------------------------------------------
R2_ZETA = (0.3, 0.5, 0.7, 0.9, 1.1)
R2_FLOOR = (0.0, 0.25, 0.5, 0.75)
R2_PRELIM = {"zeta_B": 0.5, "zeta_CD": 0.5, "sky_floor": 0.5}   # Stage 1 settings (rule RV6)


def _train_conditions():
    for rd, v, pay in TRAIN_LATIN:
        for s in TRAIN_SEEDS:
            yield dict(road=rd, speed=v, payload=pay, seed=s)


def tasks_kimp_r2() -> list[dict[str, Any]]:
    return [dict(stage="K", road="D", speed=20.0, payload=0.5, ripeness="FR", fill="full",
                 packing="liner", kimp=k, seed=s, cases=["A", "E"])
            for k in KIMP_LEVELS for s in KIMP_SEEDS]


def tasks_s1_r2() -> list[dict[str, Any]]:
    return [dict(stage="S1", seed=s, cases=list("ABCDE"), **R2_PRELIM, **cmb)
            for cmb in s1_design() for s in S1_SEEDS]


def tasks_tune_ref_r2() -> list[dict[str, Any]]:
    return [dict(stage="T", ripeness=r, fill=f, packing=p, cases=["A"], **c)
            for (r, f, p) in fragility_classes() for c in _train_conditions()]


def tasks_tune_b_r2() -> list[dict[str, Any]]:
    return [dict(stage="T", ripeness=r, fill=f, packing=p, zeta=float(z), cases=["B"], **c)
            for (r, f, p) in STAGE2_CLASSES for c in _train_conditions() for z in ZB_GRID]


def tasks_tune_cd_r2() -> list[dict[str, Any]]:
    return [dict(stage="T", ripeness=r, fill=f, packing=p, zeta=float(z), sky_floor=float(a),
                 cases=["D"], **c)
            for (r, f, p) in STAGE2_CLASSES for c in _train_conditions()
            for z in R2_ZETA for a in R2_FLOOR]


def tasks_tune_dref_r2() -> list[dict[str, Any]]:
    return [dict(stage="T", ripeness=r, fill=f, packing=p, cases=["D"], **c)
            for (r, f, p) in fragility_classes() for c in _train_conditions()]


R2_GUARD_K = (0.0, 4.0, 2.0, 1.0)   # vth(phi) multiplier; 0 = guard off (rule RV5)


def tasks_tune_e1_r2() -> list[dict[str, Any]]:
    """Step 1 of rule RV5: (zeta, alpha) per class with the guard off."""
    return [dict(stage="T", ripeness=r, fill=f, packing=p, zeta=float(z), sky_floor=float(a), guard=False,
                 guard_k=0.0, cases=["E"], **c)
            for (r, f, p) in fragility_classes() for c in _train_conditions()
            for z in R2_ZETA for a in R2_FLOOR]


def tasks_tune_e2_r2(step1: dict[str, tuple[float, float]]) -> list[dict[str, Any]]:
    """Step 2 of rule RV5: guard multiplier k per class at the step-1 (zeta, alpha)."""
    out = []
    for (r, f, p) in fragility_classes():
        z, a = step1["/".join((r, f, p))]
        for c in _train_conditions():
            for k in R2_GUARD_K[1:]:
                out.append(dict(stage="T", ripeness=r, fill=f, packing=p, zeta=float(z), sky_floor=float(a),
                                guard=True, guard_k=float(k), guard_vth_scale=float(k), cases=["E"], **c))
    return out


def tasks_s2_guard_r2() -> list[dict[str, Any]]:
    """Case E with its guard toggled against the schedule, fully ripe fruit, both fills (rule RV8)."""
    return [dict(stage="S2G", road=rd, speed=v, payload=pay, ripeness="FR", fill=f,
                 packing="loose", seed=s, guard_toggle=True, cases=["E"])
            for f in ("partial", "full") for rd in ("C", "D", "E") for v in (10.0, 20.0, 30.0, 40.0)
            for pay in (0.25, 0.5, 1.0) for s in EVAL_SEEDS]


def tasks_s3e_r2() -> list[dict[str, Any]]:
    """Value of the fragility information (rule RV9): Case E told the wrong ripeness class."""
    out = []
    for rd in ("C", "D", "E"):
        for v in (10.0, 20.0, 40.0):
            for r in ("MG", "FR"):
                for f in ("partial", "full"):
                    for s in EVAL_SEEDS[:3]:
                        out.append(dict(stage="S3e", road=rd, speed=v, payload=0.5, ripeness=r, fill=f,
                                        packing="loose", seed=s, cases=["A", "D", "E", "Ex"]))
    return out
