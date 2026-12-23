"""Compiled fixed-step integrator for the co-simulation loop (Section 3.13).

The plant of ``model.py`` (Eq. 1-8) is integrated with the classical
fourth-order Runge-Kutta method on sub-steps of length h <= 0.1 ms, chosen so
that h * omega_max <= 0.08 for the fastest natural frequency of the
configuration (contact, rigid stage or wheel hop). Gap closures and
re-openings (Eq. 6) are located exactly: when an event function changes sign
inside a sub-step, its root is found on the cubic Hermite interpolant of the
relative displacement, and the step is repeated up to that instant so that
integration restarts from the event state, as with the terminal events of the
reference solver (``SolverParams.method = "LSODA"``). The damper coefficient
follows the analytic first-order lag of ``model.damper_coefficient`` inside
each control tick, and the road elevation is interpolated linearly on the
precomputed profile grid, exactly as in ``RoadProfile.make_zr_of_t``.

With the unilateral fruit support (``FruitParams.support = "unilateral"``),
the packing can only push: the fruit rests on it under gravity, separates when
the packing force would become tensile, flies, and lands again when the
relative displacement returns to the free length of the packing (d = d_st,
the static compression mf g / kc). Each landing is a third event side
(side code 0), located like the gap closures.

The functions are compiled with Numba; the results agree with the reference
solver to within the verification tolerances (``verify.py``, check 8).
"""
from __future__ import annotations

import math

import numpy as np
from numba import njit

# parameter vector layout
MT, MV, MP, MF, KT, KV, CV, KS, KC, CC, GAP, KIMP, SMAX, KBS, DST, UNI, WF = range(17)


def pack_params(pp) -> np.ndarray:
    """Plant parameters (model.PlantParams) as a float vector for the kernel."""
    return np.array([pp.mt, pp.mv, pp.mp, pp.mf, pp.kt, pp.kv, pp.cv, pp.ks,
                     pp.kc, pp.cc, pp.gap, pp.kimp, pp.smax, pp.kbs,
                     pp.dst, 1.0 if pp.uni else 0.0, pp.kc * pp.dst], dtype=np.float64)


def auto_step(pp, h_max: float = 1.0e-4, h_omega: float = 0.08) -> float:
    """Sub-step length from the fastest natural frequency of the plant."""
    w = max(math.sqrt((pp.kc + max(pp.kimp, 0.0)) / pp.mf),
            math.sqrt(pp.ks / pp.mp),
            math.sqrt((pp.kt + pp.kv) / pp.mt),
            math.sqrt(pp.kv / pp.mv))
    return min(h_max, h_omega / w)


@njit(cache=True)
def _zr(t, zr, zscale):
    s = t * zscale
    if s <= 0.0:
        return zr[0]
    i = int(s)
    if i > zr.size - 2:
        return zr[zr.size - 1]
    a = zr[i]
    return a + (s - i) * (zr[i + 1] - a)


@njit(cache=True)
def _rhs(t, y, P, ct, c0, t0, itau, zr, zscale, out):
    zt, zv, zp, zf = y[0], y[1], y[2], y[3]
    vt, vv, vp, vf = y[4], y[5], y[6], y[7]
    if itau <= 0.0:
        cs = ct
    else:
        cs = ct + (c0 - ct) * math.exp(-(t - t0) * itau)
    d = zf - zp
    fc = P[KC] * d + P[CC] * (vf - vp)
    if P[UNI] > 0.0:
        # unilateral packing: no tension; fc = mf g means zero contact force
        if d >= P[DST] or fc > P[WF]:
            fc = P[WF]
    if P[KIMP] > 0.0:
        if d > P[GAP]:
            fc += P[KIMP] * (d - P[GAP])
        elif d < -P[GAP]:
            fc += P[KIMP] * (d + P[GAP])
    dzs = zp - zv
    fs = P[KS] * dzs + cs * (vp - vv)
    if P[KBS] > 0.0:
        if dzs > P[SMAX]:
            pen = dzs - P[SMAX]
            fs += P[KBS] * pen * pen
        elif dzs < -P[SMAX]:
            pen = dzs + P[SMAX]
            fs -= P[KBS] * pen * pen
    fsusp = P[KV] * (zv - zt) + P[CV] * (vv - vt)
    ftire = min(P[KT] * (zt - _zr(t, zr, zscale)), 9.80665*(P[MT]+P[MV]+P[MP]+P[MF]))
    out[0] = vt
    out[1] = vv
    out[2] = vp
    out[3] = vf
    out[4] = (fsusp - ftire) / P[MT]
    out[5] = (fs - fsusp) / P[MV]
    out[6] = (fc - fs) / P[MP]
    out[7] = -fc / P[MF]


@njit(cache=True)
def _rk4(t, y, h, P, ct, c0, t0, itau, zr, zscale, k1, k2, k3, k4, tmp, yout):
    _rhs(t, y, P, ct, c0, t0, itau, zr, zscale, k1)
    for i in range(8):
        tmp[i] = y[i] + 0.5 * h * k1[i]
    _rhs(t + 0.5 * h, tmp, P, ct, c0, t0, itau, zr, zscale, k2)
    for i in range(8):
        tmp[i] = y[i] + 0.5 * h * k2[i]
    _rhs(t + 0.5 * h, tmp, P, ct, c0, t0, itau, zr, zscale, k3)
    for i in range(8):
        tmp[i] = y[i] + h * k3[i]
    _rhs(t + h, tmp, P, ct, c0, t0, itau, zr, zscale, k4)
    for i in range(8):
        yout[i] = y[i] + h * (k1[i] + 2.0 * k2[i] + 2.0 * k3[i] + k4[i]) / 6.0


