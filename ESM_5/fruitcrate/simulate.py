"""Discrete-time co-simulation loop (Section 3.13).

Timing (control period T = 2 ms, sensor period 1 ms):

    tick k at t_k = k T:
      1. the controller reads the latest 1 kHz measurement (sample at t_k) and
         computes cs_cmd[k] (estimators already updated at 1 kHz);
      2. the actuator applies the command of tick k-1 (one-period computation
         delay, zero-order hold), maps it through the current map and lets cs
         follow the first-order lag analytically within the tick;
      3. the plant (Eq. 1-8) is integrated from t_k to t_k + T with
         scipy.integrate.solve_ivp (LSODA by default, rtol 1e-6, atol 1e-9,
         max_step 0.5 ms), outputs at the 1 kHz sample instants, and terminal
         event functions for contact-gap closure on both sides. At a closure
         the time, vrel = zf' - zp' and E = 1/2 mf vrel^2 (Eq. 30) are
         recorded and integration restarts from the event state; that side is
         then watched for re-opening (also a terminal event) before it is
         re-armed, so closures on the opposite side and re-closures are found;
         with the unilateral fruit support, landings on the packing after a
         lift-off are a third event side (side code 0);
      4. each new sample is passed through the sensor models and estimators.

Cases A and B (passive) use the same loop, so all cases share the same
numerical treatment. Run-in: the road starts at x = 0 at t = 0, total time is
t_runin + run_length / v, and the first t_runin seconds are excluded from all
metrics.
"""
from __future__ import annotations

import dataclasses
import json
import math
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Sequence

import numpy as np
import pandas as pd
from scipy.integrate import solve_ivp

from .actuator import PassiveDamper, SemiActiveActuator, control_power
from .controllers import case_zeta, make_controller
from .metrics import bri, compute_metrics
from .fastint import auto_step, integrate_tick, pack_params
from .model import make_contact_events, make_rhs, plant_params
from .params import CODE_VERSION, G, ScenarioConfig
from .road import RoadProfile, synthesize_road
from .sensors import Measurement, SensorSuite


@dataclass
class RunResult:
    """Outputs of one run."""

    name: str
    config: ScenarioConfig
    metadata: dict[str, Any]
    timeseries: pd.DataFrame
    events: pd.DataFrame
    metrics: dict[str, Any]
    runtime_s: float
    road: RoadProfile | None = field(default=None, repr=False)

    def save(self, out_dir: str | Path) -> dict[str, Path]:
        """Write time histories and impact table as Parquet, metadata + metrics
        + parameters as JSON (Section 3.22)."""
        out = Path(out_dir)
        out.mkdir(parents=True, exist_ok=True)
        paths = {"timeseries": out / f"{self.name}_timeseries.parquet",
                 "events": out / f"{self.name}_impacts.parquet",
                 "meta": out / f"{self.name}_meta.json"}
        self.timeseries.to_parquet(paths["timeseries"], engine="pyarrow", index=False)
        self.events.to_parquet(paths["events"], engine="pyarrow", index=False)
        blob = {"metadata": self.metadata, "metrics": self.metrics,
                "parameters": self.config.to_dict()}
        paths["meta"].write_text(json.dumps(blob, indent=2, default=_json_default))
        return paths


def _json_default(o: Any) -> Any:
    if isinstance(o, (np.floating, np.integer)):
        return o.item()
    if isinstance(o, float) and not math.isfinite(o):
        return None
    return str(o)


def build_road(cfg: ScenarioConfig) -> RoadProfile:
    """Road realisation for a scenario (seeded by cfg.seed)."""
    return synthesize_road(cfg.road, cfg.seed, cfg.road.speed * cfg.t_total)


