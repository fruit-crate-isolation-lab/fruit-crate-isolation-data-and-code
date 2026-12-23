"""Verification checks (Section 3.20). Run:  python -m fruitcrate.verify

Each check prints the measured values and PASS/FAIL against a fixed
criterion. Exit status is non-zero if any check fails.

1. Static deflection of the linear model under m g on every mass (< 1 %).
2. Energy conservation of the undamped, contact-free model over 5 s
   (drift < 0.1 %); passivity Fd (zp' - zv') >= 0 in a semi-active run.
3. Linear transmissibility |Zp/Zr|, |Zf/Zr|: python-control frequency
   response vs. steady-state time-domain amplitude at 10 frequencies
   0.5-30 Hz (< 2 % everywhere).
4. Solver convergence: max_step, rtol and atol halved; change of RMS
   platform acceleration and cumulative impact energy (< 1 %).
5. Contact-event detection: free fruit with constant velocity (no gravity)
   and dropped under gravity (dedicated test RHS) vs. analytical contact
   velocity (< 1 %); opposite-side re-closure detected.
6. Road generator: Welch PSD of Class D realisations (1000 m and 300 m) vs.
   ISO 8608 target in 0.011-2.83 cycles/m (median ratio 0.85-1.15).
7. Limiting cases: Case A reproduces the quarter car (corr(zp'', zv'') > 0.99,
   RMS ratio within 5 %); a very large gap gives zero gap closures.
8. Independent solvers: compiled RK4 vs. LSODA reference.
9. Unilateral fruit support: free flight at -g once separated, landing
   velocity of a fruit released above the packing vs. sqrt(2 g h) with both
   solvers (< 1 %), and identical responses of the unilateral and bilateral
   models when the fruit never separates.
Checks 1-3 and 5 test the linear structure and the event machinery and use
the bilateral support; all other checks use the study's unilateral support.
Informational (no criterion): kimp x 2 sensitivity, Wk weighting vs. the
ISO 2631-1 tabulated values, natural/modal frequencies.

Checks 4 and 7b use an impact-producing scenario (fully ripe, full fill,
formed liner: gap 0.75 mm) because the demo scenario (partial fill, 6 mm
gap) produces no gap closures with the preliminary parameters.
"""
from __future__ import annotations

import math
import sys
import time
from dataclasses import dataclass, field
from typing import Any, Callable

import numpy as np
from scipy import signal
from scipy.integrate import solve_ivp

from .metrics import wk_analog_gain
from .model import (linear_state_space, make_contact_events, make_rhs,
                    mechanical_energy, modal_frequencies, natural_frequencies,
                    plant_params)
from .params import G, ScenarioConfig, demo_config
from .road import iso8608_psd, synthesize_road
from .simulate import _integrate_tick, build_road, run


@dataclass
class CheckResult:
    name: str
    passed: bool | None          # None = informational
    lines: list[str] = field(default_factory=list)
    data: dict[str, Any] = field(default_factory=dict)
    seconds: float = 0.0


def _tag(ok: bool | None) -> str:
    return "INFO" if ok is None else ("PASS" if ok else "FAIL")


def _ivp_method(s) -> str:
    """solve_ivp method for the direct model checks (the reference LSODA when the run solver is RK4)."""
    return "LSODA" if s.method.upper() == "RK4" else s.method


def check_solvers(impact_base: Any) -> CheckResult:
    """8. Independent solvers: compiled RK4 versus reference LSODA on the same road (DR13 criterion)."""
    cfg = impact_config("E")
    rl = run(cfg.updated(solver={"method": "LSODA"}), road=impact_base.road)
    a = impact_base.timeseries["ap"].to_numpy()
    b = rl.timeseries["ap"].to_numpy()
    nrmse = float(np.sqrt(np.mean((a - b) ** 2)) / np.sqrt(np.mean(b ** 2)) * 100.0)
    lines = [f"impact scenario, Case E: NRMSE of platform acceleration {nrmse:.4f} %"]
    ok = nrmse < 2.0
    for k in ("rms_accel", "peak_accel", "n_impacts", "total_impact_energy", "rms_travel"):
        x, y = float(impact_base.metrics[k]), float(rl.metrics[k])
        d = abs(x - y) / abs(y) * 100.0 if y else (0.0 if x == 0 else float("inf"))
        ok &= d < 2.0
        lines.append(f"{k}: RK4 {x:.6g}  LSODA {y:.6g}  difference {d:.3f} %")
    lines.append(f"runtimes: RK4 {impact_base.runtime_s:.2f} s, LSODA {rl.runtime_s:.2f} s")
    return CheckResult("8. Independent solvers (NRMSE and metric difference < 2 %)", ok, lines)


