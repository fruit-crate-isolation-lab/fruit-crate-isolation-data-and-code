"""Performance metrics (Sections 3.16-3.17, Eq. 24-31).

Analysis window: t >= t_runin (2 s). Event window: from the time the wheel
reaches the event start to ``event_post_window`` (1.5 s) after it leaves the
event.

* RMS platform acceleration (Eq. 24) over the analysis window EXCLUDING event
  windows; peak |zp''| WITHIN each event window.
* Settling time per event: after event onset, the time until the 0.2 s
  trailing running RMS, having exceeded 110 % of the pre-event RMS (RMS over
  the 1 s before onset), first returns within 110 %. 0 if it never exceeds;
  NaN if it has not returned before the next event / 5 s / end of run.
* VDV (Eq. 25, SUPPLEMENTARY): ISO 2631-1 Wk weighting from its analog
  transfer functions, discretised by the bilinear transform,
  VDV = (int aw^4 dt)^(1/4) over the full analysis window.
* Fruit-weighted dose (OPTIONAL / EXPLORATORY): platform acceleration passed
  through the linear packing transmissibility (cc s + kc)/(mf s^2 + cc s + kc)
  (i.e. the fruit's absolute acceleration without contact), fourth-power dose.
* Fruit metrics: RMS (excl. event windows) and peak (analysis window) of
  relative displacement zf - zp; impacts with |vrel| >= v_det; per-impact
  energy E = 1/2 mf vrel^2 (Eq. 30); cumulative impact energy sum E_j.
* BRI (Eq. 31, primary) = (sum E_j of case X + E0) / (sum E_j of Case A + E0)
  on the same road realisation, with the resolution floor E0 = 1/2 mf v_det^2
  (energy of one impact at the detection velocity). It is defined in every run:
  1 when neither case has an impact, below 1 when case X delivers less
  cumulative impact energy than rigid mounting. No bruise threshold enters it.
  ``bri_m2`` (exploratory) repeats the ratio with E_j^2 and E0^2, which weights
  the larger impacts more heavily.
* Threshold check (secondary): impact-energy exceedance curve N(e) = number of
  counted impacts with E_j > e on a logarithmic grid from E0 to 2 J
  (``exceedance_curve``, ``energy_grid``); dominance of one case over another
  (``dominates``); counts above fixed decades (``n_gt_1e-4J`` ... ``n_gt_1J``);
  count and sum of energy above the drop-derived threshold Eth(ripeness)
  (``n_above_threshold``, ``energy_above_threshold``) and the ratio of the largest
  impact to Eth (``max_energy_over_eth``).
* Impact-free runs (no counted impact in any case) are identified by
  n_impacts == 0; relative fruit displacement then carries the comparison.
* Stage travel RMS (excl. event windows) / peak; bump-stop contacts (rising
  edges of |dzs| > smax in the 1 kHz record); damper current RMS/peak;
  control energy int P dt (Eq. 27).
* % improvement (Eq. 28): 100 (1 - mean_X / mean_ref).
* Tyre contact monitor (Chapter 3 assumption 3; lift-off is monitored, NOT
  modelled - the tyre stays a linear spring): with the static wheel load
  W0 = (mt + mv + mp + mf) g and the dynamic tyre force kt (zt - zr)
  (positive = tension / unloading in this sign convention, since Eq. 4 applies
  -kt (zt - zr) to the wheel), lift-off is flagged at every 1 kHz sample where
  kt (zt - zr) > W0, i.e. where the total tyre force W0 - kt (zt - zr) would be
  negative. ``tire_liftoff_count`` = number of separate episodes (rising edges)
  and ``tire_liftoff_time_s`` = total flagged duration, both over the analysis
  window; ``max_tire_unload_ratio`` = max kt (zt - zr) / W0.
"""
from __future__ import annotations

import math
from typing import Any, Sequence

import numpy as np
from scipy import signal

from .road import RoadEvent