def _integrate_tick(rhs: Any, args: tuple, t0: float, y0: np.ndarray,
                    t_eval: np.ndarray, out: np.ndarray, ev: dict[str, Any],
                    armed: dict[str, bool], cfg: ScenarioConfig, mf: float,
                    impacts: list[tuple[float, int, float, float]],
                    stats: dict[str, int]) -> np.ndarray:
    """Integrate one control tick with terminal contact events.

    Fills ``out`` (len(t_eval) x 8) with the states at t_eval and returns the
    state at t_eval[-1]. Appends closures to ``impacts`` as
    (t, side, vrel, energy), side = +1 top / -1 bottom / 0 landing.
    """
    sp = cfg.solver
    t, y = t0, y0
    t_end = t_eval[-1]
    filled = 0
    n_eval = t_eval.size
    while True:
        if t_end - t < 1e-12:
            out[filled:] = y
            return y
        events = [ev["close_top"] if armed["top"] else ev["open_top"],
                  ev["close_bot"] if armed["bot"] else ev["open_bot"]]
        if "land" in ev:
            events.append(ev["land"] if armed["land"] else ev["lift"])
        sol = solve_ivp(rhs, (t, t_end), y, method=sp.method, t_eval=t_eval[filled:],
                        args=args, events=events, rtol=sp.rtol, atol=sp.atol,
                        max_step=sp.max_step)
        stats["nfev"] += sol.nfev
        stats["calls"] += 1
        n = len(sol.t)          # may be an empty list if an event precedes all outputs
        if n:
            out[filled:filled + n] = np.asarray(sol.y).T
            filled += n
        if sol.status == 0:
            if filled != n_eval:
                raise RuntimeError("solver finished without reaching all output times")
            return out[-1].copy()
        if sol.status != 1:
            raise RuntimeError(f"solve_ivp failed at t={t:.6f}: {sol.message}")
        hits = [i for i in range(len(events)) if sol.t_events[i].size]
        idx = min(hits, key=lambda i: float(sol.t_events[i][0]))
        te = float(sol.t_events[idx][0])
        ye = np.array(sol.y_events[idx][0])
        side = ("top", "bot", "land")[idx]
        if armed[side]:
            vrel = float(ye[7] - ye[6])
            impacts.append((te, (1, -1, 0)[idx], vrel, 0.5 * mf * vrel * vrel))
            armed[side] = False
        else:
            armed[side] = True
        stats["events"] += 1
        t, y = te, ye