def linear_config() -> ScenarioConfig:
    """Contact disabled (gap 1 m, kimp 0), no bump stops, fixed Case B cs."""
    return demo_config("B").updated(fruit={"gap_override": 1.0, "kimp": 0.0, "support": "bilateral"},
                                    platform={"bumpstops": False})


def impact_config(case: str = "E", run_length: float = 60.0) -> ScenarioConfig:
    """Demo road/speed/payload with FR, full fill, formed liner (gap 0.75 mm)."""
    return demo_config(case).updated(road={"run_length": run_length},
                                     fruit={"fill": "full", "packing": "liner"})


def _cs_case_b(cfg: ScenarioConfig) -> float:
    p = cfg.platform
    return 2.0 * cfg.controller.zeta_B * math.sqrt(p.ks * p.mp_nominal)


# ---------------------------------------------------------------------------
def check_static() -> CheckResult:
    cfg = linear_config()
    pp = plant_params(cfg)
    cs = _cs_case_b(cfg)
    rhs = make_rhs(pp, lambda t: 0.0)
    grav = np.array([0, 0, 0, 0, G, G, G, G], dtype=float)

    def f(t: float, y: np.ndarray) -> np.ndarray:
        return rhs(t, y, cs, cs, 0.0, 0.0) - grav

    A, *_ = linear_state_space(pp, cs)
    sigma = float(np.min(-np.linalg.eigvals(A).real))
    t_end = max(20.0, 25.0 / sigma)
    s = cfg.solver
    sol = solve_ivp(f, (0.0, t_end), np.zeros(8), method=_ivp_method(s), rtol=s.rtol,
                    atol=s.atol, max_step=s.max_step)
    zt, zv, zp, zf = sol.y[:4, -1]
    m_all = pp.mt + pp.mv + pp.mp + pp.mf
    pairs = {
        "stage  (zp-zv)": (zp - zv, -(pp.mp + pp.mf) * G / pp.ks),
        "packing(zf-zp)": (zf - zp, -pp.mf * G / pp.kc),
        "susp.  (zv-zt)": (zv - zt, -(pp.mv + pp.mp + pp.mf) * G / pp.kv),
        "tyre   (zt-zr)": (zt, -m_all * G / pp.kt),
    }
    lines, ok = [f"integrated to {t_end:.1f} s (slowest decay rate {sigma:.2f} 1/s)"], True
    for k, (sim, ana) in pairs.items():
        err = abs(sim - ana) / abs(ana) * 100.0
        ok &= err < 1.0
        lines.append(f"{k}: sim {sim*1e3:9.4f} mm  analytic {ana*1e3:9.4f} mm  error {err:.4f} %")
    return CheckResult("1. Static deflection (error < 1 %)", ok, lines)


def check_energy() -> CheckResult:
    cfg = demo_config("B").updated(
        vehicle={"cv": 0.0},
        fruit={"gap_override": 1.0, "kimp": 0.0, "cc_override": 0.0, "support": "bilateral"},
        platform={"bumpstops": False})
    pp = plant_params(cfg)
    rhs = make_rhs(pp, lambda t: 0.0)
    y0 = np.array([0.005, 0.02, 0.03, 0.031, 0, 0, 0, 0], dtype=float)
    s = cfg.solver
    t_eval = np.arange(0.0, 5.0 + 1e-12, 1e-3)
    sol = solve_ivp(rhs, (0.0, 5.0), y0, method=_ivp_method(s), t_eval=t_eval,
                    args=(0.0, 0.0, 0.0, 0.0), rtol=s.rtol, atol=s.atol,
                    max_step=s.max_step)
    e = mechanical_energy(pp, sol.y.T)
    drift = float(np.max(np.abs(e - e[0])) / e[0] * 100.0)
    ok = drift < 0.1
    return CheckResult("2a. Energy balance, undamped free vibration 5 s (drift < 0.1 %)", ok,
                       [f"E0 = {e[0]:.6f} J, max |E - E0|/E0 = {drift:.2e} %"])