# ---------------------------------------------------------------------------
# Frequency weighting
# ---------------------------------------------------------------------------
def wk_analog_sections() -> list[tuple[np.ndarray, np.ndarray]]:
    """Analog (b, a) sections of ISO 2631-1 Wk (Annex A).

    High-pass f1 = 0.4 Hz and low-pass f2 = 100 Hz (Butterworth, Q1 = 1/sqrt 2);
    acceleration-velocity transition f3 = f4 = 12.5 Hz, Q4 = 0.63;
    upward step f5 = 2.37 Hz, Q5 = 0.91, f6 = 3.35 Hz, Q6 = 0.91.
    """
    w = lambda f: 2.0 * math.pi * f  # noqa: E731
    q1 = 1.0 / math.sqrt(2.0)
    w1, w2, w3, w4, w5, w6 = w(0.4), w(100.0), w(12.5), w(12.5), w(2.37), w(3.35)
    q4, q5, q6 = 0.63, 0.91, 0.91
    hp = (np.array([1.0, 0.0, 0.0]), np.array([1.0, w1 / q1, w1**2]))
    lp = (np.array([w2**2]), np.array([1.0, w2 / q1, w2**2]))
    tr = (np.array([1.0 / w3, 1.0]), np.array([1.0 / w4**2, 1.0 / (q4 * w4), 1.0]))
    k = (w5 / w6) ** 2
    st = (k * np.array([1.0 / w5**2, 1.0 / (q5 * w5), 1.0]),
          np.array([1.0 / w6**2, 1.0 / (q6 * w6), 1.0]))
    return [hp, lp, tr, st]


def wk_analog_gain(f: np.ndarray | float) -> np.ndarray:
    """|Wk(j 2 pi f)| of the analog definition."""
    s = 1j * 2.0 * math.pi * np.asarray(f, dtype=float)
    h = np.ones_like(s)
    for b, a in wk_analog_sections():
        h = h * np.polyval(b, s) / np.polyval(a, s)
    return np.abs(h)


def _sections_to_sos(sections: Sequence[tuple[np.ndarray, np.ndarray]], fs: float) -> np.ndarray:
    rows = []
    for b, a in sections:
        bd, ad = signal.bilinear(b, a, fs=fs)
        bd = np.concatenate([np.zeros(3 - bd.size), bd]) if bd.size < 3 else bd
        ad = np.concatenate([np.zeros(3 - ad.size), ad]) if ad.size < 3 else ad
        rows.append(np.concatenate([bd / ad[0], ad / ad[0]]))
    return np.vstack(rows)


def wk_sos(fs: float) -> np.ndarray:
    """Digital Wk filter (bilinear transform) as second-order sections."""
    return _sections_to_sos(wk_analog_sections(), fs)


def fruit_weighting_sos(mf: float, kc: float, cc: float, fs: float) -> np.ndarray:
    """Exploratory fruit weighting (cc s + kc)/(mf s^2 + cc s + kc)."""
    return _sections_to_sos([(np.array([cc, kc]), np.array([mf, cc, kc]))], fs)


def vdv(aw: np.ndarray, dt: float) -> float:
    """Fourth-power vibration dose value (Eq. 25) [m/s^1.75]."""
    return float(np.sum(aw.astype(float) ** 4) * dt) ** 0.25


# ---------------------------------------------------------------------------
# Generic helpers
# ---------------------------------------------------------------------------
def rms(x: np.ndarray) -> float:
    return float(np.sqrt(np.mean(np.square(x)))) if x.size else float("nan")


def running_rms(x: np.ndarray, n: int) -> np.ndarray:
    """Trailing running RMS over n samples (shorter at the start)."""
    c = np.concatenate([[0.0], np.cumsum(np.square(x))])
    idx = np.arange(1, x.size + 1)
    lo = np.maximum(idx - n, 0)
    return np.sqrt((c[idx] - c[lo]) / (idx - lo))


def rising_edges(mask: np.ndarray) -> int:
    """Number of False -> True transitions (a True first sample counts)."""
    if mask.size == 0:
        return 0
    m = mask.astype(np.int8)
    return int(m[0] + np.sum(np.diff(m) == 1))


