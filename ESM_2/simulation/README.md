# fruitcrate: simulation starter package

Simulation starter code for **"Adaptive Semi-Active Vibration Isolation for Philippine
Fruit-Crate Transport"** (mango crates on a light truck). It implements the
methods of the article: a 4-DOF wheel, bed, platform and fruit model with a packing-contact law, ISO 8608
road synthesis with discrete events, sensor and actuator models, isolation Cases A to E,
a discrete-time co-simulation loop, the performance metrics, and the Section 3.20
verification checks.

Code version `0.1.0`.

> **Status: parameters from published sources and stated assumptions; study results are in
> `results/campaign_r1/` (Round 1, first design), `results/campaign_r2/` (Round 2, revised design),
> `results/campaign_r2_s4/` (exploratory Stage 4, 60 mm stroke) and `results/campaign_r3/` (Round 3,
> final design, on which the engineering targets are judged), reported in the results.** Every numerical value in
> `fruitcrate/params.py` is a design estimate for the reference vehicle (Suzuki Carry 1.5
> Dropside, rear wheel station), the isolation platform, the packing and the 'Carabao' mango,
> taken from published sources, data sheets and standard relations. The study is purely
> computational and makes no physical measurements; parameter uncertainty is handled by the
> sensitivity and Monte Carlo stages. The drop-derived bruise thresholds
> `Eth = factor x mf g x 0.5 m` (about 1.47 / 1.10 / 0.74 J for MG / PR / FR, with assumed
> ripeness factors 1.0 / 0.75 / 0.5) enter only the secondary threshold check. The package
> defaults are the final design (Round 3): a 60 mm free stroke, unilateral fruit support, the
> skyhook law with an off-state floor, the soft predictive guard, and the contact stiffness, stage
> natural frequency, damping ratios and Case E schedule selected by the decision rules. The demo outputs are illustrations of
> one road realization.

---

## 1. Install

Use Python 3.12 or newer. The pinned versions were installed exactly as written, and the full
test suite of this version (27 unit tests and 10 verification checks) passed on Python 3.12.3.

```bash
cd code                                   # folder that holds requirements.txt
python -m venv .venv
. .venv/bin/activate                      # Windows: .venv\Scripts\activate
python -m pip install -r requirements.txt
```

The simulation needs numpy, scipy, numba, pandas, matplotlib, python-control and pyarrow; the
analysis scripts also use statsmodels (mixed-effects models and Holm correction, Section 3.19).
SALib (Sobol sensitivity) is pinned for optional work and is not imported. The tests use only
the standard library (`unittest`).

## 2. Run

Run all commands from the `simulation/` folder:

```bash
python -m fruitcrate.verify          # Section 3.20 checks 1-10, PASS/FAIL with numbers
python tests/run_all.py              # 27 unit tests + the verification suite
python tests/run_all.py --quick      # unit tests only
python scripts/run_demo.py           # Cases A-E demo + impact run -> results/demo_*.csv/png
python scripts/plot_verification.py  # results/verification_*.png

# the simulation campaigns of the methods (Sections 3.15.1 and 3.15.2; rules DR1-DR13, RV1-RV11)
python scripts/run_campaign.py K     # contact-stiffness convergence (DR1)
python scripts/run_campaign.py S1    # Stage 1 screening; selects the stage natural frequency (DR3)
python scripts/run_campaign.py T     # tuning of Cases B, C, D and the Case E schedule (RV4-RV5)
python scripts/run_campaign.py S2    # Stage 2 core factorial and the guard ablation (RV8)
python scripts/run_campaign.py S3    # Stages 3a-3e
python scripts/xcheck.py             # compiled solver versus reference solver (DR13)
python scripts/run_stage4.py all     # exploratory Stage 4: 60 mm free stroke (with FRUITCRATE_ROUND=2)
python scripts/run_round3.py all     # Round 3: final design (60 mm), tuning completion and confirmation
python scripts/analyze_campaign.py   # statistics of Targets T1-T7 -> results/campaign_r<k>/analysis.json
python scripts/analyze_stage4.py     # Stage 4 statistics -> results/campaign_r2_s4/analysis_s4.json
python scripts/plot_campaign.py      # result figures -> results/campaign_r<k>/figs/
python scripts/plot_case_e.py        # Case E against Case D, all comparisons -> figs/fig_case_e.png
python scripts/timing_budget.py      # worst-case loop timing of Case E (T7) -> results/timing_budget.json
```

