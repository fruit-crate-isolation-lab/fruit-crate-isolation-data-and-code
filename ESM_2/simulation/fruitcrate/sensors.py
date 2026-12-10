"""Sensor models (Section 3.10), sampled at 1 kHz.

Channels
--------
* platform acceleration zp'' and bed acceleration zv'':
  white noise (sigma = 0.003 m/s^2) -> first-order anti-alias low-pass
  (200 Hz) -> 20-bit ADC over +/-8 g (rounding, clipping; Round 1: +/-2 g);
* stage travel dzs = zp - zv: white noise (sigma = 0.05 mm) -> 12-bit ADC
  over +/-60 mm (final design; Rounds 1-2: +/-40 mm);
* damper current: white noise (sigma = 5 mA);
* load cell: one static reading of mp at t = 0 with 1 % (1 sigma) error.

Note on the anti-alias filter: the plant is integrated with an eight-state
right-hand side, so the analog first-order prefilter is represented by its
bilinear (Tustin) discretisation at the 1 kHz sampling rate, applied to the
noisy sampled signal. This approximates, but is not identical to, analog
filtering before sampling (content above 500 Hz is not attenuated before it
aliases). The plant's highest modal frequency (impact contact, about 130 Hz)
is well below the 500 Hz Nyquist limit.

All noise sequences are pre-drawn from a generator seeded independently of
the road phases (``default_rng([seed, 1])``), so every case of a scenario
sees the same noise realisation.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from .params import G, SensorParams


def quantize(x: float, lsb: float, full_scale: float) -> float:
    """Round to the ADC step and clip to +/- full scale."""
    q = round(x / lsb) * lsb
    if q > full_scale:
        return full_scale
    if q < -full_scale:
        return -full_scale
    return q


@dataclass
class Measurement:
    """One 1 kHz sample of all channels."""

    t: float
    ap: float       # platform acceleration [m/s^2]
    av: float       # bed acceleration [m/s^2]
    travel: float   # stage travel zp - zv [m]
    current: float  # damper current [A]


class SensorSuite:
    """Stateful sensor front end (noise, anti-alias filter, quantisation)."""

    def __init__(self, sp: SensorParams, n_samples: int, seed: int,
                 mp_true: float) -> None:
        self.sp = sp
        rng = np.random.default_rng([seed, 1])
        self.loadcell_mp = float(mp_true * (1.0 + sp.loadcell_bias
                                            + sp.loadcell_rel_sigma * rng.standard_normal()))
        self._na_p = (sp.accel_sigma * rng.standard_normal(n_samples)).tolist()
        self._na_v = (sp.accel_sigma * rng.standard_normal(n_samples)).tolist()
        self._nt = (sp.travel_sigma * rng.standard_normal(n_samples)).tolist()
        self._ni = (sp.current_sigma * rng.standard_normal(n_samples)).tolist()
        self.a_fs = sp.accel_range_g * G
        self.a_lsb = 2.0 * self.a_fs / 2 ** sp.accel_bits
        self.t_fs = sp.travel_range
        self.t_lsb = 2.0 * self.t_fs / 2 ** sp.travel_bits
        dt = 1.0 / sp.fs
        # Tustin first-order low-pass: y[n] = a1 y[n-1] + b0 (x[n] + x[n-1])
        k = 2.0 / dt
        wc = 2.0 * math.pi * sp.aaf_fc
        self._a1 = (k - wc) / (k + wc)
        self._b0 = wc / (k + wc)
        self._yp = self._xp = 0.0
        self._yv = self._xv = 0.0
        self._stuck_value: float | None = None

    def sample(self, j: int, t: float, ap: float, av: float, travel: float,
               current: float) -> Measurement:
        """Process sample j (true values in, measured values out)."""
        xp = ap + self._na_p[j]
        xv = av + self._na_v[j]
        self._yp = self._a1 * self._yp + self._b0 * (xp + self._xp)
        self._yv = self._a1 * self._yv + self._b0 * (xv + self._xv)
        self._xp, self._xv = xp, xv
        ap_m = quantize(self._yp, self.a_lsb, self.a_fs)
        av_m = quantize(self._yv, self.a_lsb, self.a_fs)
        tr_m = quantize(travel + self._nt[j], self.t_lsb, self.t_fs)
        ft = self.sp.fault_travel_stuck_at
        if ft is not None and t >= ft:
            if self._stuck_value is None:
                self._stuck_value = tr_m
            tr_m = self._stuck_value
        cur_m = current + self._ni[j]
        return Measurement(t, ap_m, av_m, tr_m, cur_m)
