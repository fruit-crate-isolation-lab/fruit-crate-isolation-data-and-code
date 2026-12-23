# Fruit-crate semi-active isolation: data and code

Supplementary material (Online Resources 1–5) of the journal article "Predicting Fruit Contact to Control Semi-Active Vibration Isolation in Mango Crates", prepared for the *Journal of Vibration Engineering & Technologies*.

Prepared by C.J.T.R.

The study is computational. All records in this repository are simulation outputs; no physical measurements were made.

## Contents

| Folder | Online Resource | Contents |
|---|---|---|
| `ESM_1/ESM_1.pdf` | 1 | Supplementary information: vehicle parameters (S1), the pre-specified decision rules DR1–DR13 and RV1–RV15 (S2), the design iterations of Rounds 1 and 2 and the exploratory Stage 4 (S3), verification results (S4), additional results tables (S5), the electrical and electronic design (S6), and a description of the code and data with the output data dictionary (S7) |
| `ESM_2/` | 2 | Simulation code (Python 3.12 package `fruitcrate`), its tests, the scripts that reproduce every campaign and analysis, and the script of Figs. 1, 2, 10–12, 14 and 16 |
| `ESM_3/` | 3 | Per-run records, settings, rules file and analysis output of the confirmation campaign (Round 3, final design, 18,206 runs), and figure source data |
| `ESM_4/` | 4 | The corresponding records of the design iterations: Round 1 (15,998 runs), Round 2 (24,494 runs) and the exploratory Stage 4 (5,724 runs) |
| `ESM_5/` | 5 | Unilateral tire experiment (180 runs), half-step runs (18), the scripts for the paired analyses, and the script of Figs. 3–9, 13 and 15 |

Each folder from `ESM_2` to `ESM_5` has its own `README_ESM.txt`. The article and those files refer to Online Resources 2–5 as `ESM_2.zip` to `ESM_5.zip`. Here they are unpacked folders with the same contents.

The column definitions of the per-run records are in Tables S31 and S32 of Online Resource 1. Comments in the code use the section and equation numbers of the long-form study report; `ESM_2/README_ESM.txt` gives their correspondence, and that of the figure numbers, with the article.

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

## Unilateral tire experiment and paired analyses

`ESM_5` reads the records of `ESM_3` where they stand, so nothing has to be copied. It has its own pinned environment. From the repository root:

```bash
python -m venv .venv5
source .venv5/bin/activate         # Windows: .venv5\Scripts\activate
python -m pip install -r ESM_5/requirements.txt
cd ESM_5
python validate.py                 # checks the records against the values in the article
python compare.py                  # linear against unilateral tire
python data.py                     # paired statistics of the confirmation campaign
python figures.py                  # Figs. 3-9, 13 and 15, written to journal_figures/
```

`python contact.py` and `python fine.py` regenerate the 180 and 18 runs in place.

## Re-run a campaign from scratch

From `ESM_2/simulation`:

```bash
FRUITCRATE_ROUND=3 python scripts/run_round3.py all
FRUITCRATE_ROUND=1 python scripts/run_campaign.py K S1 T S2 S3    # Round 1; use 2 for Round 2
FRUITCRATE_ROUND=2 python scripts/run_stage4.py                    # Stage 4
```

In PowerShell, set the variable first, for example `$env:FRUITCRATE_ROUND=3`. All 64,422 runs of the three campaigns took 20.4 h of computation, or 10.4 h of wall-clock time on two cores.

## License

The code and `requirements.txt` files in `ESM_2/` and `ESM_5/` are released under the MIT License (see `LICENSE`). Online Resource 1 in `ESM_1/` and the records and figure source data in `ESM_3/`, `ESM_4/` and `ESM_5/` are licensed under CC BY 4.0 (see `LICENSE-DATA`).