The campaign scripts run Round 3 by default; set `FRUITCRATE_ROUND=1` or `2` to rerun the first
campaign (bilateral support, clipped on-off skyhook, stiff guard, single-point tuning) or the
second (revised design, 40 mm stroke). Rounds 1 and 2 keep their 40 mm stroke regardless of the
package defaults. Round 3 is run by `scripts/run_round3.py` (the K, S2 and S3 stages with the
Round 3 seeds; `run_campaign.py` stages S1 and T are not used in Round 3). Each campaign stage runs its tasks
in two worker processes (change with a second argument, e.g. `python scripts/run_campaign.py
S2 4`), appends one CSV row per run to `results/campaign_r<k>/<stage>.csv`, and resumes where
it stopped if interrupted. Decisions taken by the rules (contact stiffness, stage natural
frequency, tuned damping ratios and off-state floor, the Case E schedule) are written to
`settings.json` in the round's folder, and the wall-clock time of every stage to
`stage_times.json`. `RULES_round2.md` and `RULES_round3.md` record the revision rules with the
times they were written.

The RHS uses plain Python floats and a precomputed road grid.

### Minimal API

```python
from fruitcrate.params import demo_config
from fruitcrate.simulate import run, run_cases

cfg = demo_config("E")                       # S2_E_D_20_050_FR_P_LF_s0007
res = run(cfg, out_dir="results/runs")       # one case; Parquet + JSON written
allc = run_cases(cfg)                        # A-E on the SAME road, BRI (always defined) filled in
allc["E"].metrics["rms_accel"], allc["E"].events, allc["E"].timeseries
cfg.updated(case="D", fruit={"ripeness": "MG", "fill": "full"}, road={"speed_kmh": 40})
```

Helpers:

- `controllers.tune_passive(cfg)`: grid search of zeta_B over {0.1, ..., 1.0} for minimum
  RMS acceleration.
- `controllers.optimize_schedule(cfg, ...)`: a compact form of Eq. 18 for quick studies. The
  campaign itself tunes the schedule with `scripts/run_campaign.py T` under rules RV4 and RV5
  (geometric-mean BRI over the nine road-speed-payload combinations of the training Latin
  square x training seeds 1-2; first (zeta, alpha) with the guard off, then the guard
  multiplier k in {off, 4, 2, 1}; peak acceleration <= 1.10 x Case D, no bump-stop contact,
  ties broken by peak relative displacement).
- `simulate.kimp_convergence(cfg)`: repeats a run with 2 x kimp.

## 3. Mapping to the methods