def percent_improvement(mean_x: float, mean_ref: float) -> float:
    """% improvement of X relative to a reference (Eq. 28)."""
    if mean_ref == 0 or not np.isfinite(mean_ref):
        return float("nan")
    return 100.0 * (1.0 - mean_x / mean_ref)


def bri(sum_x: float, sum_a: float, e0: float) -> float:
    """Bruise Risk Index (Eq. 31): (sum E_j of X + E0) / (sum E_j of Case A + E0).

    ``e0`` is the resolution floor 1/2 mf v_det^2, so the index is defined in
    every run (equal to 1 when neither case has a counted impact). For the
    exploratory squared variant pass the sums of E_j^2 and e0**2.
    """
    if not (e0 > 0.0):
        raise ValueError("resolution floor e0 must be positive")
    return float((sum_x + e0) / (sum_a + e0))


ENERGY_GRID_MAX = 2.0
"""Upper end of the exceedance grid [J]; spans the drop-derived thresholds."""

DECADES_J: tuple[float, ...] = (1e-4, 1e-3, 1e-2, 1e-1, 1.0)
"""Fixed energy levels [J] at which exceedance counts are stored per run."""


def energy_grid(e0: float, n: int = 61, e_max: float = ENERGY_GRID_MAX) -> np.ndarray:
    """Logarithmic grid of energy levels from the resolution floor e0 to e_max [J]."""
    return np.logspace(math.log10(e0), math.log10(e_max), n)


def exceedance_curve(energies: np.ndarray, grid: np.ndarray) -> np.ndarray:
    """N(e): number of impacts with energy strictly above each grid level."""
    e = np.sort(np.asarray(energies, dtype=float))
    return (e.size - np.searchsorted(e, grid, side="right")).astype(int)


def dominates(curve_x: np.ndarray, curve_ref: np.ndarray) -> bool:
    """True if case X has no more impacts than the reference at every level."""
    return bool(np.all(np.asarray(curve_x) <= np.asarray(curve_ref)))


def settling_time(t: np.ndarray, a: np.ndarray, t_on: float, t_stop: float,
                  fs: float, pre: float = 1.0, win: float = 0.2,
                  factor: float = 1.10) -> float:
    """Settling time after an event onset (see module docstring)."""
    pre_m = (t >= t_on - pre) & (t < t_on)
    if not np.any(pre_m):
        return float("nan")
    ref = rms(a[pre_m])
    rr = running_rms(a, max(int(round(win * fs)), 1))
    hm = (t >= t_on) & (t <= t_stop)
    idx = np.flatnonzero(hm)
    if idx.size == 0:
        return float("nan")
    above = rr[idx] > factor * ref
    if not np.any(above):
        return 0.0
    first = int(np.argmax(above))
    back = np.flatnonzero(~above[first:])
    if back.size == 0:
        return float("nan")
    return float(t[idx[first + back[0]]] - t_on)


