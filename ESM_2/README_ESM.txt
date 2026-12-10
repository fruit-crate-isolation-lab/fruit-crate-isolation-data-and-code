Online Resource 2 (ESM_2.zip) - simulation code
Article: Fragility-Scheduled Semi-Active Vibration Isolation with a Predictive Relative-Motion Guard for Fruit-Crate Transport on Rough Roads
Journal: Journal of Vibration Engineering & Technologies
Prepared by: C.J.T.R.

CONTENTS
  requirements.txt          pinned Python 3.12 environment
  simulation/fruitcrate/    the simulation package (model, road, sensors, actuator, controllers A-E,
                            co-simulation, metrics, verification, campaign definitions and decision rules)
  simulation/scripts/       campaign runners, analysis and plotting scripts, timing budget, solver cross-check
  simulation/scripts/journal/
                            figures of the article: figs_journal.py (Figs. 2-10), make_fig1.py (Fig. 1, with the
                            pictorial generators in pictorials/), export_mechanism_run.py (representative run of Fig. 5)
  simulation/tests/         unit tests and verification suite (python tests/run_all.py)
  simulation/README.md      detailed description of the package

QUICK START (from the folder containing requirements.txt)
  python -m venv .venv && source .venv/bin/activate
  python -m pip install -r requirements.txt
  cd simulation
  python tests/run_all.py
  python scripts/run_demo.py
To reproduce the analyses and figures without re-running the campaigns, unzip Online Resource 3 into the
'simulation' folder (it provides results/campaign_r3 and figure_data/; Online Resource 4 adds the records of
Rounds 1 and 2 and Stage 4), then run
  python scripts/analyze_campaign.py          (FRUITCRATE_ROUND=1, 2 or 3; default 3)
  python scripts/journal/figs_journal.py
To re-run a campaign from scratch: FRUITCRATE_ROUND=3 python scripts/run_round3.py all
(Rounds 1 and 2: FRUITCRATE_ROUND=1 or 2 python scripts/run_campaign.py K S1 T S2 S3; Stage 4: run_stage4.py).

NUMBERING USED IN CODE COMMENTS AND README
Comments and the README refer to the equation and section numbers of the long-form study report from which
the article was condensed. The correspondence with the article is:
  Eq. 1-4 (equations of motion) -> article Eqs. (1)-(4);  Eq. 5 (damper) -> (5);  Eq. 6 (packing/contact) -> (7)-(8);
  Eq. 7 (bump stops) -> (6);  Eq. 10-11 (road) -> (9)-(10);  Eq. 14 (skyhook) -> (11);  Eq. 15 (payload schedule) -> (12);
  Eq. 16-17 (recursive least squares) -> Sect. 4.2;  Eq. 18 (fragility schedule) -> (13);  Eq. 19 (guard) -> (14)-(15);
  Eq. 20 (actuator lag) -> (16);  Eq. 30 (impact energy) -> (17);  Eq. 31 (Bruise Risk Index) -> (18).
  Section 3.6 model -> article Sect. 3.2;  3.7 road -> 3.4;  3.8 fruit classes -> 3.5;  3.10 controllers -> 4;
  3.12 electronics -> Online Resource 1, S6;  3.13 co-simulation -> 5.1;  3.15 decision rules -> Online Resource 1, S2;
  3.16-3.17 indicators -> 5.3;  3.19 statistics -> 5.6;  3.20 verification -> 5.7 and Online Resource 1, S4;
  3.22 data management -> Online Resource 1, S7.  Rules DR1-DR13 and RV1-RV15 are reproduced in Online Resource 1, S2.

The study is computational; no physical measurements were made.