| Methods item | Module / function |
|---|---|
| Plant, Eq. 1-8 (fruit, platform, bed, wheel; damper Fd; unilateral or bilateral packing + contact Fc; bump stops Fbs) | `model.make_rhs`, `contact_force`, `bumpstop_force`, `plant_params`; compiled: `fastint.py` |
| Natural frequencies, Eq. 9 | `model.natural_frequencies`, `model.modal_frequencies` |
| Road: ISO 8608 PSD and sinusoidal superposition, Eq. 10-11; x = v t, Eq. 12; raised-cosine events, Eq. 13 (Section 3.7) | `road.synthesize_road`, `road.iso8608_psd`, `RoadProfile.make_zr_of_t` |
| Sensors (Section 3.10) | `sensors.SensorSuite` |
| Case A rigid, Case B passive | `controllers.PassiveController`, `params.PlatformParams.ks_rigid/cs_rigid` |
| Case C skyhook with off-state floor max(cmin, alpha con), Eq. 14 (alpha = 0: clipped on-off law of Round 1) | `controllers.SkyhookController` |
| Case D adaptive c_on, Eq. 15; RLS payload estimator, Eq. 16-17 | `controllers.AdaptiveSkyhookController`, `RLSMassEstimator` |
| Case E schedule zeta(phi), alpha(phi), k(phi), Eq. 18; soft predictive guard, Eq. 19 | `controllers.FragilityController`, `FruitObserver`, `schedule_zeta`, `optimize_schedule` |
| Supervisor: shock mode, fault -> mid-range (saturation is not a stuck signal, RV11), rate limit; `pwm_lost` fail-safe | `controllers.Supervisor`, `actuator.SemiActiveActuator` |
| Campaigns, decision and revision rules (Sections 3.15.1-3.15.2) | `campaign.py`, `scripts/run_campaign.py`, `scripts/run_stage4.py`, `scripts/xcheck.py` |
| Statistics (Section 3.19) and the results figures | `scripts/analyze_campaign.py`, `scripts/analyze_stage4.py`, `scripts/plot_campaign.py` |
| Loop-timing budget (Section 3.12.1, T7) | `scripts/timing_budget.py` |
| Actuator: delay, lag, limits, current map Eq. 20-21, control power Eq. 27 | `actuator.py` |
| Co-simulation loop (Section 3.13) | `simulate.run`, `simulate._integrate_tick` |
| Metrics, Eq. 24-31 (Sections 3.16-3.17); % improvement, Eq. 28; BRI, Eq. 31; impact-energy exceedance curve and dominance (threshold check) | `metrics.compute_metrics`, `percent_improvement`, `bri`, `energy_grid`, `exceedance_curve`, `dominates` |
| Verification (Section 3.20) | `verify.py`, `scripts/plot_verification.py` |
| Run naming and Parquet storage (Section 3.22) | `ScenarioConfig.run_name`, `RunResult.save` |

## 4. Implementation notes (choices made where the method leaves freedom)

### Coordinates and gap

- States are measured from static equilibrium, so gravity does not appear in the platform,
  bed and wheel equations.
