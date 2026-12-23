"""Four-degree-of-freedom plant: wheel/axle, vehicle bed, platform, fruit.

State vector:  x = [zt, zv, zp, zf, dzt, dzv, dzp, dzf]  (Eq. 1-8 in first-order form)
Coordinates from static equilibrium (gravity does not appear).

    Fruit       (Eq. 1)  mf zf''  = -Fc
    Platform    (Eq. 2)  mp zp''  =  Fc - ks (zp - zv) - Fd - Fbs
    Vehicle bed (Eq. 3)  mv zv''  =  ks (zp - zv) + Fd + Fbs - kv (zv - zt) - cv (zv' - zt')
    Wheel/axle  (Eq. 4)  mt zt''  =  kv (zv - zt) + cv (zv' - zt') - kt (zt - zr)
    Damper      (Eq. 5)  Fd = cs(t) (zp' - zv'),  cmin <= cs <= cmax
    Contact     (Eq. 6)  d = zf - zp;  Fc = Fpack + kimp max(0, |d| - delta) sign(d)
                Fpack = kc d + cc d'                        (bilateral support), or
                Fpack = min(kc d + cc d', mf g) for d < d_st, mf g otherwise
                        (unilateral support: the fruit rests on the packing and
                        can lift off; d_st = mf g / kc is the static compression)
    Bump stops  (Eq. 7)  dzs = zp - zv; Fbs = kbs sign(dzs)(|dzs| - smax)^2 if |dzs| > smax
    Natural frequencies (Eq. 9): fs = sqrt(ks/mp)/2pi, fc = sqrt(kc/mf)/2pi

The right-hand side uses plain Python floats (faster than tiny NumPy arrays
for an 8-state system). Within one control tick the damper coefficient
follows the actuator's first-order lag analytically,
    cs(t) = c_target + (c0 - c_target) exp(-(t - t0)/tau_a),
so cs is updated at sub-tick resolution while remaining a known function of
time for the integrator.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Callable

import numpy as np

from .params import G, ScenarioConfig


@dataclass(frozen=True)
class PlantParams:
    """Numerical plant parameters (SI). ``kbs = 0`` disables bump stops."""

    mt: float
    mv: float
    mp: float
    mf: float
    kt: float
    kv: float
    cv: float
    ks: float
    kc: float
    cc: float
    gap: float
    kimp: float
    smax: float
    kbs: float
    dst: float = 0.0     # static packing compression mf g / kc (unilateral support)
    uni: bool = False    # unilateral fruit support (fruit can separate and land)


def plant_params(cfg: ScenarioConfig) -> PlantParams:
    """Build plant parameters for a scenario; Case A uses the rigid stage."""
    v, p, f = cfg.vehicle, cfg.platform, cfg.fruit
    fac = dict(cfg.plant)
    ks = p.ks_rigid if cfg.case == "A" else p.ks * fac.get("ks", 1.0)
    mf = f.mf * fac.get("mf", 1.0)
    kc = f.kc * fac.get("kc", 1.0)
    uni = f.support == "unilateral"
    return PlantParams(mt=v.mt, mv=v.mv, mp=p.mp, mf=mf,
                       kt=v.kt, kv=v.kv, cv=v.cv, ks=ks,
                       kc=kc, cc=f.cc * fac.get("cc", 1.0),
                       gap=f.gap * fac.get("gap", 1.0),
                       kimp=f.kimp, smax=p.smax,
                       kbs=p.kbs if p.bumpstops else 0.0,
                       dst=mf * G / kc if uni else 0.0, uni=uni)


def natural_frequencies(ks: float, mp: float, kc: float, mf: float) -> tuple[float, float]:
    """Uncoupled stage and fruit natural frequencies fs, fc [Hz] (Eq. 9)."""
    return (math.sqrt(ks / mp) / (2.0 * math.pi),
            math.sqrt(kc / mf) / (2.0 * math.pi))


def contact_force(d: float, dd: float, kc: float, cc: float, gap: float,
                  kimp: float, dst: float = 0.0, mfg: float | None = None) -> float:
    """Packing + contact force Fc (Eq. 6). With ``mfg`` (the fruit weight
    mf g) and ``dst`` the packing is unilateral."""
    f = kc * d + cc * dd
    if mfg is not None and (d >= dst or f > mfg):
        f = mfg
    pen = abs(d) - gap
    if pen > 0.0 and kimp > 0.0:
        f += kimp * pen if d > 0.0 else -kimp * pen
    return f


def bumpstop_force(dzs: float, smax: float, kbs: float) -> float:
    """Progressive bump-stop force Fbs (Eq. 7)."""
    pen = abs(dzs) - smax
    if pen > 0.0 and kbs > 0.0:
        f = kbs * pen * pen
        return f if dzs > 0.0 else -f
    return 0.0


def damper_coefficient(t: float, c_target: float, c0: float, t0: float,
                       inv_tau: float) -> float:
    """cs(t) inside a tick: analytic first-order lag towards c_target."""
    if inv_tau <= 0.0:
        return c_target
    return c_target + (c0 - c_target) * math.exp(-(t - t0) * inv_tau)


RhsFun = Callable[..., np.ndarray]


def make_rhs(pp: PlantParams, zr_of_t: Callable[[float], float]) -> RhsFun:
    """Return the eight-state right-hand side f(t, x, c_target, c0, t0, inv_tau).

    The extra arguments define the damper coefficient over the current tick
    (see ``damper_coefficient``); pass ``inv_tau = 0`` for a constant cs.
    """
    mt, mv, mp, mf = pp.mt, pp.mv, pp.mp, pp.mf
    imt, imv, imp, imf = 1.0 / mt, 1.0 / mv, 1.0 / mp, 1.0 / mf
    kt, kv, cv, ks = pp.kt, pp.kv, pp.cv, pp.ks
    kc, cc, gap, kimp = pp.kc, pp.cc, pp.gap, pp.kimp
    smax, kbs = pp.smax, pp.kbs
    uni, dst, wf = pp.uni, pp.dst, pp.mf * G
    use_imp = kimp > 0.0
    use_bs = kbs > 0.0
    exp = math.exp
    array = np.array

    def rhs(t: float, x: np.ndarray, c_target: float, c0: float, t0: float,
            inv_tau: float) -> np.ndarray:
        zt, zv, zp, zf, vt, vv, vp, vf = x.tolist()
        cs = c_target if inv_tau <= 0.0 else c_target + (c0 - c_target) * exp(-(t - t0) * inv_tau)
        d = zf - zp
        fc = kc * d + cc * (vf - vp)
        if uni and (d >= dst or fc > wf):
            fc = wf
        if use_imp:
            if d > gap:
                fc += kimp * (d - gap)
            elif d < -gap:
                fc += kimp * (d + gap)
        dzs = zp - zv
        fs = ks * dzs + cs * (vp - vv)          # spring + damper (Fd) on platform
        if use_bs:
            if dzs > smax:
                pen = dzs - smax
                fs += kbs * pen * pen
            elif dzs < -smax:
                pen = dzs + smax
                fs -= kbs * pen * pen
        fsusp = kv * (zv - zt) + cv * (vv - vt)
        ftire = kt * (zt - zr_of_t(t))
        return array((vt, vv, vp, vf,
                      (fsusp - ftire) * imt,
                      (fs - fsusp) * imv,
                      (fc - fs) * imp,
                      -fc * imf))

    return rhs


def make_contact_events(gap: float, dst: float | None = None) -> dict[str, Callable[..., float]]:
    """Event functions for gap closure and re-opening on both sides (Eq. 6).

    With ``dst`` (unilateral support) two more events are returned:
    ``land`` : d_st - (zf - zp), crossing upward (fruit lands on the packing)
    ``lift`` : (zf - zp) - d_st, crossing upward (fruit leaves the packing)

    ``close_top``  : (zf - zp) - delta, crossing upward  (top-side closure)
    ``close_bot``  : -(zf - zp) - delta, crossing upward (bottom-side closure)
    ``open_top``   : delta - (zf - zp), crossing upward  (top contact released)
    ``open_bot``   : delta + (zf - zp), crossing upward  (bottom contact released)
    All are terminal so integration restarts exactly at the event state.
    Extra positional arguments (the solve_ivp ``args`` of the RHS) are ignored.
    """
    def close_top(t: float, x: np.ndarray, *_: float) -> float:
        return x[3] - x[2] - gap

    def close_bot(t: float, x: np.ndarray, *_: float) -> float:
        return x[2] - x[3] - gap

    def open_top(t: float, x: np.ndarray, *_: float) -> float:
        return gap - (x[3] - x[2])

    def open_bot(t: float, x: np.ndarray, *_: float) -> float:
        return gap + (x[3] - x[2])

    out = {"close_top": close_top, "close_bot": close_bot,
           "open_top": open_top, "open_bot": open_bot}
    if dst is not None:
        def land(t: float, x: np.ndarray, *_: float) -> float:
            return dst - (x[3] - x[2])

        def lift(t: float, x: np.ndarray, *_: float) -> float:
            return (x[3] - x[2]) - dst

        out["land"] = land
        out["lift"] = lift
    for fn in out.values():
        fn.terminal = True       # type: ignore[attr-defined]
        fn.direction = 1.0       # type: ignore[attr-defined]
    return out


def linear_state_space(pp: PlantParams, cs: float) -> tuple[np.ndarray, np.ndarray,
                                                            np.ndarray, np.ndarray]:
    """Linearised model (no contact/impact, no bump stops), fixed cs.

    Returns A (8x8), B (8x1, input zr), C (2x8, outputs zp, zf), D (2x1).
    """
    mt, mv, mp, mf = pp.mt, pp.mv, pp.mp, pp.mf
    kt, kv, cv, ks, kc, cc = pp.kt, pp.kv, pp.cv, pp.ks, pp.kc, pp.cc
    K = np.array([[kt + kv, -kv, 0.0, 0.0],
                  [-kv, kv + ks, -ks, 0.0],
                  [0.0, -ks, ks + kc, -kc],
                  [0.0, 0.0, -kc, kc]])
    Cm = np.array([[cv, -cv, 0.0, 0.0],
                   [-cv, cv + cs, -cs, 0.0],
                   [0.0, -cs, cs + cc, -cc],
                   [0.0, 0.0, -cc, cc]])
    Minv = np.diag([1.0 / mt, 1.0 / mv, 1.0 / mp, 1.0 / mf])
    A = np.zeros((8, 8))
    A[:4, 4:] = np.eye(4)
    A[4:, :4] = -Minv @ K
    A[4:, 4:] = -Minv @ Cm
    B = np.zeros((8, 1))
    B[4, 0] = kt / mt
    C = np.zeros((2, 8))
    C[0, 2] = 1.0
    C[1, 3] = 1.0
    D = np.zeros((2, 1))
    return A, B, C, D


def modal_frequencies(pp: PlantParams, cs: float) -> np.ndarray:
    """Damped modal frequencies [Hz] of the linearised coupled system."""
    A, *_ = linear_state_space(pp, cs)
    ev = np.linalg.eigvals(A)
    return np.sort(np.abs(ev[ev.imag > 0].imag)) / (2.0 * math.pi)


def mechanical_energy(pp: PlantParams, x: np.ndarray, zr: float | np.ndarray = 0.0) -> np.ndarray:
    """Kinetic + linear-spring potential energy (contact/bump stops excluded)."""
    x = np.asarray(x)
    zt, zv, zp, zf, vt, vv, vp, vf = (x[..., i] for i in range(8))
    ke = 0.5 * (pp.mt * vt**2 + pp.mv * vv**2 + pp.mp * vp**2 + pp.mf * vf**2)
    pe = 0.5 * (pp.kt * (zt - zr)**2 + pp.kv * (zv - zt)**2
                + pp.ks * (zp - zv)**2 + pp.kc * (zf - zp)**2)
    return ke + pe
