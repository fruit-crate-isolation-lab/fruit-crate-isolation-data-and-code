"""Isolation cases A-E, estimators and supervisor (Section 3.13, Eq. 14-19).

Case A  rigid stage (ks_A = 5e6 N/m, cs_A = 2e4 N s/m), no control
Case B  passive stage, cs = 2 zeta_B sqrt(ks mp_nom)
Case C  clipped on-off skyhook, fixed c_on = 2 zeta_C sqrt(ks mp_nom)       (Eq. 14)
          cs = c_on if vp (vp - vv) > 0 else cmin
Case D  as C with c_on = sat(2 zeta_D sqrt(ks m_hat)), m_hat from RLS     (Eq. 15-17)
Case E  as D with zeta = zeta(phi) (schedule, Eq. 18) + relative-motion guard (Eq. 19)

Estimators run at the 1 kHz sensor rate; the control law runs at 500 Hz.

* Absolute velocities: leaky (band-limited) integration of measured
  acceleration, 1/(s + wh) with wh = 2 pi 0.3 Hz, Tustin discretisation.
* Relative velocity across the damper: filtered derivative of measured
  travel, s/(tau s + 1) with 1/(2 pi tau) = 30 Hz, Tustin discretisation.
* RLS (Eq. 16-17), scalar, forgetting factor lambda:
      regression  m_hat a_k = -ks dzs_k - Fd_est,k
      update only when |a_k| > 0.5 m/s^2, bounded to +/-30 % of the load-cell
      reading, initialised from the load-cell reading. Fd_est uses the
      controller's internal model of the actuator (delay + lag) times the
      estimated relative velocity. Fruit and bump-stop forces are neglected
      in the regression (fruit mass 0.3 kg vs mp >= 25 kg).
* Fruit observer (Case E): integrates Eq. 1 and 6 in relative coordinates,
      d'' = -Fc(d, d')/mf - zp''_meas,
  with the class-phi parameters, driven by the MEASURED platform acceleration.
  Guard: if a constant-acceleration prediction closes the gap within
  Th = 20 ms with |d'| > vth(phi), command cmax and hold it for Th.

Supervisor (Cases C-E): shock mode when |bed accel| > 1.5 g (hold 0.3 s:
travel-limiting rule, cmax if |dzs| > 0.6 smax and moving outward, otherwise
the normal law); sensor fault (any of zp'', zv'', dzs stuck > 50 ms or out of
range) latches fixed mid-range damping (cmin + cmax)/2; commanded cs is rate
limited to 1.5e6 N s/m per s. The hardware fail-safe ``pwm_lost`` is applied
in the actuator (i = 0 -> cs = cmin regardless of software).
"""
from __future__ import annotations

import math
from typing import Any, Callable, Iterable, Sequence

import numpy as np

from .params import G, ScenarioConfig
from .sensors import Measurement


# ---------------------------------------------------------------------------
# Building blocks
# ---------------------------------------------------------------------------
class VelocityEstimator:
    """Leaky integration of accelerations and filtered travel derivative."""

    def __init__(self, fs: float, hp_corner: float, deriv_lp: float) -> None:
        dt = 1.0 / fs
        k = 2.0 / dt
        wh = 2.0 * math.pi * hp_corner
        self._ai = (k - wh) / (k + wh)
        self._bi = 1.0 / (k + wh)
        tau = 1.0 / (2.0 * math.pi * deriv_lp)
        self._ad = (2.0 * tau - dt) / (2.0 * tau + dt)
        self._bd = 2.0 / (2.0 * tau + dt)
        self.vp = 0.0
        self.vv = 0.0
        self.vrel = 0.0
        self._ap_prev = 0.0
        self._av_prev = 0.0
        self._tr_prev: float | None = None

    def update(self, m: Measurement) -> None:
        self.vp = self._ai * self.vp + self._bi * (m.ap + self._ap_prev)
        self.vv = self._ai * self.vv + self._bi * (m.av + self._av_prev)
        self._ap_prev, self._av_prev = m.ap, m.av
        if self._tr_prev is None:
            self._tr_prev = m.travel
        self.vrel = self._ad * self.vrel + self._bd * (m.travel - self._tr_prev)
        self._tr_prev = m.travel


