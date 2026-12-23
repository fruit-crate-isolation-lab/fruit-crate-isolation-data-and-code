"""Parameter sets for the fruit-crate isolation simulation (Chapter 3).

All values are PRELIMINARY design estimates for the reference vehicle (Suzuki
Carry 1.5 Dropside light truck, rear wheel station), the isolation platform,
the packing and a representative 'Carabao' mango, taken from published sources,
data sheets and standard relations. The study makes no physical measurements;
uncertainty is handled by the sensitivity and Monte Carlo stages. Nothing here
is a study result.

Coordinates are measured from static equilibrium (gravity does not appear in
Eq. 1-8). SI units throughout.
"""
from __future__ import annotations

import dataclasses
import hashlib
import json
import math
from dataclasses import dataclass, field
from typing import Any, Iterator

G: float = 9.80665
"""Standard gravity [m/s^2]."""

CODE_VERSION: str = "0.1.0"

# --------------------------------------------------------------------------
# Fragility state phi = (ripeness, fill, packing)  ->  3 x 2 x 3 = 18 classes
# --------------------------------------------------------------------------
RIPENESS_CLASSES: tuple[str, ...] = ("MG", "PR", "FR")
"""Mature-green, partially ripe, fully ripe."""
FILL_LEVELS: tuple[str, ...] = ("partial", "full")
PACKING_TYPES: tuple[str, ...] = ("none", "loose", "liner")

RIPENESS_KC: dict[str, float] = {"MG": 12.0e3, "PR": 9.0e3, "FR": 6.0e3}
"""Packing/contact stiffness kc per ripeness class [N/m] (preliminary)."""
ETH_DROP_HEIGHT: float = 0.5
"""Lowest drop height in the published 'Carabao' drop data [m] (Lacap et al., 2021)."""
RIPENESS_ETH_FACTOR: dict[str, float] = {"MG": 1.0, "PR": 0.75, "FR": 0.5}
"""Assumed ripeness factors on the drop-derived threshold mf g h0 (riper = lower).
Eth = factor x mf x g x ETH_DROP_HEIGHT, i.e. about 1.47 / 1.10 / 0.74 J for a
0.30 kg fruit. Eth enters ONLY the secondary threshold check (Section 3.17); the
primary Bruise Risk Index (Eq. 31) does not use it. The drop data contain no
heights below 0.5 m, so a lower threshold cannot be excluded; the exceedance
curve covers every level from E0 to 2 J for that reason."""
FILL_GAP: dict[str, float] = {"partial": 6.0e-3, "full": 1.5e-3}
"""Free contact gap delta per fill level [m]."""
PACKING_MOD: dict[str, tuple[float, float, float]] = {
    # packing: (kc multiplier, gap multiplier, gap addition [m])
    "none": (1.5, 1.0, 2.0e-3),
    "loose": (1.0, 1.0, 0.0),
    "liner": (0.7, 0.5, 0.0),
}
GUARD_VTH: dict[str, float] = {"MG": 0.05, "PR": 0.04, "FR": 0.03}
"""Relative-motion guard velocity threshold vth(phi) [m/s] (Eq. 19)."""

# Short codes used in run names (Section 3.22).
FILL_CODE: dict[str, str] = {"partial": "P", "full": "F"}
PACKING_CODE: dict[str, str] = {"none": "NP", "loose": "LF", "liner": "FL"}