- Unilateral support (default, Round 2): the fruit rests on its packing under gravity with the
  static compression d_st = mf g / kc. The packing force is min(kc d + cc d', mf g) while
  d < d_st and mf g otherwise, so the packing never pulls on the fruit; the fruit separates,
  moves under gravity alone and lands again when d returns to d_st. Each
  landing is located exactly and counted as an impact (side code 0) when |vrel| >= 0.01 m/s.
- Bilateral support (`FruitParams(support="bilateral")`, Round 1): the packing acts in tension
  and compression, and the free gap delta is symmetric about the static equilibrium (Eq. 6 as
  first written).

### Road

- The sinusoidal sum is evaluated once on a uniform spatial grid (dx <= 2 mm).
- The grid evaluation is an exact inverse DFT because the spatial frequencies are equally
  spaced. A unit test checks it against the direct sum at grid nodes to within 1e-10 m.
- Inside the RHS the grid is linearly interpolated with plain floats, at about 0.3 us per
  call. Evaluating 2,000 to 3,000 cosines per call would cost tens of us.
- Equally spaced components repeat every 1/dn. The spacing is therefore
  `dn = min(0.005, 1/(L_total + 1 m))` cycles/m, so a realisation never repeats within a
  run. As a result, the same seed gives different realisations for different run lengths.
- Phases come from `numpy.random.default_rng(seed)`. Sensor noise comes from a separate
  stream, `default_rng([seed, 1])`, so all cases of a scenario see identical road and
  noise.
- The upper band limit can be set to 2.83 cycles/m with `road={"n_max": 2.83}`.
- Events sit at 1/3 and 2/3 of `run_length`, measured from x = 0 (100 m and 200 m for
  300 m; 40 m and 80 m for 120 m).

### Event window

- An event window runs from the time the wheel reaches the event to **1.5 s after it
  leaves the event**. This is one reading of "1.5 s after it"; change it with
  `RoadParams.event_post_window`.

### Co-simulation loop

- The controller runs at 500 Hz and the sensors at 1 kHz.
- The command computed at tick k is applied during tick k+1 (one-period delay, zero-order
  hold).
- Within a tick, cs follows the first-order lag analytically,
  `cs(t) = c_tgt + (c0 - c_tgt) exp(-(t - t0)/tau_a)`. cs is therefore updated at sub-tick
  resolution and stays continuous across ticks.
- Integration uses a compiled fixed-step solver (`fastint.py`, Numba): classical
  fourth-order Runge-Kutta on sub-steps of at most 0.1 ms with h * omega_max <= 0.08 for the
  fastest natural frequency of the configuration, output at the 1 kHz sample instants.
  `SolverParams(method="LSODA")` selects the reference solver (`solve_ivp`, rtol 1e-6,
  atol 1e-9, max_step 0.5 ms), used for the cross-check of verification check 8 and DR13.
- Gap closure and re-opening are located exactly on each side: the root of the event
  function is found on the cubic Hermite interpolant of the relative displacement inside
  the sub-step, and the step is repeated up to that instant. After a closure, that side is
  watched for re-opening before it is re-armed. This finds re-closures and closures on the
  opposite side.
- Every closure is logged. Closures with |vrel| < 0.01 m/s are not counted as impacts.
- Cases A and B use the same loop, so all cases share one numerical treatment.

### Anti-alias filter

- The RHS keeps eight states, so the 200 Hz first-order prefilter is modelled by its
  Tustin discretisation at 1 kHz, applied to the noisy samples. This approximates, but is
  not identical to, analog filtering before sampling.

### Estimators

- Absolute velocities come from leaky integration, 1/(s + 2*pi*0.3).
- Relative velocity comes from a filtered derivative of the measured travel,
  s/(tau s + 1) with a 30 Hz corner.
- Both are Tustin-discretised at 1 kHz.
- The RLS regression is `m_hat * a = -ks * dzs - Fd_est`. Fd_est is computed from the
  controller's internal actuator model (delay + lag) and neglects the fruit and bump-stop
  forces.
- In a unit test the estimate converges from a ±20 % biased load-cell start to within a
  few percent of the true mp (final 89.5 kg vs 87.5 kg true, 60 m run). A small positive
  bias remains.

### Case E guard

- The observer integrates `d'' = -Fc(d, d')/mf - zp''_meas` (semi-implicit Euler, 4
  sub-steps per ms) with the unilateral packing law, using the fruit class reported by the
  operator.
- The prediction holds the latest measured acceleration constant over Th = 20 ms and looks
  for a gap closure or a landing.
- Soft guard (Round 2): if the predicted closure or landing has |d'| > k(phi) vth(phi), the
  controller holds cmin for Th. The guard is suspended while |travel| > 0.6 smax. k(phi) is
  the class guard multiplier of the schedule (off = guard disabled). The Round 1 guard held
  cmax (`guard_action="stiff"`).

### Supervisor

Priority, from highest to lowest:

1. `pwm_lost` (hardware): forces i = 0, so cs = cmin.
2. Latched sensor fault: mid-range damping. A fault is any of zp'', zv'' or dzs stuck for
   more than 50 ms, or non-finite or out of range. A reading held at full scale is treated
   as saturation, not as a stuck signal (rule RV11; `fault_ignore_saturation`). The
   accelerometers use the +-8 g range of the ADXL355.
3. Guard (Case E): cmin for Th (soft guard), suspended near the end of travel.
4. Shock-mode travel-limiting rule.
5. Normal law.

The rate limit and the [cmin, cmax] saturation are applied last.

### Case B

- Case B is a conventional passive damper: no current and zero control energy.

### Parameter hash

- The parameter hash (SHA-256, 12 hex characters) covers all parameters except `case`,
  `seed` and `stage`. Runs of different cases and seeds on one parameter set therefore
  share a hash.

### Metric definitions

- **Settling time:** the time from event onset until the 0.2 s trailing running RMS,
  having exceeded 110 % of the pre-event RMS (1 s before onset), first returns within
  110 %. It is 0 if the RMS never exceeds 110 %, and NaN if it has not returned before
  the next event, 5 s, or the end of the run.
- **RMS metrics** exclude the event windows. **Peak metrics** cover the whole analysis
  window, apart from per-event peaks.
- **VDV with ISO 2631-1 Wk** is supplementary. The Wk weighting is built from the analog
  transfer functions and discretised by the bilinear transform. The analog gain matches
  the ISO tabulated factors to within 0.1 % (verify item I2).
- **Fruit-weighted dose** is exploratory: the platform acceleration is passed through the
  linear packing transmissibility, followed by a fourth-power dose. The Miner-type sum is
  also exploratory.
- **Tyre contact monitor** (the methods assumption 3). The static wheel load is
  W0 = (mt + mv + mp + mf) g. Eq. 4 applies -kt (zt - zr) to the wheel, so the dynamic
  tyre force kt (zt - zr) is positive in tension, i.e. when the tyre unloads relative to
  static. Lift-off is flagged at every 1 kHz sample where kt (zt - zr) > W0, that is,
  where the total tyre force W0 - kt (zt - zr) would be negative. The run reports three
  metrics over the analysis window:
  - `tire_liftoff_count`: number of separate lift-off episodes (rising edges).
  - `tire_liftoff_time_s`: total flagged duration.
  - `max_tire_unload_ratio`: max kt (zt - zr) / W0.

## 5. Outputs

`run()` returns a `RunResult` with five parts:

- `timeseries`: pandas, uniform 1 kHz. Columns are t, zr, states, accelerations,
  rel_disp, travel, cs, cs_cmd, Fd, damper power, current, drive power, measured channels,
  mp_hat, mode flags, `tire_force_dyn` = kt (zt - zr) and the boolean `tire_liftoff`.
- `events`: one row per gap closure, with t, side, vrel, E and counted.
- `metrics`: a dict.
- `metadata`: run name, seed, parameter hash, code version, case, scenario, solver
  statistics, road info and runtime.
- `runtime_s`.

`RunResult.save(dir)` writes three files:

- `<name>_timeseries.parquet`
- `<name>_impacts.parquet`
- `<name>_meta.json` (metadata, metrics and the full parameter set)

Run names follow `Stage_Case_Road_Speed_Payload_Ripeness_Fill_Packing_Seed`, for example
`S2_E_D_20_050_FR_P_LF_s0007`. The codes are:

- Fill: P (partial), F (full).
- Packing: NP (none), LF (loose fill), FL (formed liner).

## 6. Campaign results (the results)

All campaigns of the results were run with this package. Round 3 is the final design (60 mm free
stroke) on which the engineering targets are judged; Rounds 1 and 2 and the exploratory Stage 4
are reported as design iterations.

| Folder | Content |
|---|---|
| `results/campaign_r1/` | Round 1: stages K, S1, T_ref, T_bd, T_dref, T_e, S2, S2G, S3a-S3d, S3dS, X (15,998 runs); `fault_latch_check.json` (sensor-fault latching in Round 1) |
| `results/campaign_r2/` | Round 2: stages K, S1, T_ref, T_b, T_cd, T_dref, T_e1, T_e2, S2, S2G, S3a-S3e, S3dS, X (24,494 runs); `RULES_round2.md` with the revision rules and the times they were written; `aborted_*` folders with the 882 discarded runs |
| `results/campaign_r2_s4/` | Exploratory Stage 4 (60 mm free stroke): re-tuning and a reduced Stage 2 (5,724 runs) |
| `results/campaign_r3/` | Round 3 (final design): T_dref (18 classes), T_e1 and T_e2 (12 classes), K (verification), S2, S2G, S3a-S3e, S3dS, X (18,206 runs); `RULES_round3.md` with rules RV12-RV15 and the time they were written; the reused Stage 4 tuning tables |
| `results/timing_budget.json` | Worst-case loop timing of Case E on the ESP32 (Target T7) |

In each round's folder:

- `<stage>.csv` - one row per run (scenario, seed, every indicator, the counted impact energies
  and the computation time of the run);
- `settings.json` - the values fixed by the rules (contact stiffness, stage natural frequency,
  free stroke, damping ratios, off-state floor, Case E schedule); `*_decision.csv` - the tables
  behind them;
- `stage_times.json` - wall-clock time of every stage;
- `analysis.json` and `table_*.csv` - the statistics of Targets T1-T7;
- `figs/` - the result figures (the figures of the results come from `campaign_r3/figs/`).

Round 3 in brief (Stage 2, all fruit-bearing cells, geometric means): the full system of Case E
lowered the Bruise Risk Index by 96.0 % relative to rigid mounting, by 37.9 % relative to passive
isolation and by 23.9 % relative to Case D (95 % CI 20.3 to 27.5 %), significantly in all six
fragility classes, at 5.2 % higher peak platform acceleration and practically unchanged RMS
acceleration. Compliance (93.5 %), payload adaptation (a further 7.9 %) and fragility adaptation
contributed significantly; fixed-gain semi-active control (a further 11.4 %) was not significant
(Holm p = 0.098). For fully ripe fruit in partly filled crates (Target T3), Case E had 16.0 % less
impact loading than Case D (95 % CI 0.4 to 27.2 %) with a peak-acceleration bound of 1.046, and the
guard cut the impact energy of fully ripe fruit by 17.6 % (partly filled) and 12.0 % (full crates).
Targets T1, T3, T5, T6 and T7 are met, T4 is characterized without an overall conflict, and T2 is
met only on the secondary fruit indicator. The advantage of Case E was smallest at the 50 %
payload, and Stage 3e (50 % payload only) showed no advantage over Case D.

Round 2 in brief: with the 40 mm stroke the Case E schedule chose the Case D setting in five of
the six loose-fill classes, and Cases D and E tied (T3 and T5 not met). Stage 4 indicated that
the 60 mm stroke lets the schedule act (Case E 0.767 times Case D), which Round 3 confirmed on new
roads.

Computation (wall-clock time, with computation time in brackets): Round 1 2.04 h (3.99 h), Round 2
4.02 h (7.91 h), Stage 4 0.93 h (1.83 h) and Round 3 3.41 h (6.72 h), on a two-core virtual
machine; a run took about 1 s of computation with the compiled solver.

The package defaults in `params.py` are the final design values (Round 3), so the demo and the
verification suite use the final study settings; the designs of Rounds 1 and 2 (40 mm stroke)
are selected by the campaign module when `FRUITCRATE_ROUND=1` or `2`.

The demo (`scripts/run_demo.py`) shows one road realization for illustration; the study
results are those of the campaigns, not of the demo.

## 7. Limitations

- Parameters come from published sources, data sheets and stated assumptions (the ripeness
  factors on Eth, the packing values and the banana probe mass are assumed). The model is
  verified but not validated against measurements.
- One representative fruit is modelled as a single DOF resting on one packing element. It can
  lift off and land, but there is no fruit-to-fruit interaction, no stack effects and no
  rotation.
- The tyre is a linear spring that can carry tension, so wheel lift-off is **not
  modelled**.
  - Lift-off is **monitored and reported**: `tire_liftoff_count` (episodes) and
    `tire_liftoff_time_s` (total duration) over the analysis window, plus the per-sample
    flag `tire_liftoff`. See Section 4.
  - A 70 mm pothole exceeds the ~16 mm static tyre deflection, and the monitor flags
    lift-off at both demo events.
  - Event-window responses are therefore likely misstated relative to a lift-off model.
- The anti-alias filter is digital, as described in Section 4. The Wk bilinear transform
  has no pre-warping, which costs about 1.6 % gain at 63 Hz.
- The RLS regression neglects the fruit and bump-stop forces. It shows a small positive
  bias of a few percent.
- The rate limit of 1.5e6 N s/m per s allows 3000 N s/m per 2 ms tick, which exceeds the
  full damper range, so it never binds at 500 Hz.
- The soft 2.5 Hz stage needs travel: with a 40 mm free stroke (Rounds 1 and 2) the bump-stop
  constraint of the tuning rules decided the settings and kept the Case E guard off in most
  classes; the final design uses 60 mm. Travel is measured from the loaded equilibrium (static
  deflection about 40 mm at 50 % payload and 68 mm at full load), so a built platform needs a
  ride-height adjustment or progressive springs.
- All tuning (Rounds 2 and 3 and Stage 4) uses the same training roads (seeds 1-2); evaluation
  seeds were never used for tuning, and Round 3 uses seeds no earlier stage used.
