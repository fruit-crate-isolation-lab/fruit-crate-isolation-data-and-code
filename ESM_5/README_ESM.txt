Online Resource 5 (ESM_5.zip) - unilateral tire experiment, half-step runs, paired analyses and figures
Article: Predicting Fruit Contact to Control Semi-Active Vibration Isolation in Mango Crates
Journal: Journal of Vibration Engineering & Technologies

All data are simulation outputs; the study made no physical measurements.

CONTENTS
  requirements.txt    pinned Python 3.12 environment of this folder (different from that of Online Resource 2)
  fruitcrate/         simulation package of Online Resource 2 with a unilateral tire law. One line differs: in fastint.py
                      the dynamic tire force of the compiled Runge-Kutta kernel is capped at 9.80665 times the sum of the
                      four masses, so that the normal load cannot become negative (article Eq. (6))
  contact.csv         180 runs with the unilateral tire (60 tasks; Cases D, E and E with the guard off)
  fine.csv            18 of these runs repeated at half the automatic integration step
  contact.py          regenerates contact.csv
  fine.py             regenerates fine.csv
  compare.py          paired comparison with the matching linear-tire runs of Online Resource 3 (article Table 9)
  data.py             paired statistics of the confirmation campaign (article Table 7 and Sects. 6.2-6.4 and 6.8)
  validate.py         checks the records against the values given in the article
  figures.py          Figs. 3-9, 13 and 15 of the article

QUICK START
The scripts read the records of Online Resource 3 from ../ESM_3. In the public repository the two folders already lie side
by side; otherwise unzip Online Resource 3 into a folder named ESM_3 next to this one. Then, from this folder:
  python -m venv .venv && source .venv/bin/activate
  python -m pip install -r requirements.txt
  python validate.py
  python compare.py
  python data.py
  python figures.py                          (writes journal_figures/)
To regenerate the runs in place:
  python contact.py && python fine.py && python validate.py

DESIGN OF THE EXPERIMENT
The 60 tasks cross road Classes C, D and E with 20 and 40 km/h, partly filled and full crates and road seeds 3001-3005, at
50 % payload with fully ripe fruit and loose fill. The controller schedule is that of the confirmation campaign, without
retuning. Case "off" is Case E with the guard disabled. fine.csv covers the six tasks at 40 km/h with seed 3001.

COLUMNS OF contact.csv AND fine.csv
  road, speed (km/h), fill, seed, case; total_impact_energy (J), n_impacts, peak_accel (m/s2, obstacle windows),
  rms_accel (m/s2), peak_travel (m), n_bumpstop, guard_fraction, tire_liftoff_time_s (time above the static unloading
  threshold, computed from the displacement before the force is capped).

Use this copy of fruitcrate for the unilateral tire only. The reference solver and the linear verification tools in it keep
the linear tire; for the baseline campaigns use Online Resource 2.