def run(cfg: ScenarioConfig, road: RoadProfile | None = None,
        out_dir: str | Path | None = None) -> RunResult:
    """Simulate one scenario/case; optionally save results."""
    wall0 = time.perf_counter()
    road = build_road(cfg) if road is None else road
    pp = plant_params(cfg)
    rhs = make_rhs(pp, road.make_zr_of_t())
    ev = make_contact_events(pp.gap, pp.dst if pp.uni else None)
    fs_s, f_ctrl = cfg.sensors.fs, cfg.controller.f_ctrl
    ratio = int(round(fs_s / f_ctrl))
    if abs(ratio - fs_s / f_ctrl) > 1e-9 or ratio < 1:
        raise ValueError("sensor rate must be an integer multiple of the control rate")
    tick = 1.0 / f_ctrl
    n_ticks = int(round(cfg.t_total / tick))
    n_samp = n_ticks * ratio + 1
    t_s = np.arange(n_samp) / fs_s

    fac = dict(cfg.plant)
    sp_true = cfg.sensors
    if "noise" in fac:
        k_n = fac["noise"]
        sp_true = dataclasses.replace(sp_true, accel_sigma=sp_true.accel_sigma * k_n,
                                      travel_sigma=sp_true.travel_sigma * k_n,
                                      current_sigma=sp_true.current_sigma * k_n)
    sensors = SensorSuite(sp_true, n_samp, cfg.seed, pp.mp)
    ctrl = make_controller(cfg, sensors.loadcell_mp, sensors.a_fs, sensors.t_fs)
    dp = cfg.damper
    dp_true = dataclasses.replace(dp, tau_a=dp.tau_a * fac["tau_a"]) if "tau_a" in fac else dp
    act: SemiActiveActuator | PassiveDamper
    if ctrl.semi_active:
        act = SemiActiveActuator(dp_true, tick, c_init=dp.cmin, pwm_lost=cfg.pwm_lost)
    else:
        act = PassiveDamper(ctrl.c)  # type: ignore[attr-defined]
    semi = ctrl.semi_active
    cmin, crange, imax, inv_p = dp.cmin, dp.cmax - dp.cmin, dp.imax, 1.0 / dp.p_exp

    Y = np.zeros((n_samp, 8))
    ACC = np.zeros((n_samp, 4))
    CS = np.zeros(n_samp)
    CMD = np.zeros(n_samp)
    CUR = np.zeros(n_samp)
    MEAS = np.zeros((n_samp, 4))
    MPH = np.full(n_samp, np.nan)
    FLG = np.zeros((n_samp, 3), dtype=bool)
    impacts: list[tuple[float, int, float, float]] = []
    stats = {"nfev": 0, "calls": 0, "events": 0}
    d0 = 0.0
    armed = {"top": d0 < pp.gap, "bot": d0 > -pp.gap, "land": False}

    def log_sample(j: int, y: np.ndarray, args: tuple) -> Measurement:
        tj = float(t_s[j])
        der = rhs(tj, y, *args)
        cs = act.value(tj)
        if semi:
            r = (cs - cmin) / crange
            i = imax * (r ** inv_p) if r > 0.0 else 0.0
        else:
            i = 0.0
        ACC[j] = der[4:8]
        CS[j] = cs
        CUR[j] = i
        m = sensors.sample(j, tj, float(der[6]), float(der[5]), float(y[2] - y[1]), i)
        MEAS[j] = (m.ap, m.av, m.travel, m.current)
        ctrl.on_sample(m)
        return m

    y = np.zeros(8)
    Y[0] = y
    meas = log_sample(0, y, (act.c_now, act.c_now, 0.0, 0.0))
    seg = np.zeros((ratio, 8))
    fast = cfg.solver.method.upper() == "RK4"
    if fast:
        P = pack_params(pp)
        zgrid = np.ascontiguousarray(road.z, dtype=np.float64)
        zscale = road.speed / road.dx
        h_rk = cfg.solver.rk4_h if cfg.solver.rk4_h > 0.0 else auto_step(pp)
        armed_a = np.array([1 if armed["top"] else 0, 1 if armed["bot"] else 0, 0], dtype=np.int64)
        acc_seg = np.zeros((ratio, 4))
        imp_buf = np.zeros((256, 4))
        nimp = np.zeros(1, dtype=np.int64)
        dts = 1.0 / fs_s
        stats["rk4_h"] = h_rk
    for k in range(n_ticks):
        j0 = k * ratio
        tk = float(t_s[j0])
        cmd = ctrl.command(tk, meas)
        args = act.begin_tick(tk, cmd)
        CMD[j0:j0 + ratio] = cmd
        MPH[j0:j0 + ratio] = ctrl.mp_hat
        FLG[j0:j0 + ratio] = (ctrl.flag_shock, ctrl.flag_guard, ctrl.flag_fault)
        if fast:
            nimp[0] = 0
            integrate_tick(y, tk, ratio, dts, h_rk, args[0], args[1], args[2], args[3],
                           P, zgrid, zscale, armed_a, seg, acc_seg, imp_buf, nimp)
            if nimp[0]:
                if nimp[0] > imp_buf.shape[0]:
                    raise RuntimeError("impact buffer overflow in one control tick")
                for row in imp_buf[:nimp[0]]:
                    impacts.append((float(row[0]), int(row[1]), float(row[2]), float(row[3])))
                stats["events"] += int(nimp[0])
            Y[j0 + 1:j0 + ratio + 1] = seg
            ACC[j0 + 1:j0 + ratio + 1] = acc_seg
            for jj in range(1, ratio + 1):
                j = j0 + jj
                tj = float(t_s[j])
                cs = act.value(tj)
                if semi:
                    r = (cs - cmin) / crange
                    i = imax * (r ** inv_p) if r > 0.0 else 0.0
                else:
                    i = 0.0
                CS[j] = cs
                CUR[j] = i
                yj = seg[jj - 1]
                meas = sensors.sample(j, tj, float(acc_seg[jj - 1, 2]), float(acc_seg[jj - 1, 1]),
                                      float(yj[2] - yj[1]), i)
                MEAS[j] = (meas.ap, meas.av, meas.travel, meas.current)
                ctrl.on_sample(meas)
        else:
            y = _integrate_tick(rhs, args, tk, y, t_s[j0 + 1:j0 + ratio + 1], seg, ev,
                                armed, cfg, pp.mf, impacts, stats)
            Y[j0 + 1:j0 + ratio + 1] = seg
            for jj in range(1, ratio + 1):
                meas = log_sample(j0 + jj, seg[jj - 1], args)
        act.end_tick(float(t_s[j0 + ratio]))
    CMD[-1], MPH[-1], FLG[-1] = CMD[-2], MPH[-2], FLG[-2]

    rel = Y[:, 3] - Y[:, 2]
    travel = Y[:, 2] - Y[:, 1]
    vdmp = Y[:, 6] - Y[:, 5]
    fd = CS * vdmp
    power = np.asarray(control_power(CUR, dp)) if semi else np.zeros(n_samp)
    zr_s = road.zr_at_t(t_s)
    # Tyre contact monitor (Chapter 3 assumption 3): the linear tyre is kept,
    # but lift-off is flagged where the dynamic tyre force kt (zt - zr)
    # (positive = tension, i.e. unloading relative to static) exceeds the
    # static wheel load W0, so that the total tyre force would be tensile.
    w0 = (pp.mt + pp.mv + pp.mp + pp.mf) * G
    f_tire = pp.kt * (Y[:, 0] - zr_s)
    ts = pd.DataFrame({
        "t": t_s, "zr": zr_s,
        "zt": Y[:, 0], "zv": Y[:, 1], "zp": Y[:, 2], "zf": Y[:, 3],
        "vt": Y[:, 4], "vv": Y[:, 5], "vp": Y[:, 6], "vf": Y[:, 7],
        "at": ACC[:, 0], "av": ACC[:, 1], "ap": ACC[:, 2], "af": ACC[:, 3],
        "rel_disp": rel, "rel_vel": Y[:, 7] - Y[:, 6], "travel": travel,
        "cs": CS, "cs_cmd": CMD, "fd": fd, "fd_power": fd * vdmp,
        "current": CUR, "power": power,
        "ap_meas": MEAS[:, 0], "av_meas": MEAS[:, 1], "travel_meas": MEAS[:, 2],
        "current_meas": MEAS[:, 3], "mp_hat": MPH,
        "shock_mode": FLG[:, 0], "guard_active": FLG[:, 1], "fault_mode": FLG[:, 2],
        "tire_force_dyn": f_tire, "tire_liftoff": f_tire > w0,
    })
    imp = np.array(impacts, dtype=float).reshape(-1, 4)
    events = pd.DataFrame({"t": imp[:, 0], "side": imp[:, 1].astype(int),
                           "vrel": imp[:, 2], "energy": imp[:, 3]})
    events["counted"] = (events["t"] >= cfg.solver.t_runin) & \
        (events["vrel"].abs() >= cfg.fruit.v_det)
    f = cfg.fruit
    metrics = compute_metrics(
        {c: ts[c].to_numpy() for c in ("t", "ap", "av", "rel_disp", "travel",
                                       "current", "power", "fd_power",
                                       "tire_force_dyn")},
        {"t": imp[:, 0], "vrel": imp[:, 2], "energy": imp[:, 3]},
        road.events, t_runin=cfg.solver.t_runin, fs=fs_s, mf=f.mf, kc=f.kc,
        cc=f.cc, eth=f.eth, smax=cfg.platform.smax, v_det=f.v_det, w0=w0)
    if ctrl.semi_active:
        metrics["mp_hat_final"] = float(MPH[-1]) if np.isfinite(MPH[-1]) else float("nan")
        metrics["fault_latched"] = bool(FLG[:, 2].any())
        metrics["shock_fraction"] = float(FLG[:, 0].mean())
        metrics["guard_fraction"] = float(FLG[:, 1].mean())
    runtime = time.perf_counter() - wall0
    metrics["runtime_s"] = runtime
    meta = {
        "name": cfg.run_name(), "case": cfg.case, "seed": cfg.seed,
        "param_hash": cfg.param_hash(), "code_version": CODE_VERSION,
        "scenario": {"stage": cfg.stage, "road_class": cfg.road.road_class,
                     "speed_kmh": cfg.road.speed_kmh, "run_length_m": cfg.road.run_length,
                     "payload_frac": cfg.platform.payload_frac,
                     "ripeness": f.ripeness, "fill": f.fill, "packing": f.packing,
                     "pwm_lost": cfg.pwm_lost},
        "zeta": case_zeta(cfg), "loadcell_mp": sensors.loadcell_mp, "mp_true": pp.mp,
        "solver": {"method": cfg.solver.method, "rtol": cfg.solver.rtol,
                   "atol": cfg.solver.atol, "max_step": cfg.solver.max_step,
                   "solve_ivp_calls": stats["calls"], "nfev": stats["nfev"],
                   "event_restarts": stats["events"]},
        "road": {"dn": road.dn, "n_components": int(road.n.size), "dx": road.dx,
                 "events": [e.__dict__ for e in road.events]},
        "runtime_s": runtime,
    }
    res = RunResult(cfg.run_name(), cfg, meta, ts, events, metrics, runtime, road)
    if out_dir is not None:
        res.save(out_dir)
    return res