def check_passivity(res: Any) -> CheckResult:
    ts = res.timeseries
    pw = ts["fd_power"].to_numpy()
    cs = ts["cs"].to_numpy()
    d = res.config.damper
    ok = bool(np.all(pw >= 0.0) and cs.min() >= d.cmin - 1e-9 and cs.max() <= d.cmax + 1e-9)
    return CheckResult(
        "2b. Passivity Fd (zp' - zv') >= 0 at every logged sample (semi-active run)", ok,
        [f"run {res.name}: {pw.size} samples, min Fd*v = {pw.min():.3e} W, "
         f"cs in [{cs.min():.1f}, {cs.max():.1f}] N s/m (limits {d.cmin:.0f}-{d.cmax:.0f})"])


def check_transmissibility(freqs: tuple[float, ...] = (0.5, 1.0, 2.0, 3.0, 4.0, 6.0,
                                                        10.0, 15.0, 22.5, 30.0)) -> CheckResult:
    import control

    cfg = linear_config()
    pp = plant_params(cfg)
    cs = _cs_case_b(cfg)
    A, B, C, D = linear_state_space(pp, cs)
    sysc = control.ss(A, B, C, D)
    f_dense = np.logspace(np.log10(0.3), np.log10(40.0), 400)
    mag_dense = control.frequency_response(sysc, omega=2 * np.pi * f_dense).magnitude[:, 0, :]
    mag_pts = control.frequency_response(sysc, omega=2 * np.pi * np.asarray(freqs)).magnitude[:, 0, :]
    sigma = float(np.min(-np.linalg.eigvals(A).real))
    t_settle = 12.0 / sigma
    s = cfg.solver
    z0 = 0.01
    sim = np.zeros((2, len(freqs)))
    lines = [f"linear model, fixed cs = {cs:.1f} N s/m, Z0 = {z0*1e3:.0f} mm, "
             f"settle {t_settle:.1f} s, lock-in fit over an integer number of periods"]
    ok = True
    for i, fr in enumerate(freqs):
        w = 2 * np.pi * fr
        per = 1.0 / fr
        nper = max(4, int(math.ceil(1.0 / per)))
        t0 = math.ceil(t_settle / per) * per
        t1 = t0 + nper * per
        rhs = make_rhs(pp, lambda t, w=w: z0 * math.sin(w * t))
        t_eval = t0 + np.arange(nper * 64) * (per / 64)
        sol = solve_ivp(rhs, (0.0, t1), np.zeros(8), method=_ivp_method(s), t_eval=t_eval,
                        args=(cs, cs, 0.0, 0.0), rtol=s.rtol, atol=s.atol,
                        max_step=s.max_step)
        X = np.column_stack([np.cos(w * sol.t), np.sin(w * sol.t), np.ones_like(sol.t)])
        for o, idx in enumerate((2, 3)):
            coef, *_ = np.linalg.lstsq(X, sol.y[idx], rcond=None)
            sim[o, i] = math.hypot(coef[0], coef[1]) / z0
        err = np.abs(sim[:, i] - mag_pts[:, i]) / mag_pts[:, i] * 100.0
        ok &= bool(np.all(err < 2.0))
        lines.append(f"f = {fr:5.1f} Hz  |Zp/Zr| sim {sim[0, i]:.5f} ana {mag_pts[0, i]:.5f} "
                     f"err {err[0]:.3f} %   |Zf/Zr| sim {sim[1, i]:.5f} ana {mag_pts[1, i]:.5f} "
                     f"err {err[1]:.3f} %")
    return CheckResult("3. Linear transmissibility, python-control vs time domain (< 2 %)", ok,
                       lines, {"freqs": np.asarray(freqs), "sim": sim, "ana_pts": mag_pts,
                               "f_dense": f_dense, "ana_dense": mag_dense, "cs": cs})


