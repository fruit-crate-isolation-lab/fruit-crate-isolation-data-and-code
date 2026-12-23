Online Resource 2 (ESM_2.zip) - simulation code
Article: Predicting Fruit Contact to Control Semi-Active Vibration Isolation in Mango Crates
Journal: Journal of Vibration Engineering & Technologies
Prepared by: C.J.T.R.

CONTENTS
  requirements.txt          pinned Python 3.12 environment
  simulation/fruitcrate/    the simulation package (model, road, sensors, actuator, controllers A-E,
                            co-simulation, metrics, verification, campaign definitions and decision rules)
  simulation/scripts/       campaign runners, analysis and plotting scripts, timing budget, solver cross-check
  simulation/scripts/journal/
                            figures: figs_journal.py, make_fig1.py (Fig. 1, with the pictorial generators in
                            pictorials/), export_mechanism_run.py (representative run of Fig. 10)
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

FIGURE NUMBERS
The scripts write their files under the figure numbers of an earlier layout. The correspondence with the article is:
  Fig1 -> Fig. 1;  Fig2 -> Fig. 2;  Fig5 -> Fig. 10;  Fig6 -> Fig. 11;  Fig7 -> Fig. 12;  Fig8 -> Fig. 14;  Fig10 -> Fig. 16.
Fig3, Fig4 and Fig9 of the scripts are not used in the article. Figs. 3-9, 13 and 15 of the article come from Online
Resource 5.

NUMBERING USED IN CODE COMMENTS AND README
Comments and the README refer to the equation and section numbers of the long-form study report from which
the article was condensed. The correspondence with the article is:
  Eq. 1-4 (equations of motion) -> article Eqs. (1)-(3);  Eq. 5 (damper) -> stage row of Eq. (2);
  Eq. 6 (packing/contact) -> (4)-(5);  Eq. 7 (bump stops) -> Sect. 3.2, text after Eq. (3);  Eq. 10-11 (road) -> (10)-(11);
  Eq. 14 (skyhook) -> (12);  Eq. 15 (payload schedule) -> (15);  Eq. 16-17 (recursive least squares) -> (16)-(18);
  Eq. 18 (fragility schedule) -> (20)-(21) and Algorithm 1;  Eq. 19 (guard) -> (22) and Algorithm 2;
  Eq. 20 (actuator lag) -> (23);  Eq. 30 (impact energy) and Eq. 31 (Bruise Risk Index) -> (24).
  Section 3.6 model -> article Sect. 3.2;  3.7 road -> 3.5;  3.8 fruit classes -> 3.6;  3.10 controllers -> 4;
  3.12 electronics -> Online Resource 1, S6;  3.13 co-simulation -> 5.1;  3.15 decision rules -> Online Resource 1, S2;
  3.16-3.17 indicators -> 5.3;  3.19 statistics -> 5.5;  3.20 verification -> 5.6, 6.1 and Online Resource 1, S4;
  3.22 data management -> Online Resource 1, S7.  Rules DR1-DR13 and RV1-RV15 are reproduced in Online Resource 1, S2.

The study is computational; no physical measurements were made.