class RLSMassEstimator:
    """Scalar recursive least squares with forgetting (Eq. 16-17)."""

    def __init__(self, m0: float, lam: float, p0: float, a_min: float,
                 bound: float) -> None:
        self.theta = float(m0)
        self.P = float(p0)
        self.lam = lam
        self.a_min = a_min
        self.lo = (1.0 - bound) * m0
        self.hi = (1.0 + bound) * m0
        self.n_updates = 0

    def update(self, a: float, y: float) -> float:
        """Regressor a (measured accel), target y = -ks dzs - Fd_est."""
        if abs(a) > self.a_min:
            pa = self.P * a
            denom = self.lam + a * pa
            gain = pa / denom
            self.theta += gain * (y - a * self.theta)
            self.P = (self.P - gain * pa) / self.lam
            self.theta = min(max(self.theta, self.lo), self.hi)
            self.n_updates += 1
        return self.theta


class FruitObserver:
    """Onboard fruit model driven by measured platform acceleration (Eq. 19).

    With ``unilateral=True`` it uses the unilateral packing support of the
    revised plant (the fruit can separate from the packing and land again)."""

    def __init__(self, mf: float, kc: float, cc: float, gap: float, kimp: float,
                 dt: float, substeps: int = 4, unilateral: bool = False) -> None:
        self.mf, self.kc, self.cc, self.gap, self.kimp = mf, kc, cc, gap, kimp
        self.uni = unilateral
        self.wf = mf * G
        self.dst = mf * G / kc if unilateral else 0.0
        self.h = dt / substeps
        self.n = substeps
        self.d = 0.0
        self.dd = 0.0

    def _fpack(self, d: float, dd: float) -> float:
        f = self.kc * d + self.cc * dd
        if self.uni and (d >= self.dst or f > self.wf):
            f = self.wf
        return f

    def _acc(self, d: float, dd: float, ap: float) -> float:
        fc = self._fpack(d, dd)
        if d > self.gap:
            fc += self.kimp * (d - self.gap)
        elif d < -self.gap:
            fc += self.kimp * (d + self.gap)
        return -fc / self.mf - ap

    def update(self, ap: float) -> None:
        """Advance one sensor period (semi-implicit Euler substeps)."""
        d, dd, h = self.d, self.dd, self.h
        for _ in range(self.n):
            dd += h * self._acc(d, dd, ap)
            d += h * dd
        self.d, self.dd = d, dd

    def unloaded(self, frac: float) -> bool:
        """True when the estimated packing force is below frac x mf g
        (fruit close to lift-off, or airborne)."""
        return self.wf - self._fpack(self.d, self.dd) < frac * self.wf

    def predict_closure(self, ap: float, horizon: float,
                        h: float = 5e-4) -> tuple[bool, float]:
        """Predict closure within ``horizon`` with ap held constant.

        Returns (closes, relative velocity at closure). If the gap is already
        closed, no new closure is predicted.
        """
        d, dd, gap = self.d, self.dd, self.gap
        if abs(d) >= gap:
            return (False, 0.0)
        mf, dst = self.mf, self.dst
        airborne = self.uni and d > dst
        t = 0.0
        while t < horizon:
            dd += h * (-self._fpack(d, dd) / mf - ap)
            d += h * dd
            t += h
            if abs(d) >= gap:
                return (True, dd)
            if self.uni:
                if airborne and d <= dst:
                    return (True, dd)          # predicted landing on the packing
                airborne = d > dst
        return (False, 0.0)