def check_convergence(base: Any | None = None) -> tuple[CheckResult, Any]:
    cfg = impact_config("E")
    road = build_road(cfg)
    r1 = run(cfg, road=road) if base is None else base
    s = cfg.solver
    if s.method.upper() == "RK4":
        from .fastint import auto_step
        from .model import plant_params
        h = s.rk4_h if s.rk4_h > 0 else auto_step(plant_params(cfg))
        cfg2 = cfg.updated(solver={"rk4_h": h / 2})
        head = f"run {r1.name} (impact scenario), compiled RK4 sub-step {h*1e6:.1f} us; refined: halved"
    else:
        cfg2 = cfg.updated(solver={"max_step": s.max_step / 2, "rtol": s.rtol / 2, "atol": s.atol / 2})
        head = (f"run {r1.name} (impact scenario), base max_step {s.max_step*1e3:.2f} ms "
                f"rtol {s.rtol:.0e} atol {s.atol:.0e}; refined: halved")
    r2 = run(cfg2, road=road)
    lines = [head]
    ok = True
    for k in ("rms_accel", "total_impact_energy"):
        a, b = r1.metrics[k], r2.metrics[k]
        ch = abs(b - a) / abs(a) * 100.0 if a else (0.0 if b == 0 else float("inf"))
        ok &= ch < 1.0
        lines.append(f"{k}: base {a:.6g}  refined {b:.6g}  change {ch:.3f} %")
    lines.append(f"(also: n_impacts {r1.metrics['n_impacts']} vs {r2.metrics['n_impacts']}, "
                 f"max_impact_energy {r1.metrics['max_impact_energy']:.3g} vs "
                 f"{r2.metrics['max_impact_energy']:.3g} J; runtimes {r1.runtime_s:.1f} s / "
                 f"{r2.runtime_s:.1f} s)")
    return CheckResult("4. Solver convergence (metric change < 1 %)", ok, lines), r1