@njit(cache=True)
def _gval(y, gap, side, armed, dst):
    """Event function (crossing upward = event): side 0 top, 1 bottom,
    2 landing on the packing (unilateral support only)."""
    d = y[3] - y[2]
    if side == 0:
        return d - gap if armed else gap - d
    if side == 1:
        return -d - gap if armed else gap + d
    return dst - d if armed else d - dst


@njit(cache=True)
def _hermite_root(g0, g1, s0, s1, h):
    """Root theta in (0, 1] of the cubic Hermite interpolant of g with end
    values g0 < 0 <= g1 and end slopes s0, s1 (per unit time)."""
    lo, hi = 0.0, 1.0
    for _ in range(60):
        th = 0.5 * (lo + hi)
        t2 = th * th
        t3 = t2 * th
        h00 = 2.0 * t3 - 3.0 * t2 + 1.0
        h10 = t3 - 2.0 * t2 + th
        h01 = -2.0 * t3 + 3.0 * t2
        h11 = t3 - t2
        g = h00 * g0 + h10 * h * s0 + h01 * g1 + h11 * h * s1
        if g < 0.0:
            lo = th
        else:
            hi = th
    return hi


@njit(cache=True)
def integrate_tick(y, t0, ns, dts, h, ct, c0, tk0, itau, P, zr, zscale,
                   armed, out_y, out_acc, imp, nimp):
    """Advance one control tick of ``ns`` samples of length ``dts``.

    y (8,) is updated in place; out_y (ns, 8) and out_acc (ns, 4) receive the
    states and accelerations at the sample instants; impacts (gap closures)
    are appended to imp (rows: t, side, vrel, energy) with count nimp[0];
    armed (3,) holds the closure-armed flags for the top and bottom sides and
    for landing (armed while the fruit is separated from the packing).
    """
    k1 = np.empty(8)
    k2 = np.empty(8)
    k3 = np.empty(8)
    k4 = np.empty(8)
    tmp = np.empty(8)
    y1 = np.empty(8)
    der0 = np.empty(8)
    der1 = np.empty(8)
    gap = P[GAP]
    dst = P[DST]
    nside = 3 if P[UNI] > 0.0 else 2
    t = t0
    force_neg = np.zeros(3, dtype=np.bool_)
    for j in range(ns):
        t_target = t0 + (j + 1) * dts
        while t_target - t > 1e-13:
            hh = h if t_target - t > h * (1.0 + 1e-9) else t_target - t
            _rk4(t, y, hh, P, ct, c0, tk0, itau, zr, zscale, k1, k2, k3, k4, tmp, y1)
            # event detection on both sides
            best = -1
            best_th = 2.0
            for side in range(nside):
                a = armed[side] != 0
                g0 = -1e-300 if force_neg[side] else _gval(y, gap, side, a, dst)
                g1 = _gval(y1, gap, side, a, dst)
                if g0 < 0.0 and g1 >= 0.0:
                    # slopes of g: dg/dt = +/- (vf - vp)
                    _rhs(t, y, P, ct, c0, tk0, itau, zr, zscale, der0)
                    _rhs(t + hh, y1, P, ct, c0, tk0, itau, zr, zscale, der1)
                    sgn = 1.0
                    if (side == 0 and not a) or (side == 1 and a) or (side == 2 and a):
                        sgn = -1.0
                    s0 = sgn * (der0[3] - der0[2])
                    s1 = sgn * (der1[3] - der1[2])
                    g0e = _gval(y, gap, side, a, dst)
                    if g0e >= 0.0:
                        th = 1e-12
                    else:
                        th = _hermite_root(g0e, g1, s0, s1, hh)
                    if th < best_th:
                        best_th = th
                        best = side
            if best >= 0:
                he = best_th * hh
                if he > 0.0:
                    _rk4(t, y, he, P, ct, c0, tk0, itau, zr, zscale, k1, k2, k3, k4, tmp, y1)
                else:
                    for i in range(8):
                        y1[i] = y[i]
                t = t + he
                for i in range(8):
                    y[i] = y1[i]
                if armed[best] != 0:
                    vrel = y[7] - y[6]
                    n = nimp[0]
                    if n < imp.shape[0]:
                        imp[n, 0] = t
                        imp[n, 1] = 1.0 if best == 0 else (-1.0 if best == 1 else 0.0)
                        imp[n, 2] = vrel
                        imp[n, 3] = 0.5 * P[MF] * vrel * vrel
                    nimp[0] = n + 1
                    armed[best] = 0
                else:
                    armed[best] = 1
                for q in range(3):
                    force_neg[q] = q == best
                continue
            force_neg[0] = False
            force_neg[1] = False
            force_neg[2] = False
            t = t + hh
            for i in range(8):
                y[i] = y1[i]
        t = t_target
        for i in range(8):
            out_y[j, i] = y[i]
        _rhs(t, y, P, ct, c0, tk0, itau, zr, zscale, der1)
        for i in range(4):
            out_acc[j, i] = der1[4 + i]