# Case E schedule zeta(phi) of the final design (Round 3, rules RV5 and RV13,
# results/campaign_r3/T_e1_decision.csv). Full-phi keys (ripeness, fill, packing)
# take precedence; the (ripeness, fill) keys give the loose-fill values as a fallback.
DEFAULT_SCHEDULE: dict[tuple, float] = {
    ("FR", "full", "liner"): 0.5,
    ("FR", "full", "loose"): 0.5,
    ("FR", "full", "none"): 0.5,
    ("FR", "partial", "liner"): 0.5,
    ("FR", "partial", "loose"): 0.7,
    ("FR", "partial", "none"): 0.5,
    ("MG", "full", "liner"): 0.5,
    ("MG", "full", "loose"): 0.5,
    ("MG", "full", "none"): 0.7,
    ("MG", "partial", "liner"): 0.5,
    ("MG", "partial", "loose"): 0.5,
    ("MG", "partial", "none"): 0.7,
    ("PR", "full", "liner"): 0.5,
    ("PR", "full", "loose"): 0.5,
    ("PR", "full", "none"): 0.5,
    ("PR", "partial", "liner"): 0.5,
    ("PR", "partial", "loose"): 0.5,
    ("PR", "partial", "none"): 0.5,
    ("MG", "full"): 0.5,
    ("MG", "partial"): 0.5,
    ("PR", "full"): 0.5,
    ("PR", "partial"): 0.5,
    ("FR", "full"): 0.5,
    ("FR", "partial"): 0.7,
}

# Case E off-state floor alpha(phi) and guard multiplier k(phi) (0 = guard off) of the final
# design (Round 3, rules RV5 and RV13, results/campaign_r3/T_e1_decision.csv and T_e2_decision.csv).
DEFAULT_FLOOR: dict[tuple, float] = {
    ("FR", "full", "liner"): 0.75,
    ("FR", "full", "loose"): 0.75,
    ("FR", "full", "none"): 0.25,
    ("FR", "partial", "liner"): 0.25,
    ("FR", "partial", "loose"): 0.25,
    ("FR", "partial", "none"): 0.0,
    ("MG", "full", "liner"): 0.75,
    ("MG", "full", "loose"): 0.5,
    ("MG", "full", "none"): 0.25,
    ("MG", "partial", "liner"): 0.25,
    ("MG", "partial", "loose"): 0.0,
    ("MG", "partial", "none"): 0.25,
    ("PR", "full", "liner"): 0.75,
    ("PR", "full", "loose"): 0.5,
    ("PR", "full", "none"): 0.0,
    ("PR", "partial", "liner"): 0.5,
    ("PR", "partial", "loose"): 0.0,
    ("PR", "partial", "none"): 0.0,
}
DEFAULT_GUARD_K: dict[tuple, float] = {
    ("FR", "full", "liner"): 0.0,
    ("FR", "full", "loose"): 2.0,
    ("FR", "full", "none"): 4.0,
    ("FR", "partial", "liner"): 4.0,
    ("FR", "partial", "loose"): 4.0,
    ("FR", "partial", "none"): 2.0,
    ("MG", "full", "liner"): 0.0,
    ("MG", "full", "loose"): 1.0,
    ("MG", "full", "none"): 1.0,
    ("MG", "partial", "liner"): 2.0,
    ("MG", "partial", "loose"): 1.0,
    ("MG", "partial", "none"): 2.0,
    ("PR", "full", "liner"): 0.0,
    ("PR", "full", "loose"): 2.0,
    ("PR", "full", "none"): 4.0,
    ("PR", "partial", "liner"): 2.0,
    ("PR", "partial", "loose"): 1.0,
    ("PR", "partial", "none"): 4.0,
}

ISO8608_GD0: dict[str, float] = {
    "A": 16e-6, "B": 64e-6, "C": 256e-6, "D": 1024e-6,
    "E": 4096e-6, "F": 16384e-6, "G": 65536e-6, "H": 262144e-6,
}
"""ISO 8608 displacement PSD Gd(n0) at n0 = 0.1 cycles/m [m^3] (class mean)."""

CASES: tuple[str, ...] = ("A", "B", "C", "D", "E")


def fragility_classes() -> Iterator[tuple[str, str, str]]:
    """Yield all 18 fragility states phi = (ripeness, fill, packing)."""
    for r in RIPENESS_CLASSES:
        for f in FILL_LEVELS:
            for p in PACKING_TYPES:
                yield (r, f, p)


