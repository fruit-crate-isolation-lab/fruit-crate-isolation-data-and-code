# Round 2 revision rules (written before any Round 2 run; see rules_written_at.txt)

Design exploration that informed these rules used only training seeds 1 and 2.

RV1  Fruit support. Unilateral packing support: the fruit rests on the packing under gravity, separates when
     the packing force would become tensile, flies and lands again at d = d_st = mf g / kc. Each landing is an
     impact (Eq. 30, side code 0); top and bottom closures as before. Contact stiffness re-checked with rule DR1
     on seeds 201-210 (stage K). Verification check 9 added.
RV2  Control law. Skyhook law with an off-state floor alpha: c = c_on if vp (vp - vv) > 0, else
     max(cmin, alpha c_on). alpha is common to Cases C, D and E; alpha = 0 is the Round 1 law.
RV3  Guard. Predicted closure (top, bottom or landing) within Th = 20 ms with |d'| > k vth(phi): hold cmin
     (soft) for Th; suppressed while |dzs| > 0.6 smax; the supervisor's shock-mode travel rule keeps priority.
RV4  Tuning conditions. Latin square over road (C, D, E) x speed (10, 20, 40 km/h) x payload (25, 50, 100 %),
     9 combinations x training seeds 1-2 = 18 runs per candidate and class. B: zeta_B 0.1-1.0 on the six
     loose-fill classes; C/D: common (zeta, alpha), zeta in {0.3,...,0.7}, alpha in {0, 0.25, 0.5, 0.75}.
     Objective: geometric-mean BRI; no bump-stop contact in any training run; ties -> smaller mean peak
     relative fruit displacement; if no candidate avoids contact, the smallest peak travel.
RV5  Case E schedule. For each of the 18 classes: zeta(phi) in {0.3,...,0.7} and guard multiplier
     k(phi) in {off, 4, 2, 1}; alpha as tuned for C/D; objective and tie rule as RV4; constraints: no
     bump-stop contact and mean peak platform acceleration <= 1.10 x tuned Case D of the class.
RV6  Stage 1 repeated with the revised model on seeds 2001-2003, preliminary zeta_B = zeta_CD = 0.5,
     alpha = 0.5; fs rule DR3 unchanged.
RV7  Seeds: training 1-2; K 201-210; S1 2001-2003; evaluation 2001-2005; Monte Carlo 5001 + i; probe
     2001-2003; cross-check 2001.
RV8  Guard ablation: Case E with its guard toggled against the schedule in the fully ripe Stage 2 cells
     (both fills, 360 runs); judgement as DR7 (paired ratio of cumulative impact energy, CI excludes 1).
RV9  Stage 3e, value of the fragility information: Case E told the opposite ripeness extreme (MG <-> FR)
     vs correctly informed Case E and Case D; Class C, D, E x 10, 20, 40 km/h x 50 % x MG/FR x
     partial/full x seeds 2001-2003 (108 tasks, Cases A, D, E, Ex).
RV10 Targets T1-T7, acceptance rules of Table 15, and rules DR8-DR13 unchanged; T2 evaluated as in Round 1
     (RMS acceleration relative to Case B) with the BRI version reported as secondary; T7 loop timing by the
     timing budget (scripts/timing_budget.py). Round 1 is reported as the first design iteration.

RV11 (added before the restart of Round 2, see rules_rv11_written_at.txt). While testing the revised guard, the
     sensor model was found to latch a sensor fault whenever the bed or platform accelerometer saturated at its
     +/-2 g range for more than 50 ms (the reading is constant at full scale, which the stuck-signal check treats as
     a frozen sensor); the semi-active cases then ran at the fixed mid-range damping for the rest of the run. Round 2
     configures the ADXL355 for its +/-8 g range and treats a reading at full scale as saturation, not as a stuck
     signal. Stages K, S1 and T of Round 2, which had started before this was found, were discarded and restarted
     (their partial outputs are kept in aborted_before_RV11/). Round 1 ran with the original sensor settings; the
     extent of the fault latching in Round 1 is reported with the Round 1 results.

RV4/RV5 amended together with RV11 (before the restart; see rules_rv11_written_at_2.txt). A re-check of the design
     exploration with the corrected sensors (training seed 1) showed that at fs = 2.5 Hz the damping that suits a
     soft stage lies above zeta = 0.7 and that the best off-state floor differs between fill levels. The zeta grid of
     RV4 and RV5 becomes {0.3, 0.5, 0.7, 0.9, 1.1}. RV5 becomes a two-step search per fragility class: step 1 chooses
     (zeta(phi), alpha(phi)) from the RV4 grid with the guard off; step 2 chooses k(phi) in {off, 4, 2, 1} at that
     (zeta, alpha). Objective, constraints and tie rule are unchanged at both steps. Cases C and D keep one common
     (zeta, alpha), because they have no fragility information.

DR1 reading (decided after stage K of Round 2, before stage S1 was re-run; see dr1_reading_at.txt). In Round 2 the
     first doubling (2e5 -> 4e5 N/m) met the 5 % criterion but the next two did not, so the literal "smallest level
     for which doubling passes" would select a level that is not converged. The level used is the smallest from which
     every further doubling meets the criterion (1.6e6 N/m); for Round 1 this reading gives the same 8e5 N/m. The
     Stage 1 runs made with 2e5 N/m were discarded (aborted_kimp_rule/). Reported as a departure in Chapter 4.

S4 (exploratory, added after the Round 2 tuning results and before any Round 2 evaluation result was seen; see
     s4_written_at.txt). Travel-budget sensitivity: the Round 2 tuning showed that the bump-stop constraint at the
     selected fs = 2.5 Hz removed the guard and most class-specific settings of Case E. Stage 4 repeats the Round 2
     tuning with a free stroke (and travel-sensor range) of 60 mm instead of 40 mm, all other settings unchanged:
     Case B by RV4, Cases C/D by RV4, Case E by RV5 (step 1 is identical to the C/D grid runs, because Case E with
     the guard off is the same controller as Case D, so those runs are reused per class; step 2 runs the guard
     multipliers), on the six loose-fill classes. Evaluation: the Stage 2 loose-fill cells (3 roads x 4 speeds x
     25/50/100 % payload x 3 ripeness x 2 fill) on seeds 2001-2002, Cases A-E. Reported as an exploratory design
     sensitivity; it is not used to judge the engineering targets.