class Supervisor:
    """Shock mode, latched sensor-fault detection and rate limit."""

    def __init__(self, cfg: ScenarioConfig, tick: float, a_fs: float,
                 t_fs: float) -> None:
        cp, dp = cfg.controller, cfg.damper
        self.cmin, self.cmax = dp.cmin, dp.cmax
        self.c_mid = 0.5 * (dp.cmin + dp.cmax)
        self.dc_max = dp.rate_limit * tick
        self.shock_level = cp.shock_g * G
        self.shock_hold = cp.shock_hold
        self.travel_lim = cp.shock_travel_frac * cfg.platform.smax
        self.stuck_time = cp.fault_stuck_time
        self.ignore_sat = cp.fault_ignore_saturation
        self.a_fs, self.t_fs = a_fs, t_fs
        self.shock_until = -1.0
        self.fault = False
        self.fault_time: float | None = None
        self._last: list[float | None] = [None, None, None]
        self._t_change = [0.0, 0.0, 0.0]
        self.c_prev: float | None = None

    def observe(self, m: Measurement) -> None:
        """Run at sensor rate: shock trigger and fault detection."""
        if abs(m.av) > self.shock_level:
            self.shock_until = m.t + self.shock_hold
        vals = (m.ap, m.av, m.travel)
        fs = (self.a_fs, self.a_fs, self.t_fs)
        for idx, (v, lim) in enumerate(zip(vals, fs)):
            if not math.isfinite(v) or abs(v) > lim:
                self._set_fault(m.t)
            if self._last[idx] is None or v != self._last[idx] or (self.ignore_sat and abs(v) >= lim):
                self._last[idx] = v
                self._t_change[idx] = m.t
            elif m.t - self._t_change[idx] > self.stuck_time:
                self._set_fault(m.t)

    def _set_fault(self, t: float) -> None:
        if not self.fault:
            self.fault = True
            self.fault_time = t

    def shock(self, t: float) -> bool:
        return t < self.shock_until

    def finalize(self, c: float) -> float:
        """Fault override, rate limit and saturation of the command."""
        if self.fault:
            c = self.c_mid
        if self.c_prev is not None:
            c = min(max(c, self.c_prev - self.dc_max), self.c_prev + self.dc_max)
        c = min(max(c, self.cmin), self.cmax)
        self.c_prev = c
        return c


# ---------------------------------------------------------------------------
# Controllers
# ---------------------------------------------------------------------------
class Controller:
    """Common interface. ``on_sample`` at 1 kHz, ``command`` at 500 Hz."""

    semi_active = False

    def __init__(self) -> None:
        self.mp_hat = float("nan")
        self.flag_shock = False
        self.flag_guard = False
        self.flag_fault = False

    def on_sample(self, m: Measurement) -> None:
        return None

    def command(self, t: float, m: Measurement) -> float:
        raise NotImplementedError


class PassiveController(Controller):
    """Cases A and B: fixed damping coefficient."""

    def __init__(self, c: float) -> None:
        super().__init__()
        self.c = float(c)

    def command(self, t: float, m: Measurement) -> float:
        return self.c


