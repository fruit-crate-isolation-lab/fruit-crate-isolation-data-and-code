"""Worst-case timing budget of the Case E control law on the ESP32 (Target T7).

The budget counts the floating-point operations of one 2 ms control period
(two 1 kHz sensor samples and one control update) as implemented in
fruitcrate/controllers.py, and converts them to processor time with
deliberately conservative cycle costs. Input/output times for the two SPI
accelerometers and the ADC1 conversions are added. Writes
results/timing_budget.json. Run:  python scripts/timing_budget.py
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from fruitcrate.params import ControllerParams, SensorParams  # noqa: E402

F_CPU = 240e6            # ESP32 core clock [Hz] (Espressif Systems, 2025a)
T_CTRL = 1.0 / ControllerParams().f_ctrl
N_SAMPLES = int(round(SensorParams().fs * T_CTRL))

# Operation counts (additions, multiplications and comparisons counted as one
# operation each; worst case = every branch taken, no early exit).
PER_SAMPLE = {
    "sensor scaling (4 channels)": 8,
    "velocity estimators (2 leaky integrators, 1 filtered derivative)": 12,
    "supervisor: shock trigger, range and stuck checks": 15,
    "fruit observer, 4 substeps of the unilateral sub-model": 4 * 13,
}
horizon_steps = int(round(ControllerParams().guard_horizon / 5e-4))
PER_TICK = {
    "RLS payload update (Eq. 16-17)": 15,
    "on-state damping 2 zeta sqrt(ks m)": 3,
    "skyhook law with off-state floor": 4,
    "guard: closure prediction over Th (worst case, no early exit)": horizon_steps * 16,
    "supervisor: shock rule, rate limit, saturation": 12,
    "internal actuator model": 3,
}
SPECIAL_PER_TICK = {"division (RLS gain)": 1, "square root (on-state damping)": 1,
                    "power (current map for the PWM duty)": 1}

# Cycle costs: conservative single-precision FPU figures and a pessimistic
# double-precision (software-emulated) alternative.
CASES = {"single precision": {"op": 10, "special": 100},
         "double precision (emulated)": {"op": 100, "special": 1000}}

# I/O per 1 kHz sample: two ADXL355 reads on SPI and three ADC1 conversions
IO_PER_SAMPLE_US = {"two SPI accelerometer reads (2 x 20 us)": 40.0,
                    "three ADC1 conversions (3 x 40 us)": 120.0}


def main() -> int:
    ops = N_SAMPLES * sum(PER_SAMPLE.values()) + sum(PER_TICK.values())
    special = sum(SPECIAL_PER_TICK.values())
    io_us = N_SAMPLES * sum(IO_PER_SAMPLE_US.values())
    out = {"control_period_ms": T_CTRL * 1e3, "samples_per_period": N_SAMPLES, "cpu_hz": F_CPU,
           "per_sample_ops": PER_SAMPLE, "per_tick_ops": PER_TICK, "special_per_tick": SPECIAL_PER_TICK,
           "ops_per_period": ops, "special_per_period": special,
           "io_per_sample_us": IO_PER_SAMPLE_US, "io_us_per_period": io_us, "cases": {}}
    for name, c in CASES.items():
        cyc = ops * c["op"] + special * c["special"]
        comp_us = cyc / F_CPU * 1e6
        tot = comp_us + io_us
        out["cases"][name] = {"cycles": cyc, "compute_us": comp_us, "total_us": tot,
                              "utilization_pct": 100.0 * tot / (T_CTRL * 1e6),
                              "fits": tot < T_CTRL * 1e6}
        print(f"{name}: {ops} operations + {special} special per {T_CTRL*1e3:.0f} ms -> "
              f"{comp_us:.0f} us computation + {io_us:.0f} us I/O = {tot:.0f} us "
              f"({100*tot/(T_CTRL*1e6):.0f} % of the period)")
    path = ROOT / "results" / "timing_budget.json"
    path.write_text(json.dumps(out, indent=2))
    print("wrote", path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
