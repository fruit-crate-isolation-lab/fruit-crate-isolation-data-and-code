Online Resource 3 (ESM_3.zip) - data of the confirmation campaign (Round 3, final design) and figure source data
Article: Predicting Fruit Contact to Control Semi-Active Vibration Isolation in Mango Crates
Journal: Journal of Vibration Engineering & Technologies
Prepared by: C.J.T.R.

All data are simulation outputs; the study made no physical measurements.

CONTENTS
  results/campaign_r3/      every run of the confirmation campaign (18,206 runs) and the analysis output
      RULES_round3.md, rules_written_at.txt   rules RV12-RV15 as written before the first Round 3 run, with the time
      settings.json            design settings, tuned damping ratios and Case E schedule (zeta, alpha, guard multiplier)
      T_*.csv, *_decision.csv  tuning runs on training seeds and the decisions taken by the pre-specified rules
      K.csv, K_decision.csv    contact-stiffness check (rule DR1)
      S2.csv                   Stage 2 core factorial (one row per run; Cases A-E share road realizations)
      S2G.csv                  guard ablation (Case E with the guard toggled, fully ripe fruit)
      S3a.csv ... S3e.csv      Monte Carlo (3a), packing (3b), damping sweep (3c), produce probe (3d, 3dS) and
                               value of the fragility information (3e)
      X.csv, xcheck_nrmse.json solver cross-check (rule DR13)
      analysis.json            all statistics reported in the article (paired ratios, bootstrap intervals, tests)
      table_*.csv, stage_times.json, log_round3.txt   summary tables, computation times and the run log
  results/*.csv, *.log, timing_budget.json   demonstration run, test log of the final design, loop-timing budget
  figure_data/              source data of the figures, named after an earlier layout: Fig5 -> Fig. 10 of the article
                            (with the time histories mech_<case>.csv and mech_events_<case>.csv), Fig6 -> Fig. 11,
                            Fig7 -> Fig. 12, Fig8 -> Fig. 14, Fig9 -> Fig. 15, Fig10 -> Fig. 16; Fig4 (results by road
                            class with confidence intervals) corresponds to Fig. 5

Column definitions of the per-run records are given in Online Resource 1, Tables S31 and S32. To recompute the
statistics and figures, unzip this archive into the 'simulation' folder of Online Resource 2 and run
  python scripts/analyze_campaign.py   and   python scripts/journal/figs_journal.py