class SkyhookController(Controller):
    """Case C (Eq. 14) and base class for D, E: estimators + supervisor."""

    semi_active = True

    def __init__(self, cfg: ScenarioConfig, loadcell_mp: float, zeta: float,
                 a_fs: float, t_fs: float) -> None:
        super().__init__()
        cp, dp = cfg.controller, cfg.damper
        self.cfg = cfg
        self.cmin, self.cmax = dp.cmin, dp.cmax
        self.ks = cfg.platform.ks
        self.smax = cfg.platform.smax
        self.zeta = zeta
        self.tick = 1.0 / cp.f_ctrl
        self.est = VelocityEstimator(cfg.sensors.fs, cp.hp_corner, cp.deriv_lp)
        self.sup = Supervisor(cfg, self.tick, a_fs, t_fs)
        self.loadcell_mp = loadcell_mp
        self.c_on_fixed = self._sat(2.0 * zeta * math.sqrt(self.ks * cfg.platform.mp_nominal))
        # internal actuator model (delay + lag) for the damper-force estimate
        self._cmd_hist: list[float] = [dp.cmin] * max(dp.delay_ticks, 0)
        self._c_est = dp.cmin
        self._lag = math.exp(-self.tick / dp.tau_a) if dp.tau_a > 0 else 0.0

    def _sat(self, c: float) -> float:
        return min(max(c, self.cmin), self.cmax)

    def on_sample(self, m: Measurement) -> None:
        self.est.update(m)
        self.sup.observe(m)

    def c_on(self, t: float, m: Measurement) -> float:
        return self.c_on_fixed

    def law(self, t: float, m: Measurement) -> float:
        """Clipped on-off skyhook (Eq. 14/15)."""
        vp, vrel = self.est.vp, self.est.vrel
        con = self.c_on(t, m)
        if vp * vrel > 0.0:
            return con
        fl = self.cfg.controller.sky_floor
        return max(self.cmin, fl * con) if fl > 0.0 else self.cmin

    def command(self, t: float, m: Measurement) -> float:
        c = self.law(t, m)
        self.flag_shock = self.sup.shock(t)
        if self.flag_shock:
            if abs(m.travel) > self.sup.travel_lim and m.travel * self.est.vrel > 0.0:
                c = self.cmax
        c = self.sup.finalize(c)
        self.flag_fault = self.sup.fault
        # advance internal actuator model by one tick
        if self._cmd_hist:
            self._cmd_hist.append(c)
            applied = self._cmd_hist.pop(0)
        else:
            applied = c
        self._c_est = applied + (self._c_est - applied) * self._lag
        return c

    @property
    def fd_est(self) -> float:
        return self._c_est * self.est.vrel


class AdaptiveSkyhookController(SkyhookController):
    """Case D (Eq. 15-17): c_on from the RLS payload estimate."""

    def __init__(self, cfg: ScenarioConfig, loadcell_mp: float, zeta: float,
                 a_fs: float, t_fs: float) -> None:
        super().__init__(cfg, loadcell_mp, zeta, a_fs, t_fs)
        cp = cfg.controller
        self.rls = RLSMassEstimator(loadcell_mp, cp.rls_lambda, cp.rls_p0,
                                    cp.rls_a_min, cp.rls_bound)
        self.mp_hat = loadcell_mp

    def c_on(self, t: float, m: Measurement) -> float:
        y = -self.ks * m.travel - self.fd_est
        self.mp_hat = self.rls.update(m.ap, y)
        return self._sat(2.0 * self.zeta * math.sqrt(self.ks * self.mp_hat))


class FragilityController(AdaptiveSkyhookController):
    """Case E: zeta(phi) schedule + relative-motion guard (Eq. 18-19)."""

    def __init__(self, cfg: ScenarioConfig, loadcell_mp: float, zeta: float,
                 a_fs: float, t_fs: float) -> None:
        super().__init__(cfg, loadcell_mp, zeta, a_fs, t_fs)
        f, cp = reported_fruit(cfg), cfg.controller
        self.obs = FruitObserver(f.mf, f.kc, f.cc, f.gap, f.kimp, 1.0 / cfg.sensors.fs,
                                 unilateral=f.support == "unilateral")
        self.th = cp.guard_horizon
        self.vth = cp.guard_vth[f.ripeness] * cp.guard_vth_scale
        self.guard_until = -1.0
        self.n_guard = 0

    def on_sample(self, m: Measurement) -> None:
        super().on_sample(m)
        self.obs.update(m.ap)

    def law(self, t: float, m: Measurement) -> float:
        c = super().law(t, m)
        if not self.cfg.controller.guard:
            self.flag_guard = False
            return c
        cp = self.cfg.controller
        if cp.guard_trigger == "unload":
            trig = self.obs.unloaded(cp.guard_unload)
        else:
            closes, v = self.obs.predict_closure(m.ap, self.th)
            trig = closes and abs(v) > self.vth
        if trig and t >= self.guard_until:
            self.guard_until = t + self.th
            self.n_guard += 1
        self.flag_guard = t < self.guard_until
        if not self.flag_guard:
            return c
        if cp.guard_action == "soft":
            if cp.guard_travel_frac > 0.0 and abs(m.travel) > cp.guard_travel_frac * self.smax:
                self.flag_guard = False
                return c
            return self.cmin
        return self.cmax