# --------------------------------------------------------------------------
# Parameter dataclasses
# --------------------------------------------------------------------------
@dataclass(frozen=True)
class VehicleParams:
    """Quarter-vehicle (rear wheel station) parameters, Eq. 3-4."""

    mt: float = 45.0          # unsprung (wheel/axle) mass [kg], range 35-50
    mv: float = 200.0         # sprung bed mass [kg], range 170-500
    kt: float = 200.0e3       # tyre stiffness [N/m], range 170e3-240e3
    kv: float = 60.0e3        # leaf-spring stiffness [N/m], range 40e3-90e3
    cv: float = 2000.0        # suspension damping [N s/m], range 1200-3500


@dataclass(frozen=True)
class PlatformParams:
    """Isolation stage (platform) parameters, Eq. 2, 5, 7, 9."""

    tray_mass: float = 25.0          # tray/stage mass [kg]
    rated_payload: float = 125.0     # rated platform payload [kg]
    payload_frac: float = 0.50       # 0.0, 0.25, 0.50, 1.00
    nominal_payload_frac: float = 0.50
    fs_nominal: float = 2.5          # stage natural frequency at nominal mp [Hz]; Round 2 Stage 1 (DR3, RV6)
    smax: float = 0.060              # free stroke before bump stop [m]; final design (RV12; Rounds 1-2: 0.040)
    kbs: float = 2.0e7               # bump-stop coefficient [N/m^2] (preliminary)
    bumpstops: bool = True
    ks_rigid: float = 5.0e6          # Case A stage stiffness [N/m]
    cs_rigid: float = 2.0e4          # Case A stage damping [N s/m]

    @property
    def mp(self) -> float:
        """Platform mass incl. payload, mp = 25 + frac * 125 [kg]."""
        return self.tray_mass + self.payload_frac * self.rated_payload

    @property
    def mp_nominal(self) -> float:
        """Platform mass at the nominal (50 %) payload [kg]."""
        return self.tray_mass + self.nominal_payload_frac * self.rated_payload

    @property
    def ks(self) -> float:
        """Stage stiffness sized for fs_nominal at nominal mp (Eq. 9) [N/m]."""
        return (2.0 * math.pi * self.fs_nominal) ** 2 * self.mp_nominal


@dataclass(frozen=True)
class DamperParams:
    """Semi-active (MR) damper and drive, Eq. 5, 20-21, 27."""

    cmin: float = 200.0       # [N s/m]
    cmax: float = 3000.0      # [N s/m]
    imax: float = 2.0         # [A]
    p_exp: float = 1.5        # exponent of c(i) map (preliminary)
    r_coil: float = 4.0       # [ohm]
    v_bat: float = 12.6       # [V]
    tau_a: float = 0.010      # actuator first-order lag [s], range 5-20 ms
    delay_ticks: int = 1      # computation delay in control periods
    rate_limit: float = 1.5e6  # supervisor rate limit on commanded cs [N s/m per s]


@dataclass(frozen=True)
class FruitParams:
    """Representative fruit and packing contact, Eq. 1, 6, 30."""

    mf: float = 0.30
    ripeness: str = "FR"
    fill: str = "partial"
    packing: str = "loose"
    zeta_c: float = 0.15
    kimp: float = 1.6e+06       # numerical impact stiffness [N/m]; rule DR1 (Round 2), verified for the final design (Round 3)
    v_det: float = 0.01       # minimum |vrel| for an impact to be counted [m/s]
    support: str = "unilateral"  # "unilateral": fruit rests on the packing and can lift off
                                 # (revised design, Section 3.15.2); "bilateral": first campaign
    kc_override: float | None = None
    cc_override: float | None = None
    gap_override: float | None = None
    eth_override: float | None = None

    @property
    def kc(self) -> float:
        """Packing stiffness incl. packing modifier [N/m]."""
        if self.kc_override is not None:
            return float(self.kc_override)
        return RIPENESS_KC[self.ripeness] * PACKING_MOD[self.packing][0]

    @property
    def cc(self) -> float:
        """Packing damping cc = 2 zeta_c sqrt(kc mf) [N s/m]."""
        if self.cc_override is not None:
            return float(self.cc_override)
        return 2.0 * self.zeta_c * math.sqrt(max(self.kc, 0.0) * self.mf)

    @property
    def gap(self) -> float:
        """Free contact gap delta [m] for (fill, packing)."""
        if self.gap_override is not None:
            return float(self.gap_override)
        _, mult, add = PACKING_MOD[self.packing]
        return FILL_GAP[self.fill] * mult + add

    @property
    def eth(self) -> float:
        """Drop-derived bruise energy threshold Eth [J] (secondary check only)."""
        if self.eth_override is not None:
            return float(self.eth_override)
        return RIPENESS_ETH_FACTOR[self.ripeness] * self.mf * G * ETH_DROP_HEIGHT

    @property
    def dst(self) -> float:
        """Static packing compression mf g / kc [m] (unilateral support)."""
        return self.mf * G / self.kc if self.support == "unilateral" else 0.0

    @property
    def phi(self) -> tuple[str, str, str]:
        """Fragility state (ripeness, fill, packing)."""
        return (self.ripeness, self.fill, self.packing)


