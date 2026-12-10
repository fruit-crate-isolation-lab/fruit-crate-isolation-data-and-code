# Fruit-crate semi-active isolation: data and code

Supplementary material (Online Resources 1–4) of the journal article "Fragility-Scheduled Semi-Active Vibration Isolation with a Predictive Relative-Motion Guard for Fruit-Crate Transport on Rough Roads", prepared for the *Journal of Vibration Engineering & Technologies*.

Prepared by C.J.T.R.

The study is computational. All records in this repository are simulation outputs; no physical measurements were made.

## Contents

| Folder | Online Resource | Contents |
|---|---|---|
| `ESM_1/ESM_1.pdf` | 1 | Supplementary information: vehicle parameters (S1), the pre-specified decision rules DR1–DR13 and RV1–RV15 (S2), the design iterations of Rounds 1 and 2 and the exploratory Stage 4 (S3), verification results (S4), additional results tables (S5), the electrical and electronic design (S6), and a description of the code and data with the output data dictionary (S7) |
| `ESM_2/` | 2 | Simulation code (Python 3.12 package `fruitcrate`), its tests, and the scripts that reproduce every campaign, analysis and figure |
| `ESM_3/` | 3 | Per-run records, settings, rules file and analysis output of the confirmation campaign (Round 3, final design, 18,206 runs), and the source data of Figs. 4–10 |
| `ESM_4/` | 4 | The corresponding records of the design iterations: Round 1 (15,998 runs), Round 2 (24,494 runs) and the exploratory Stage 4 (5,724 runs) |

Each folder from `ESM_2` to `ESM_4` has its own `README_ESM.txt`. The article and those files refer to Online Resources 2–4 as `ESM_2.zip`, `ESM_3.zip` and `ESM_4.zip`. Here they are unpacked folders with the same contents.

The column definitions of the per-run records are in Tables S31 and S32 of Online Resource 1. Comments in the code use the section and equation numbers of the long-form study report; `ESM_2/README_ESM.txt` gives their correspondence with the article.

## Install and test

Python 3.12 is required. From the repository root:

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
python -m pip install -r ESM_2/requirements.txt
cd ESM_2/simulation
python tests/run_all.py
python scripts/run_demo.py
```

## Recompute the statistics and figures from the records

Copy the records into the `simulation` folder, then run the analysis and figure scripts. On Linux or macOS, from the repository root:

```bash
cp -r ESM_3/results ESM_3/figure_data ESM_2/simulation/
cp -r ESM_4/results ESM_2/simulation/
cd ESM_2/simulation
python scripts/analyze_campaign.py
python scripts/journal/figs_journal.py
```

In Windows PowerShell, from the repository root:

```powershell
New-Item -ItemType Directory -Force ESM_2\simulation\results | Out-Null
Copy-Item -Recurse -Force ESM_3\results\*, ESM_4\results\* ESM_2\simulation\results\
Copy-Item -Recurse -Force ESM_3\figure_data ESM_2\simulation\
cd ESM_2\simulation
python scripts/analyze_campaign.py
python scripts/journal/figs_journal.py
```

`analyze_campaign.py` analyses Round 3 by default. Set `FRUITCRATE_ROUND=1` or `2` for Rounds 1 and 2, and `FRUITCRATE_OUT=results/campaign_r2_s4` for Stage 4.

## Re-run a campaign from scratch

From `ESM_2/simulation`:

```bash
FRUITCRATE_ROUND=3 python scripts/run_round3.py all
FRUITCRATE_ROUND=1 python scripts/run_campaign.py K S1 T S2 S3    # Round 1; use 2 for Round 2
FRUITCRATE_ROUND=2 python scripts/run_stage4.py                    # Stage 4
```

In PowerShell, set the variable first, for example `$env:FRUITCRATE_ROUND=3`. All 64,422 runs took 20.4 h of computation, or 10.4 h of wall-clock time on two cores.

## License

The code and `requirements.txt` in `ESM_2/` are released under the MIT License (see `LICENSE`). Online Resource 1 in `ESM_1/` and the records and figure source data in `ESM_3/` and `ESM_4/` are licensed under CC BY 4.0 (see `LICENSE-DATA`).
