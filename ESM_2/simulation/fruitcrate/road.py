"""Road input synthesis (Section 3.7, Eq. 10-13).

* ISO 8608 displacement PSD  Gd(n) = Gd(n0) (n/n0)^(-w) and sinusoidal
  superposition zr(x) = sum_i A_i cos(2 pi n_i x + phi_i),
  A_i = sqrt(2 Gd(n_i) dn), phases uniform from default_rng(seed)    (Eq. 10-11)
* Time history               x = v t                                  (Eq. 12)
* Raised-cosine events       z_e = s (h/2)(1 - cos(2 pi (x - xe)/Le)) (Eq. 13)

Implementation choice (speed): the sum is evaluated ONCE on a uniform spatial
grid (spacing <= 2 mm) and linearly interpolated inside the ODE right-hand
side with plain Python floats (about 0.3 us per call, versus tens of
microseconds for evaluating some 2000-3000 cosines per call). Because the
spatial frequencies are equally spaced, the grid evaluation is an exact
inverse DFT: with grid spacing dx = 1/(N dn),
    zr(x_j) = Re{ exp(i 2 pi n_min x_j) * sum_k C_k exp(i 2 pi k j / N) },
    C_k = A_k exp(i phi_k),
which numpy.fft evaluates in O(N log N). ``RoadProfile.zr_direct`` evaluates
the sum directly and is used in the tests to confirm the two agree.

A sum of equally spaced sinusoids is periodic in x with period 1/dn. The
spacing is therefore chosen as dn = min(dn_max, 1/(L_total + 1 m)) so that
the realisation never repeats within a run (dn <= 0.005 cycles/m always).
Consequence: for the same seed, realisations of different total length differ.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Callable

import numpy as np
from scipy import fft as sp_fft

from .params import ISO8608_GD0, RoadParams


def iso8608_psd(n: np.ndarray | float, road_class: str, n0: float = 0.1,
                w: float = 2.0) -> np.ndarray:
    """Displacement PSD Gd(n) [m^3] of an ISO 8608 class (Eq. 10-11)."""
    gd0 = ISO8608_GD0[road_class.upper()]
    return gd0 * (np.asarray(n, dtype=float) / n0) ** (-w)


@dataclass(frozen=True)
class RoadEvent:
    """A discrete raised-cosine event (Eq. 13) and its metric window."""

    kind: str            # "pothole" or "hump"
    x_start: float       # [m]
    length: float        # Le [m]
    height: float        # signed peak amplitude s*h [m]
    t_start: float       # time the wheel reaches x_start [s]
    t_end: float         # time the wheel leaves the event [s]
    t_window_end: float  # end of metric window = t_end + post window [s]


@dataclass
class RoadProfile:
    """Precomputed road profile on a uniform spatial grid."""

    dx: float
    z: np.ndarray                  # random profile + events on the grid [m]
    z_random: np.ndarray           # random profile only [m]
    speed: float                   # [m/s]
    n: np.ndarray                  # spatial frequencies [cycles/m]
    amp: np.ndarray                # amplitudes A_i [m]
    phase: np.ndarray              # phases [rad]
    dn: float
    events: list[RoadEvent] = field(default_factory=list)
    seed: int = 0
    road_class: str = "D"

    @property
    def x(self) -> np.ndarray:
        """Grid abscissa [m]."""
        return np.arange(self.z.size) * self.dx

    @property
    def length(self) -> float:
        """Length covered by the grid [m]."""
        return (self.z.size - 1) * self.dx

    def zr_at_x(self, x: np.ndarray | float) -> np.ndarray:
        """Vectorised profile (linear interpolation of the grid)."""
        return np.interp(x, self.x, self.z)

    def zr_at_t(self, t: np.ndarray | float) -> np.ndarray:
        """Vectorised time history zr(v t) (Eq. 12)."""
        return self.zr_at_x(np.asarray(t) * self.speed)

    def zr_direct(self, x: np.ndarray, chunk: int = 2000) -> np.ndarray:
        """Direct evaluation of the sinusoidal sum (Eq. 10-11), random part only."""
        x = np.atleast_1d(np.asarray(x, dtype=float))
        out = np.zeros_like(x)
        for i in range(0, x.size, chunk):
            xs = x[i:i + chunk]
            arg = 2.0 * np.pi * np.outer(xs, self.n) + self.phase
            out[i:i + chunk] = np.cos(arg) @ self.amp
        return out

    def make_zr_of_t(self) -> Callable[[float], float]:
        """Fast scalar zr(t) for the ODE right-hand side (plain floats)."""
        zl = self.z.tolist()
        scale = self.speed / self.dx
        imax = len(zl) - 2
        z0, zend = zl[0], zl[-1]

        def zr_of_t(t: float) -> float:
            s = t * scale
            if s <= 0.0:
                return z0
            i = int(s)
            if i > imax:
                return zend
            a = zl[i]
            return a + (s - i) * (zl[i + 1] - a)

        return zr_of_t


def raised_cosine(x: np.ndarray, x_start: float, length: float,
                  height: float) -> np.ndarray:
    """Raised-cosine event z_e(x) (Eq. 13); height is signed (s*h)."""
    z = np.zeros_like(x)
    m = (x >= x_start) & (x <= x_start + length)
    z[m] = 0.5 * height * (1.0 - np.cos(2.0 * np.pi * (x[m] - x_start) / length))
    return z


def synthesize_road(rp: RoadParams, seed: int, total_length: float) -> RoadProfile:
    """Generate a seed-reproducible ISO 8608 profile plus events.

    Parameters
    ----------
    rp : road parameters (class, band, events, speed).
    seed : seed for ``numpy.random.default_rng`` (phases).
    total_length : distance that must be covered [m] (run-in + run_length).
    """
    if rp.dn_max > 0.005 + 1e-15:
        raise ValueError("dn_max must not exceed 0.005 cycles/m (Section 3.7)")
    span = total_length + 1.0
    dn = min(rp.dn_max, 1.0 / span)
    k = int(math.floor((rp.n_max - rp.n_min) / dn + 1e-9)) + 1
    n = rp.n_min + dn * np.arange(k)
    amp = np.sqrt(2.0 * iso8608_psd(n, rp.road_class, rp.n0, rp.w) * dn)
    rng = np.random.default_rng(seed)
    phase = rng.uniform(0.0, 2.0 * np.pi, k)

    # Exact grid evaluation by inverse DFT (see module docstring).
    n_fft = sp_fft.next_fast_len(int(math.ceil(1.0 / (dn * rp.dx))))
    if n_fft <= k:
        raise ValueError("grid too coarse for the requested band")
    dx = 1.0 / (n_fft * dn)
    coef = np.zeros(n_fft, dtype=complex)
    coef[:k] = amp * np.exp(1j * phase)
    s = sp_fft.ifft(coef) * n_fft
    n_keep = min(n_fft, int(math.ceil(span / dx)) + 2)
    xg = np.arange(n_keep) * dx
    z_rand = np.real(np.exp(2j * np.pi * rp.n_min * xg) * s[:n_keep])

    z = z_rand.copy()
    events: list[RoadEvent] = []
    if rp.events:
        v = rp.speed
        specs = (("pothole", rp.pothole_frac * rp.run_length, rp.pothole_length,
                  -rp.pothole_depth),
                 ("hump", rp.hump_frac * rp.run_length, rp.hump_length,
                  rp.hump_height))
        for kind, xs, le, h in specs:
            z += raised_cosine(xg, xs, le, h)
            events.append(RoadEvent(kind, xs, le, h, xs / v, (xs + le) / v,
                                    (xs + le) / v + rp.event_post_window))
    if rp.washboard:
        m = (xg >= rp.wb_start) & (xg <= rp.wb_start + rp.wb_length)
        z[m] += rp.wb_amp * np.sin(2.0 * np.pi * (xg[m] - rp.wb_start) / rp.wb_wavelength)
    return RoadProfile(dx=dx, z=z, z_random=z_rand, speed=rp.speed, n=n,
                       amp=amp, phase=phase, dn=dn, events=events, seed=seed,
                       road_class=rp.road_class)