# ---------------------------------------------------------------------------
# Run metrics
# ---------------------------------------------------------------------------
def compute_metrics(ts: dict[str, np.ndarray], impacts: dict[str, np.ndarray],
                    events: Sequence[RoadEvent], *, t_runin: float, fs: float,
                    mf: float, kc: float, cc: float, eth: float, smax: float,
                    v_det: float, w0: float | None = None) -> dict[str, Any]:
    """Scalar metrics of one run from its 1 kHz time histories.

    ``ts`` needs keys t, ap, av, rel_disp, travel, current, power, fd_power
    (and tire_force_dyn when the static wheel load ``w0`` is given).
    ``impacts`` needs keys t, vrel, energy (all closures, any |vrel|).
    """
    t = ts["t"]
    dt = 1.0 / fs
    ana = t >= t_runin - 1e-12
    evm = np.zeros_like(t, dtype=bool)
    for e in events:
        evm |= (t >= e.t_start) & (t <= e.t_window_end)
    quiet = ana & ~evm
    ap, av = ts["ap"], ts["av"]
    out: dict[str, Any] = {}
    out["rms_accel"] = rms(ap[quiet])                                    # Eq. 24
    out["rms_accel_bed"] = rms(av[quiet])
    peaks = {}
    for e in events:
        m = (t >= e.t_start) & (t <= e.t_window_end)
        peaks[e.kind] = float(np.max(np.abs(ap[m]))) if np.any(m) else float("nan")
        out[f"peak_accel_{e.kind}"] = peaks[e.kind]
    out["peak_accel"] = max(peaks.values()) if peaks else float(np.max(np.abs(ap[ana])))
    out["peak_accel_all"] = float(np.max(np.abs(ap[ana])))
    # settling time per event
    onsets = sorted(e.t_start for e in events)
    for e in events:
        later = [o for o in onsets if o > e.t_start]
        t_stop = min([e.t_start + 5.0, t[-1]] + later)
        out[f"settling_{e.kind}"] = settling_time(t, ap, e.t_start, t_stop, fs)
    # ISO 2631-1 Wk VDV (supplementary): filter the whole record, dose on window
    aw = signal.sosfilt(wk_sos(fs), ap)
    out["vdv_wk"] = vdv(aw[ana], dt)                                     # Eq. 25
    af = signal.sosfilt(fruit_weighting_sos(mf, kc, cc, fs), ap)
    out["fruit_dose_exploratory"] = vdv(af[ana], dt)
    # fruit relative motion
    rel = ts["rel_disp"]
    out["rms_rel_disp"] = rms(rel[quiet])
    out["peak_rel_disp"] = float(np.max(np.abs(rel[ana])))
    ti, vi, ei = impacts["t"], impacts["vrel"], impacts["energy"]
    cnt = (ti >= t_runin) & (np.abs(vi) >= v_det)
    e_cnt = ei[cnt]
    out["n_impacts"] = int(np.sum(cnt))
    out["n_closures_all"] = int(np.sum(ti >= t_runin))
    out["total_impact_energy"] = float(np.sum(e_cnt))
    out["max_impact_energy"] = float(np.max(e_cnt)) if e_cnt.size else 0.0
    out["max_impact_vrel"] = float(np.max(np.abs(vi[cnt]))) if e_cnt.size else 0.0
    e0 = 0.5 * mf * v_det * v_det                                       # resolution floor
    out["e0_floor"] = e0
    out["impact_energy_sq_sum"] = float(np.sum(e_cnt ** 2))            # exploratory m = 2
    for lev in DECADES_J:
        out[f"n_gt_{lev:g}J"] = int(np.sum(e_cnt > lev))
    # secondary threshold check against the drop-derived Eth(ripeness)
    out["eth"] = eth
    out["n_above_threshold"] = int(np.sum(e_cnt > eth))
    out["energy_above_threshold"] = float(np.sum(np.maximum(0.0, e_cnt - eth)))
    out["max_energy_over_eth"] = out["max_impact_energy"] / eth if eth > 0 else float("nan")
    out["bri"] = float("nan")     # filled by simulate.run_cases (needs Case A)
    out["bri_m2"] = float("nan")  # exploratory, filled likewise
    # stage travel and bump stops
    tr = ts["travel"]
    out["rms_travel"] = rms(tr[quiet])
    out["peak_travel"] = float(np.max(np.abs(tr[ana])))
    out["n_bumpstop"] = rising_edges(np.abs(tr[ana]) > smax)
    # damper drive
    cur = ts["current"]
    out["rms_current"] = rms(cur[ana])
    out["peak_current"] = float(np.max(np.abs(cur[ana])))
    out["control_energy"] = float(np.trapezoid(ts["power"][ana], t[ana]))  # Eq. 27
    out["min_damper_power"] = float(np.min(ts["fd_power"][ana]))         # passivity check
    # tyre contact monitor (lift-off flagged, not modelled)
    if w0 is not None and "tire_force_dyn" in ts:
        ft = ts["tire_force_dyn"][ana]
        lift = ft > w0
        out["tire_liftoff_count"] = rising_edges(lift)
        out["tire_liftoff_time_s"] = float(np.sum(lift) * dt)
        out["max_tire_unload_ratio"] = float(np.max(ft) / w0)
    return out