@dataclass(frozen=True)
class RoadParams:
    """ISO 8608 road and discrete events, Section 3.7, Eq. 10-13."""

    road_class: str = "D"
    speed_kmh: float = 20.0
    run_length: float = 300.0       # analysed distance after run-in [m]
    n0: float = 0.1                 # [cycles/m]
    w: float = 2.0
    n_min: float = 0.011            # [cycles/m]
    n_max: float = 10.0             # [cycles/m]; 2.83 for the ISO classification band
    dn_max: float = 0.005           # upper bound on spatial-frequency spacing [cycles/m]
    dx: float = 0.002               # target spatial grid for precomputation [m]
    events: bool = True
    pothole_depth: float = 0.070
    pothole_length: float = 0.5
    pothole_frac: float = 1.0 / 3.0  # position as fraction of run_length
    hump_height: float = 0.060
    hump_length: float = 2.0
    hump_frac: float = 2.0 / 3.0
    event_post_window: float = 1.5  # event window extends this long after the event [s]
    washboard: bool = False          # Stage 3 corrugated section (Table 4)
    wb_start: float = 240.0          # [m]
    wb_length: float = 30.0          # [m]; a whole number of wavelengths
    wb_amp: float = 0.010            # corrugation amplitude [m] (assumed)
    wb_wavelength: float = 0.75      # [m], inside the 0.5-1 m range of Table 4

    @property
    def speed(self) -> float:
        """Vehicle speed [m/s]."""
        return self.speed_kmh / 3.6


@dataclass(frozen=True)
class SensorParams:
    """Sensor models, Section 3.10."""

    fs: float = 1000.0                 # sampling rate [Hz]
    accel_sigma: float = 0.003         # [m/s^2]
    accel_bits: int = 20
    accel_range_g: float = 8.0         # +/- full scale [g]; ADXL355 +/-8 g range (rule RV11; Round 1: 2 g)
    travel_sigma: float = 0.05e-3      # [m]
    travel_bits: int = 12
    travel_range: float = 0.060        # +/- full scale [m]; final design (RV12; Rounds 1-2: 0.040)
    loadcell_rel_sigma: float = 0.01
    loadcell_bias: float = 0.0         # relative bias of the static reading (tests only)
    current_sigma: float = 0.005       # [A]
    aaf_fc: float = 200.0              # anti-alias corner [Hz]
    fault_travel_stuck_at: float | None = None  # fault injection (tests only) [s]