def check_event_detection() -> CheckResult:
    lines, ok = [], True
    # (a) free fruit, no gravity, constant velocity v0 across the gap
    gap, v0 = 0.005, 0.30
    cfg = demo_config("B").updated(fruit={"kc_override": 0.0, "cc_override": 0.0,
                                          "gap_override": gap, "support": "bilateral"},
                                   solver={"method": "LSODA"})
    pp = plant_params(cfg)
    cs = _cs_case_b(cfg)
    rhs = make_rhs(pp, lambda t: 0.0)
    ev = make_contact_events(pp.gap)
    impacts: list = []
    stats = {"nfev": 0, "calls": 0, "events": 0}
    t_eval = np.arange(1, 201) * 1e-3
    y0 = np.zeros(8)
    y0[7] = v0
    _integrate_tick(rhs, (cs, cs, 0.0, 0.0), 0.0, y0, t_eval, np.zeros((t_eval.size, 8)),
                    ev, {"top": True, "bot": True, "land": False}, cfg, pp.mf, impacts, stats)
    t1, side1, v1, e1 = impacts[0]
    err_v = abs(v1 - v0) / v0 * 100.0
    err_t = abs(t1 - gap / v0) / (gap / v0) * 100.0
    ok &= err_v < 1.0 and err_t < 1.0
    lines.append(f"(a) no gravity: v0 = {v0} m/s, gap {gap*1e3:.1f} mm -> detected v = {v1:.6f} m/s "
                 f"(err {err_v:.2e} %), t = {t1*1e3:.4f} ms vs {gap/v0*1e3:.4f} ms "
                 f"(err {err_t:.2e} %), E = {e1*1e3:.4f} mJ vs {0.5*pp.mf*v0**2*1e3:.4f} mJ")
    sides = [s for (_, s, _, _) in impacts]
    opp = len(impacts) >= 2 and sides[0] == 1 and sides[1] == -1
    ok &= opp
    if len(impacts) >= 2:
        lines.append(f"    re-closure on opposite side detected: {opp} (2nd event side {sides[1]:+d}, "
                     f"t = {impacts[1][0]*1e3:.3f} ms, v = {impacts[1][2]:.5f} m/s; "
                     f"{len(impacts)} closures in 0.2 s)")
    else:
        lines.append("    re-closure on opposite side NOT detected")
    # (b) drop from height h under gravity (dedicated test RHS: g on the fruit only)
    gap_b, h = 0.05, 0.04
    cfg_b = cfg.updated(fruit={"gap_override": gap_b})
    pp_b = plant_params(cfg_b)
    rhs_b0 = make_rhs(pp_b, lambda t: 0.0)

    def rhs_b(t: float, y: np.ndarray, *a: float) -> np.ndarray:
        d = rhs_b0(t, y, *a)
        d[7] -= G
        return d

    impacts_b: list = []
    y0b = np.zeros(8)
    y0b[3] = -gap_b + h
    t_eval_b = np.arange(1, 151) * 1e-3
    _integrate_tick(rhs_b, (cs, cs, 0.0, 0.0), 0.0, y0b, t_eval_b, np.zeros((t_eval_b.size, 8)),
                    make_contact_events(gap_b), {"top": True, "bot": True, "land": False}, cfg_b, pp_b.mf,
                    impacts_b, stats)
    tb, sb, vb, _ = impacts_b[0]
    v_ana, t_ana = -math.sqrt(2 * G * h), math.sqrt(2 * h / G)
    err_vb = abs(vb - v_ana) / abs(v_ana) * 100.0
    err_tb = abs(tb - t_ana) / t_ana * 100.0
    ok &= err_vb < 1.0 and sb == -1
    lines.append(f"(b) drop h = {h*1e3:.0f} mm under g: detected v = {vb:.6f} m/s vs "
                 f"-sqrt(2gh) = {v_ana:.6f} (err {err_vb:.2e} %), t = {tb*1e3:.4f} ms vs "
                 f"{t_ana*1e3:.4f} ms (err {err_tb:.2e} %), side {sb:+d}")
    # (c) the compiled solver of the campaign on case (a)
    from .fastint import auto_step, integrate_tick, pack_params
    P = pack_params(pp)
    zr = np.zeros(4)
    y = np.zeros(8)
    y[7] = v0
    armed = np.array([1, 1, 0], dtype=np.int64)
    seg = np.zeros((2, 8))
    acc = np.zeros((2, 4))
    imp = np.zeros((64, 4))
    nimp = np.zeros(1, dtype=np.int64)
    found = []
    h = auto_step(pp)
    for k in range(100):
        nimp[0] = 0
        integrate_tick(y, k * 2e-3, 2, 1e-3, h, cs, cs, k * 2e-3, 0.0, P, zr, 1.0, armed, seg, acc, imp, nimp)
        found += [tuple(r) for r in imp[:nimp[0]]]
    tc, sc_, vc, _ = found[0]
    err_vc = abs(vc - v0) / v0 * 100.0
    err_tc = abs(tc - gap / v0) / (gap / v0) * 100.0
    ok &= err_vc < 1.0 and err_tc < 1.0 and len(found) >= 2 and found[1][1] == -1
    lines.append(f"(c) compiled RK4 solver, case (a): detected v = {vc:.6f} m/s (err {err_vc:.2e} %), "
                 f"t = {tc*1e3:.4f} ms (err {err_tc:.2e} %); {len(found)} closures in 0.2 s")
    return CheckResult("5. Contact-event detection (contact velocity error < 1 %)", ok, lines)