def reported_fruit(cfg: ScenarioConfig):
    """Fruit class as known to the Case E controller (the operator's selection)."""
    rep = cfg.controller.phi_reported
    if rep is None:
        return cfg.fruit
    import dataclasses
    r, fl, pk = rep
    return dataclasses.replace(cfg.fruit, ripeness=r, fill=fl, packing=pk, kc_override=None,
                               cc_override=None, gap_override=None)


def schedule_zeta(cfg: ScenarioConfig) -> float:
    """zeta(phi) for Case E; full-phi keys take precedence over (ripeness, fill)."""
    f = reported_fruit(cfg)
    sch = cfg.controller.schedule
    if (f.ripeness, f.fill, f.packing) in sch:
        return float(sch[(f.ripeness, f.fill, f.packing)])  # type: ignore[index]
    return float(sch[(f.ripeness, f.fill)])


def case_zeta(cfg: ScenarioConfig) -> float:
    """Damping ratio used by the case (override first)."""
    if cfg.zeta_override is not None:
        return float(cfg.zeta_override)
    cp = cfg.controller
    return {"A": float("nan"), "B": cp.zeta_B, "C": cp.zeta_C, "D": cp.zeta_D,
            "E": schedule_zeta(cfg) if cfg.case == "E" else float("nan")}[cfg.case]


def make_controller(cfg: ScenarioConfig, loadcell_mp: float, a_fs: float,
                    t_fs: float) -> Controller:
    """Factory for Cases A-E."""
    p = cfg.platform
    if cfg.case == "A":
        return PassiveController(p.cs_rigid)
    zeta = case_zeta(cfg)
    if cfg.case == "B":
        return PassiveController(2.0 * zeta * math.sqrt(p.ks * p.mp_nominal))
    if cfg.case == "C":
        return SkyhookController(cfg, loadcell_mp, zeta, a_fs, t_fs)
    if cfg.case == "D":
        return AdaptiveSkyhookController(cfg, loadcell_mp, zeta, a_fs, t_fs)
    if cfg.case == "E":
        cp = cfg.controller
        if cp.class_schedules:
            f = reported_fruit(cfg)
            key = (f.ripeness, f.fill, f.packing)
            ch: dict[str, Any] = {}
            if key in cp.floor_schedule:
                ch["sky_floor"] = float(cp.floor_schedule[key])
            if key in cp.guard_schedule:
                k = float(cp.guard_schedule[key])
                ch["guard"] = cp.guard and k > 0.0
                if k > 0.0:
                    ch["guard_vth_scale"] = k
            if ch:
                import dataclasses
                cfg = dataclasses.replace(cfg, controller=dataclasses.replace(cp, **ch))
        return FragilityController(cfg, loadcell_mp, zeta, a_fs, t_fs)
    raise ValueError(f"unknown case {cfg.case!r}")


# ---------------------------------------------------------------------------
# Tuning helpers (slow; not run by the demo)
# ---------------------------------------------------------------------------
def tune_passive(base: ScenarioConfig,
                 zetas: Sequence[float] = tuple(np.round(np.arange(0.1, 1.01, 0.1), 2)),
                 seeds: Sequence[int] | None = None,
                 metric: str = "rms_accel") -> tuple[float, list[dict[str, Any]]]:
    """Grid-search zeta_B for minimum mean ``metric`` (Case B).

    Returns (best zeta_B, table of {zeta, metric mean}).
    """
    from .simulate import run   # local import avoids a circular import

    seeds = [base.seed] if seeds is None else list(seeds)
    table: list[dict[str, Any]] = []
    for z in zetas:
        vals = [run(base.updated(case="B", zeta_override=float(z), seed=s)).metrics[metric]
                for s in seeds]
        table.append({"zeta_B": float(z), metric: float(np.mean(vals))})
    best = min(table, key=lambda r: r[metric])["zeta_B"]
    return best, table