@dataclass(frozen=True)
class ControllerParams:
    """Controllers A-E and supervisor, Section 3.13, Eq. 14-19."""

    f_ctrl: float = 500.0
    zeta_B: float = 0.5              # tuned (RV4, 60 mm stroke; RV13)
    zeta_C: float = 0.5              # tuned, common with Case D (RV4, 60 mm stroke; RV13)
    zeta_D: float = 0.5              # tuned (RV4, 60 mm stroke; RV13)
    rls_lambda: float = 0.995
    rls_p0: float = 0.005
    rls_a_min: float = 0.5           # update only when |a| exceeds this [m/s^2]
    rls_bound: float = 0.30          # +/- fraction of load-cell reading
    hp_corner: float = 0.3           # leaky-integrator corner [Hz]
    deriv_lp: float = 30.0           # derivative low-pass corner [Hz]
    guard_horizon: float = 0.020     # Th [s]
    guard_vth: dict[str, float] = field(default_factory=lambda: dict(GUARD_VTH))
    guard: bool = True               # Case E relative-motion guard (Eq. 19); False for the ablation
    sky_floor: float = 0.00           # off-state damping of the skyhook law as a fraction of the
                                     # on-state value (rule RV2; 0 = clipped on-off law of Round 1)
    guard_action: str = "soft"       # "soft": hold cmin (rule RV3); "stiff": hold cmax (Round 1)
    guard_trigger: str = "predict"   # "predict": predicted closure with |d'| > vth (Eq. 19);
                                     # "unload": observer packing force below guard_unload x mf g
    guard_unload: float = 0.5        # unloading fraction for the "unload" trigger (exploration only)
    guard_vth_scale: float = 1.0     # multiplier on vth(phi); set per class by the schedule (RV5)
    guard_travel_frac: float = 0.6   # soft guard suppressed while |dzs| > frac x smax (RV3)
    phi_reported: tuple[str, str, str] | None = None  # operator-selected class if it differs from
                                                      # the true one (Stage 3e, rule RV9)
    shock_g: float = 1.5
    shock_hold: float = 0.3
    shock_travel_frac: float = 0.6
    fault_stuck_time: float = 0.050
    fault_ignore_saturation: bool = True  # a reading held at full scale is saturation, not a stuck
                                          # sensor (rule RV11; Round 1: False)
    schedule: dict[tuple[str, str], float] = field(
        default_factory=lambda: dict(DEFAULT_SCHEDULE))
    floor_schedule: dict[tuple, float] = field(default_factory=lambda: dict(DEFAULT_FLOOR))
    guard_schedule: dict[tuple, float] = field(default_factory=lambda: dict(DEFAULT_GUARD_K))
    class_schedules: bool = True     # apply floor_schedule and guard_schedule to Case E (the
                                     # campaign sets the per-class values itself and turns this off)


@dataclass(frozen=True)
class SolverParams:
    """Integrator settings for the co-simulation loop (Section 3.13)."""

    method: str = "RK4"              # "RK4" compiled kernel (fastint.py) or "LSODA" reference
    rk4_h: float = 0.0               # RK4 sub-step [s]; 0 = automatic (fastint.auto_step)
    rtol: float = 1e-6               # LSODA reference solver only
    atol: float = 1e-9               # LSODA reference solver only
    max_step: float = 5e-4           # LSODA reference solver only
    t_runin: float = 2.0             # excluded from all metrics [s]


_NESTED = ("vehicle", "platform", "damper", "fruit", "road", "sensors",
           "controller", "solver")