def check_road_psd(lengths: tuple[float, ...] = (1000.0, 300.0)) -> CheckResult:
    cfg = demo_config().updated(road={"events": False})
    rp = cfg.road
    lines, ok, data = [], True, {}
    for L in lengths:
        prof = synthesize_road(rp, seed=cfg.seed, total_length=L)
        n_pts = int(L / prof.dx)
        z = prof.z_random[:n_pts]
        seg = min(200.0, L / 3.0)
        nper = int(seg / prof.dx)
        n, P = signal.welch(z, fs=1.0 / prof.dx, window="hann", nperseg=nper,
                            noverlap=nper // 2, detrend="constant")
        band = (n >= 0.011) & (n <= 2.83)
        ratio = P[band] / iso8608_psd(n[band], rp.road_class, rp.n0, rp.w)
        med = float(np.median(ratio))
        ok_l = 0.85 <= med <= 1.15
        ok &= ok_l
        lines.append(f"Class {rp.road_class}, {L:.0f} m (dn = {prof.dn:.5f} c/m, "
                     f"{prof.n.size} components, Welch segment {seg:.0f} m): median PSD ratio "
                     f"{med:.4f} over {int(band.sum())} bins; 10-90 % range "
                     f"{np.percentile(ratio, 10):.3f}-{np.percentile(ratio, 90):.3f}  "
                     f"[{_tag(ok_l)}]")
        data[L] = {"n": n, "P": P, "median_ratio": med}
    return CheckResult("6. Road generator PSD vs ISO 8608 (median ratio 0.85-1.15)", ok, lines,
                       data)


def check_limiting(impact_base: Any) -> CheckResult:
    lines, ok = [], True
    cfg_a = demo_config("A").updated(road={"run_length": 60.0})
    ra = run(cfg_a)
    ts = ra.timeseries
    m = ts["t"].to_numpy() >= cfg_a.solver.t_runin
    ap, av = ts["ap"].to_numpy()[m], ts["av"].to_numpy()[m]
    corr = float(np.corrcoef(ap, av)[0, 1])
    ratio = float(np.sqrt(np.mean(ap**2)) / np.sqrt(np.mean(av**2)))
    ok_a = corr > 0.99 and abs(ratio - 1.0) < 0.05
    ok &= ok_a
    lines.append(f"(a) Case A {ra.name}: corr(zp'', zv'') = {corr:.5f}, RMS ratio = {ratio:.4f} "
                 f"[{_tag(ok_a)}]")
    # quarter-car reference (informational): lumped sprung mass on the same road
    road = ra.road
    zr = road.make_zr_of_t()
    v = cfg_a.vehicle
    ms = v.mv + cfg_a.platform.mp + cfg_a.fruit.mf

    def qc(t: float, y: np.ndarray) -> np.ndarray:
        zt, zs, vt, vs = y.tolist()
        fs_ = v.kv * (zs - zt) + v.cv * (vs - vt)
        return np.array((vt, vs, (fs_ - v.kt * (zt - zr(t))) / v.mt, -fs_ / ms))

    s = cfg_a.solver
    tt = ts["t"].to_numpy()
    sol = solve_ivp(qc, (0.0, tt[-1]), np.zeros(4), method=_ivp_method(s), t_eval=tt,
                    rtol=s.rtol, atol=s.atol, max_step=s.max_step)
    acc_qc = np.array([qc(t, y)[3] for t, y in zip(sol.t[m], sol.y.T[m])])
    r_qc = float(np.sqrt(np.mean(ap**2)) / np.sqrt(np.mean(acc_qc**2)))
    c_qc = float(np.corrcoef(ap, acc_qc)[0, 1])
    lines.append(f"    INFO 2-DOF quarter car (sprung mass {ms:.1f} kg): RMS(zp'')/RMS(qc) = "
                 f"{r_qc:.4f}, corr = {c_qc:.5f}")
    # (b) very large gap -> no impacts (same impact scenario that does produce impacts)
    rb = run(impact_config("E").updated(fruit={"gap_override": 1.0}), road=impact_base.road)
    ev = rb.events
    nb, n0 = int((ev["side"] != 0).sum()), impact_base.metrics["n_impacts"]
    nl = int((ev["side"] == 0).sum())
    ok_b = nb == 0
    ok &= ok_b
    lines.append(f"(b) gap 0.75 mm -> {n0} counted impacts; gap 1 m -> {nb} gap closures "
                 f"({nl} landings on the packing remain, as expected with the unilateral support) [{_tag(ok_b)}]")
    return CheckResult("7. Limiting cases", ok, lines)


def check_unilateral() -> CheckResult:
    """Unilateral fruit support: free flight, landing velocity, no-separation identity."""
    from .fastint import auto_step, integrate_tick, pack_params
    lines, ok = [], True
    cfg = demo_config("B").updated(fruit={"gap_override": 0.10}, platform={"bumpstops": False})
    pp = plant_params(cfg)
    cs = _cs_case_b(cfg)
    rhs = make_rhs(pp, lambda t: 0.0)
    # (a) once separated, the fruit falls at -g
    y = np.zeros(8)
    y[3] = pp.dst + 0.01
    af = float(rhs(0.0, y, cs, cs, 0.0, 0.0)[7])
    err_a = abs(af + G) / G * 100.0
    ok &= err_a < 1e-9
    lines.append(f"(a) separated fruit (d = d_st + 10 mm, d_st = {pp.dst*1e3:.3f} mm): zf'' = {af:.6f} m/s^2 "
                 f"vs -g (err {err_a:.1e} %)")
    # (b) released h above the packing: landing velocity vs sqrt(2 g h), both solvers
    h = 0.02
    v_ana = -math.sqrt(2.0 * G * h)
    y0 = np.zeros(8)
    y0[3] = pp.dst + h
    ev = make_contact_events(pp.gap, pp.dst)
    imp_l: list = []
    stats = {"nfev": 0, "calls": 0, "events": 0}
    t_eval = np.arange(1, 121) * 1e-3
    cfg_l = cfg.updated(solver={"method": "LSODA"})
    _integrate_tick(rhs, (cs, cs, 0.0, 0.0), 0.0, y0.copy(), t_eval, np.zeros((t_eval.size, 8)), ev,
                    {"top": True, "bot": True, "land": True}, cfg_l, pp.mf, imp_l, stats)
    land_l = [r for r in imp_l if r[1] == 0]
    P = pack_params(pp)
    yk = y0.copy()
    armed = np.array([1, 1, 1], dtype=np.int64)
    seg, acc = np.zeros((2, 8)), np.zeros((2, 4))
    imp, nimp = np.zeros((64, 4)), np.zeros(1, dtype=np.int64)
    found = []
    hk = auto_step(pp)
    for k in range(60):
        nimp[0] = 0
        integrate_tick(yk, k * 2e-3, 2, 1e-3, hk, cs, cs, k * 2e-3, 0.0, P, np.zeros(4), 1.0, armed, seg,
                       acc, imp, nimp)
        found += [tuple(r) for r in imp[:nimp[0]]]
    land_k = [r for r in found if r[1] == 0]
    for lab, lst in (("reference LSODA", land_l), ("compiled RK4", land_k)):
        if not lst:
            ok = False
            lines.append(f"(b) {lab}: landing NOT detected")
            continue
        tl, _, vl, el = lst[0]
        err = abs(vl - v_ana) / abs(v_ana) * 100.0
        ok &= err < 1.0
        lines.append(f"(b) {lab}: released {h*1e3:.0f} mm above the packing, landing v = {vl:.5f} m/s vs "
                     f"-sqrt(2gh) = {v_ana:.5f} (err {err:.3f} %), t = {tl*1e3:.2f} ms, E = {el*1e3:.3f} mJ")
    # (c) no separation: unilateral and bilateral responses identical
    cfg_c = demo_config("D").updated(road={"road_class": "B", "events": False, "run_length": 60.0},
                                     fruit={"fill": "full"})
    road = build_road(cfg_c)
    ru = run(cfg_c, road=road)
    rb = run(cfg_c.updated(fruit={"support": "bilateral"}), road=road)
    sep = int((ru.timeseries["rel_disp"].to_numpy() >= plant_params(cfg_c).dst).sum())
    a, b = ru.timeseries["ap"].to_numpy(), rb.timeseries["ap"].to_numpy()
    dif = float(np.max(np.abs(a - b)))
    ok_c = sep == 0 and dif < 1e-9
    ok &= ok_c
    lines.append(f"(c) Class B road without events, Case D: samples with d >= d_st: {sep}; max |difference| "
                 f"of platform acceleration unilateral vs bilateral = {dif:.2e} m/s^2 [{_tag(ok_c)}]")
    return CheckResult("9. Unilateral fruit support (landing velocity error < 1 %)", ok, lines)


def info_kimp(impact_base: Any) -> CheckResult:
    cfg = impact_config("E")
    r2 = run(cfg.updated(fruit={"kimp": 2.0 * cfg.fruit.kimp}), road=impact_base.road)
    lines = []
    for k in ("rms_accel", "n_impacts", "total_impact_energy", "max_impact_energy",
              "peak_rel_disp"):
        a, b = impact_base.metrics[k], r2.metrics[k]
        ch = abs(b - a) / abs(a) * 100.0 if a else float("nan")
        lines.append(f"{k}: kimp {cfg.fruit.kimp:.1e} -> {a:.6g}; 2 x kimp -> {b:.6g} "
                     f"(change {ch:.2f} %)")
    return CheckResult("I1. kimp convergence helper (2 x kimp), no criterion", None, lines)


ISO_WK_TABLE = {0.5: 0.418, 1.0: 0.482, 2.0: 0.531, 4.0: 0.967, 6.3: 1.054,
                8.0: 1.036, 12.5: 0.902, 16.0: 0.768, 31.5: 0.405, 63.0: 0.186}
"""Selected Wk weighting factors tabulated in ISO 2631-1:1997 (Table 3)."""


def info_wk() -> CheckResult:
    f = np.array(sorted(ISO_WK_TABLE))
    g = wk_analog_gain(f)
    from .metrics import wk_sos
    _, hd = signal.sosfreqz(wk_sos(1000.0), worN=f, fs=1000.0)
    lines = ["f [Hz]   ISO table   analog   digital(1 kHz bilinear)"]
    for fi, gi, di in zip(f, g, np.abs(hd)):
        lines.append(f"{fi:6.1f}   {ISO_WK_TABLE[fi]:8.3f}   {gi:7.3f}   {di:7.3f}")
    dev = np.max(np.abs(g / np.array([ISO_WK_TABLE[x] for x in f]) - 1)) * 100
    lines.append(f"max deviation analog vs table: {dev:.2f} %")
    return CheckResult("I2. ISO 2631-1 Wk weighting implementation", None, lines)


def info_frequencies() -> CheckResult:
    lines = []
    cfg = demo_config("B")
    p, f = cfg.platform, cfg.fruit
    for frac in (0.0, 0.25, 0.5, 1.0):
        c2 = cfg.updated(platform={"payload_frac": frac})
        fs, fc = natural_frequencies(c2.platform.ks, c2.platform.mp, f.kc, f.mf)
        lines.append(f"payload {frac*100:5.1f} %: mp = {c2.platform.mp:6.2f} kg, "
                     f"fs = {fs:.3f} Hz, fc(FR, loose) = {fc:.2f} Hz")
    pp = plant_params(cfg)
    mf_ = modal_frequencies(pp, _cs_case_b(cfg))
    lines.append(f"ks = {p.ks:.1f} N/m; coupled damped modes (Case B, nominal): "
                 + ", ".join(f"{x:.2f}" for x in mf_) + " Hz")
    return CheckResult("I3. Natural frequencies (Eq. 9)", None, lines)


# ---------------------------------------------------------------------------
def _timed(fn: Callable[..., Any], *a: Any) -> Any:
    t0 = time.perf_counter()
    out = fn(*a)
    res = out[0] if isinstance(out, tuple) else out
    res.seconds = time.perf_counter() - t0
    return out


def run_all(verbose: bool = True) -> list[CheckResult]:
    results: list[CheckResult] = []

    def emit(r: CheckResult) -> None:
        results.append(r)
        if verbose:
            print(f"[{_tag(r.passed)}] {r.name}   ({r.seconds:.1f} s)")
            for ln in r.lines:
                print(f"       {ln}")
            sys.stdout.flush()

    emit(_timed(check_static))
    emit(_timed(check_energy))
    conv, base = _timed(check_convergence)
    emit(_timed(check_passivity, base))
    emit(_timed(check_transmissibility))
    emit(conv)
    emit(_timed(check_event_detection))
    emit(_timed(check_road_psd))
    emit(_timed(check_limiting, base))
    emit(_timed(check_solvers, base))
    emit(_timed(check_unilateral))
    emit(_timed(info_kimp, base))
    emit(_timed(info_wk))
    emit(_timed(info_frequencies))
    return results


def main() -> int:
    print("fruitcrate verification (Section 3.20) - final study parameters")
    t0 = time.perf_counter()
    res = run_all()
    graded = [r for r in res if r.passed is not None]
    n_fail = sum(1 for r in graded if not r.passed)
    print(f"\nSummary: {len(graded) - n_fail}/{len(graded)} checks passed, "
          f"{n_fail} failed; total {time.perf_counter() - t0:.1f} s")
    return 1 if n_fail else 0


if __name__ == "__main__":
    raise SystemExit(main())