def optimize_schedule(base: ScenarioConfig,
                      classes: Iterable[tuple[str, str, str]] | None = None,
                      zeta_grid: Sequence[float] = tuple(np.round(np.arange(0.1, 1.201, 0.1), 2)),
                      train_seeds: Sequence[int] = (1, 2, 3),
                      peak_factor: float = 1.10,
                      travel_limit: float | None = None,
                      progress: Callable[[str], None] | None = None,
                      ) -> tuple[dict[tuple[str, str, str], float], list[dict[str, Any]]]:
    """Offline schedule design (Eq. 18): for each fragility class phi choose
    zeta minimising mean BRI over training seeds subject to
    mean peak event acceleration <= peak_factor x Case D, and
    peak stage travel <= travel_limit (default smax, i.e. no bump-stop strike).

    BRI (Eq. 31) uses Case A on the same seed and the resolution floor E0, so
    it is defined on every seed; seeds on which neither case has an impact give
    BRI = 1 and do not separate the candidates, and ties are broken by the mean
    peak relative fruit displacement. If no zeta is feasible the least-violating
    one is chosen and flagged. Slow: (2 + len(zeta_grid)) x seeds runs per class.
    """
    from .metrics import bri as _bri
    from .simulate import run
    from .params import fragility_classes

    classes = list(fragility_classes()) if classes is None else list(classes)
    lim = base.platform.smax if travel_limit is None else travel_limit
    schedule: dict[tuple[str, str, str], float] = {}
    rows: list[dict[str, Any]] = []
    for phi in classes:
        rip, fill, pack = phi
        cfg = base.updated(fruit={"ripeness": rip, "fill": fill, "packing": pack})
        ref_a, ref_d = {}, {}
        for s in train_seeds:
            ref_a[s] = run(cfg.updated(case="A", seed=s)).metrics
            ref_d[s] = run(cfg.updated(case="D", seed=s)).metrics
        peak_d = float(np.mean([ref_d[s]["peak_accel"] for s in train_seeds]))
        cand = []
        for z in zeta_grid:
            bri, reld, peaks, travel = [], [], [], []
            for s in train_seeds:
                m = run(cfg.updated(case="E", seed=s, zeta_override=float(z))).metrics
                bri.append(_bri(m["total_impact_energy"], ref_a[s]["total_impact_energy"],
                                m["e0_floor"]))
                reld.append(m["peak_rel_disp"])
                peaks.append(m["peak_accel"])
                travel.append(m["peak_travel"])
            obj = float(np.mean(bri))
            impact_free = bool(np.allclose(bri, 1.0) and
                               all(ref_a[s]["n_impacts"] == 0 for s in train_seeds))
            viol = max(0.0, float(np.mean(peaks)) / (peak_factor * peak_d) - 1.0) \
                + max(0.0, float(np.max(travel)) / lim - 1.0)
            row = {"ripeness": rip, "fill": fill, "packing": pack, "zeta": float(z),
                   "objective": obj, "impact_free": impact_free,
                   "mean_bri": obj, "mean_peak_rel_disp": float(np.mean(reld)),
                   "mean_peak_accel": float(np.mean(peaks)), "peak_accel_D": peak_d,
                   "max_peak_travel": float(np.max(travel)), "violation": viol,
                   "feasible": viol == 0.0}
            cand.append(row)
            rows.append(row)
            if progress:
                progress(f"{phi} zeta={z:.2f} obj={obj:.4g} feasible={viol == 0.0}")
        feas = [r for r in cand if r["feasible"]]
        best = min(feas, key=lambda r: (r["objective"], r["mean_peak_rel_disp"])) if feas \
            else min(cand, key=lambda r: (r["violation"], r["objective"]))
        best["selected"] = True
        schedule[phi] = best["zeta"]
    return schedule, rows