@dataclass(frozen=True)
class ScenarioConfig:
    """Complete description of one simulated run."""

    case: str = "E"
    stage: str = "S2"                # study-stage label used in run names
    seed: int = 7
    pwm_lost: bool = False           # hardware fail-safe: i = 0 -> cs = cmin
    zeta_override: float | None = None  # replaces zeta_B/C/D or zeta(phi)
    # Multiplicative plant-only factors (Stage 3a Monte Carlo): keys ks, kc, cc,
    # gap, mf act on the plant; tau_a on the true actuator lag; noise on the
    # sensor noise levels. The controller keeps the nominal stored values.
    plant: tuple[tuple[str, float], ...] = ()
    vehicle: VehicleParams = field(default_factory=VehicleParams)
    platform: PlatformParams = field(default_factory=PlatformParams)
    damper: DamperParams = field(default_factory=DamperParams)
    fruit: FruitParams = field(default_factory=FruitParams)
    road: RoadParams = field(default_factory=RoadParams)
    sensors: SensorParams = field(default_factory=SensorParams)
    controller: ControllerParams = field(default_factory=ControllerParams)
    solver: SolverParams = field(default_factory=SolverParams)

    # ------------------------------------------------------------------
    def updated(self, **changes: Any) -> "ScenarioConfig":
        """Return a copy with changes; nested groups accept a dict.

        Example: ``cfg.updated(case="B", fruit={"gap_override": 1.0})``.
        """
        kw: dict[str, Any] = {}
        for key, val in changes.items():
            if key in _NESTED and isinstance(val, dict):
                kw[key] = dataclasses.replace(getattr(self, key), **val)
            else:
                kw[key] = val
        return dataclasses.replace(self, **kw)

    # ------------------------------------------------------------------
    def to_dict(self) -> dict[str, Any]:
        """Nested plain-dict export incl. derived quantities."""
        d = _plain(dataclasses.asdict(self))
        d["derived"] = {
            "mp": self.platform.mp,
            "mp_nominal": self.platform.mp_nominal,
            "ks": self.platform.ks,
            "kc": self.fruit.kc,
            "cc": self.fruit.cc,
            "gap": self.fruit.gap,
            "eth": self.fruit.eth,
            "speed_m_s": self.road.speed,
        }
        return d

    def to_yaml(self) -> str:
        """YAML-like text export (no PyYAML dependency)."""
        return _yaml_lines(self.to_dict(), 0)

    def param_hash(self) -> str:
        """12-hex SHA-256 of all parameters except identifiers (case, seed,
        stage), so runs of different cases/seeds on the same parameter set
        share a hash."""
        d = self.to_dict()
        for k in ("case", "seed", "stage"):
            d.pop(k, None)
        blob = json.dumps(d, sort_keys=True, default=str).encode()
        return hashlib.sha256(blob).hexdigest()[:12]

    def run_name(self) -> str:
        """Stage_Case_Road_Speed_Payload_Ripeness_Fill_Packing_Seed,
        e.g. ``S2_E_D_20_050_FR_P_LF_s0007``."""
        f = self.fruit
        return (f"{self.stage}_{self.case}_{self.road.road_class}_"
                f"{int(round(self.road.speed_kmh)):d}_"
                f"{int(round(100 * self.platform.payload_frac)):03d}_"
                f"{f.ripeness}_{FILL_CODE[f.fill]}_{PACKING_CODE[f.packing]}_"
                f"s{self.seed:04d}")

    @property
    def t_total(self) -> float:
        """Total simulated time = run-in + run_length / v [s]."""
        return self.solver.t_runin + self.road.run_length / self.road.speed


def _plain(obj: Any) -> Any:
    """Convert tuples-as-keys etc. into JSON/YAML friendly objects."""
    if isinstance(obj, dict):
        out = {}
        for k, v in obj.items():
            key = "|".join(k) if isinstance(k, tuple) else str(k)
            out[key] = _plain(v)
        return out
    if isinstance(obj, (list, tuple)):
        return [_plain(v) for v in obj]
    return obj


def _yaml_lines(d: dict[str, Any], indent: int) -> str:
    pad = "  " * indent
    lines: list[str] = []
    for k, v in d.items():
        if isinstance(v, dict):
            lines.append(f"{pad}{k}:")
            lines.append(_yaml_lines(v, indent + 1))
        else:
            if v is None:
                s = "null"
            elif isinstance(v, bool):
                s = "true" if v else "false"
            elif isinstance(v, float):
                s = repr(v)
            else:
                s = str(v)
            lines.append(f"{pad}{k}: {s}")
    return "\n".join(lines)


def demo_config(case: str = "E") -> ScenarioConfig:
    """Demo scenario: Class D, 20 km/h, 50 % payload, FR, partial fill,
    loose packing, seed 7, 120 m (events at 40 m and 80 m)."""
    return ScenarioConfig(
        case=case, stage="S2", seed=7,
        road=RoadParams(road_class="D", speed_kmh=20.0, run_length=120.0),
        fruit=FruitParams(ripeness="FR", fill="partial", packing="loose"),
        platform=PlatformParams(payload_frac=0.50),
    )
