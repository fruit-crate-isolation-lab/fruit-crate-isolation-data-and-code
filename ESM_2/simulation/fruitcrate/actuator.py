"""Semi-active damper actuator model (Section 3.13, Eq. 5, 20-21, 27).

Signal chain per control tick k (period T = 1/f_ctrl):

    cs_cmd[k]  --(one-period computation delay)-->  cs_cmd[k-1]
               --(limits [cmin, cmax] and inverse map c -> i)-->  i_target
               --(PWM: D = clip(i Rcoil / Vbat, 0, 1); pwm_lost -> i = 0)-->
               --(current map i -> c)-->  c_target
               --(first-order lag tau_a, analytic within the tick)-->  cs(t)

Current map and its inverse (Eq. 20-21; exponent p = 1.5 preliminary):
    c(i) = cmin + (cmax - cmin) (i/imax)^p
    i(c) = imax ((c - cmin)/(cmax - cmin))^(1/p)
Control power:              P = Vbat D i,  energy = int P dt          (Eq. 27)

Passivity: cs(t) >= cmin > 0 at all times, so Fd (zp' - zv') = cs v^2 >= 0.
"""
from __future__ import annotations

import math
from collections import deque

import numpy as np

from .params import DamperParams


def c_from_current(i: float | np.ndarray, d: DamperParams) -> float | np.ndarray:
    """Damping coefficient from coil current, c(i) (Eq. 20-21)."""
    r = np.clip(np.asarray(i, dtype=float) / d.imax, 0.0, 1.0)
    out = d.cmin + (d.cmax - d.cmin) * r ** d.p_exp
    return float(out) if np.ndim(out) == 0 else out


def current_from_c(c: float | np.ndarray, d: DamperParams) -> float | np.ndarray:
    """Coil current for a damping coefficient, inverse map i(c) (Eq. 20-21)."""
    r = np.clip((np.asarray(c, dtype=float) - d.cmin) / (d.cmax - d.cmin), 0.0, 1.0)
    out = d.imax * r ** (1.0 / d.p_exp)
    return float(out) if np.ndim(out) == 0 else out


def pwm_duty(i: float | np.ndarray, d: DamperParams) -> float | np.ndarray:
    """PWM duty D = clip(i Rcoil / Vbat, 0, 1)."""
    out = np.clip(np.asarray(i, dtype=float) * d.r_coil / d.v_bat, 0.0, 1.0)
    return float(out) if np.ndim(out) == 0 else out


def control_power(i: float | np.ndarray, d: DamperParams) -> float | np.ndarray:
    """Electrical drive power P = Vbat D i (Eq. 27) [W]."""
    return d.v_bat * pwm_duty(i, d) * np.asarray(i, dtype=float)


class SemiActiveActuator:
    """Delay + limits + current map + first-order lag of the MR damper."""

    def __init__(self, d: DamperParams, tick: float, c_init: float | None = None,
                 pwm_lost: bool = False) -> None:
        self.d = d
        self.tick = tick
        self.pwm_lost = pwm_lost
        c0 = d.cmin if c_init is None else float(np.clip(c_init, d.cmin, d.cmax))
        self.c_now = d.cmin if pwm_lost else c0
        self._queue: deque[float] = deque([c0] * max(d.delay_ticks, 0))
        self.inv_tau = 1.0 / d.tau_a if d.tau_a > 0.0 else 0.0
        self.c_target = self.c_now
        self.t0 = 0.0

    def begin_tick(self, t0: float, cs_cmd: float) -> tuple[float, float, float, float]:
        """Accept the command computed at this tick; return the arguments
        (c_target, c0, t0, inv_tau) that define cs(t) over the tick."""
        self._queue.append(float(cs_cmd))
        applied = self._queue.popleft()
        d = self.d
        if self.pwm_lost:
            i_target = 0.0
        else:   # scalar form of current_from_c (identical arithmetic, no array overhead)
            r = (applied - d.cmin) / (d.cmax - d.cmin)
            r = 0.0 if r < 0.0 else (1.0 if r > 1.0 else r)
            i_target = d.imax * r ** (1.0 / d.p_exp)
        r = i_target / d.imax   # scalar form of c_from_current
        r = 0.0 if r < 0.0 else (1.0 if r > 1.0 else r)
        self.c_target = d.cmin + (d.cmax - d.cmin) * r ** d.p_exp
        self.t0 = t0
        return (self.c_target, self.c_now, t0, self.inv_tau)

    def value(self, t: float) -> float:
        """cs(t) within the current tick."""
        if self.inv_tau <= 0.0:
            return self.c_target
        return self.c_target + (self.c_now - self.c_target) * math.exp(-(t - self.t0) * self.inv_tau)

    def end_tick(self, t1: float) -> None:
        """Advance the lag state to the end of the tick."""
        self.c_now = self.value(t1)


class PassiveDamper:
    """Fixed coefficient (Cases A and B): no delay, no lag, no current."""

    def __init__(self, c: float) -> None:
        self.c_now = float(c)
        self.c_target = float(c)
        self.inv_tau = 0.0
        self.pwm_lost = False

    def begin_tick(self, t0: float, cs_cmd: float) -> tuple[float, float, float, float]:
        return (self.c_now, self.c_now, t0, 0.0)

    def value(self, t: float) -> float:
        return self.c_now

    def end_tick(self, t1: float) -> None:
        return None