def run_cases(cfg: ScenarioConfig, cases: Sequence[str] = ("A", "B", "C", "D", "E"),
              out_dir: str | Path | None = None, verbose: bool = False) -> dict[str, RunResult]:
    """Run several cases on the SAME road realisation and fill BRI (Eq. 31),
    which is defined in every run because of the resolution floor E0."""
    road = build_road(cfg)
    res: dict[str, RunResult] = {}
    for c in cases:
        r = run(cfg.updated(case=c), road=road, out_dir=None)
        res[c] = r
        if verbose:
            print(f"  case {c}: {r.runtime_s:6.1f} s wall-clock")
    if "A" in res:
        ma = res["A"].metrics
        for r in res.values():
            m = r.metrics
            e0 = m["e0_floor"]
            m["bri"] = bri(m["total_impact_energy"], ma["total_impact_energy"], e0)
            m["bri_m2"] = bri(m["impact_energy_sq_sum"], ma["impact_energy_sq_sum"], e0 * e0)
    if out_dir is not None:
        for r in res.values():
            r.save(out_dir)
    return res


def kimp_convergence(cfg: ScenarioConfig, factor: float = 2.0) -> dict[str, float]:
    """Repeat a run with kimp multiplied by ``factor`` (numerical-stiffness
    convergence helper). Returns key metrics of both runs and relative changes."""
    road = build_road(cfg)
    r1 = run(cfg, road=road)
    r2 = run(cfg.updated(fruit={"kimp": cfg.fruit.kimp * factor}), road=road)
    out: dict[str, float] = {}
    for k in ("rms_accel", "total_impact_energy", "max_impact_energy",
              "n_impacts", "peak_rel_disp"):
        a, b = float(r1.metrics[k]), float(r2.metrics[k])
        out[f"{k}_base"] = a
        out[f"{k}_x{factor:g}"] = b
        out[f"{k}_rel_change"] = abs(b - a) / abs(a) if a != 0 else float("nan")
    return out
