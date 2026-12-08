# Reproducible analysis code for the BPD denominator manuscript

Analysis code for the manuscript:

> *Unclassifiable infants are more severely affected and excluded from bronchopulmonary dysplasia denominators: 236 very preterm or very low birth weight infants graded by the 2019 NICHD definition*

This package reproduces every number in the manuscript from the raw CHNN
site_72 export. It contains **no patient data** — only code — so it can be
shared publicly even though the source data are restricted.

## What this reproduces

| Manuscript result | Produced by |
|---|---|
| Cohort: 236 eligible, 202 classifiable (85.6%), 34 unclassifiable (14.4%) | `04_grade_and_ppv.py` |
| Unclassifiable split: death/LST 27 (11.4%) + transfer 7 (3.0%) | `04_grade_and_ppv.py` |
| Grade distribution 175 / 19 / 8 / 0 (No BPD / G1 / G2 / G3) | `04_grade_and_ppv.py` |
| Any BPD 27/202 = 13.4%; moderate-to-severe 8/202 = 4.0% | `04_grade_and_ppv.py` |
| Registry-field accuracy: TP 19, FP 21, FN 8, TN 154; PPV 47.5%; kappa 0.485 | `04_grade_and_ppv.py` |
| Support patient-days by mode (total 4,776) | `04_grade_and_ppv.py` |
| RSI-AUC per support-day: 5.97 (unclassifiable) vs 3.34 (classifiable) | `04_grade_and_ppv.py` |
| ±1 / ±3-day window sensitivity (PPV 52.5% / 60.0%) | `05_window_sensitivity.py` |
| Denominator projection (13.4% -> 0–16.1%; composite 14.8% -> 29.2%) | `05_window_sensitivity.py` |
| Pre-correction grade distribution 173 / 21 / 7 / 1 (any BPD 29) | `06_precorrection_distribution.py` |
| Grade changes after correction: 4 infants (1->0, 3->0, 1->0, 0->2) | `06_precorrection_distribution.py` |

## Directory layout

```
config.py                            # paths (override via env vars)
common.py                            # grading maps + csv reader
requirements.txt                     # Python dependencies
data/README.md                       # where to put the raw data + schema
01_apply_date_corrections.py         # correct 12 respiratory-support dates
02_build_dataset.py                  # raw tables -> infant-level dataset
03_prepare_analysis.py               # add cost_ok (plausible-range cost)
04_grade_and_ppv.py                  # core: grade assignment + accuracy
05_window_sensitivity.py             # window sensitivity + projection
06_precorrection_distribution.py     # grade before vs after correction
```

## Requirements

Python 3.9+, with `numpy`, `pandas`, `scipy`, `statsmodels`,
`scikit-learn`:

```bash
pip install -r requirements.txt
```

## Getting the data

The source data are a single-centre extract from the Chinese Neonatal Network
(CHNN) site_72 export. They contain patient identifiers and are restricted by
the CHNN data-use agreement, so they are **not** distributed with this code.
Request the raw export through the CHNN Coordinating Centre, place the
`site_72_*.csv` files in `data/` (see `data/README.md` for the exact list), and
point `DATA_DIR` at that folder (either edit `config.py` or set the
`BPD_DATA_DIR` environment variable).

## Running

```bash
python 01_apply_date_corrections.py
python 02_build_dataset.py
python 03_prepare_analysis.py
python 04_grade_and_ppv.py
python 05_window_sensitivity.py
python 06_precorrection_distribution.py
```

Outputs (aggregate tables and JSON summaries) are written to `OUT_DIR`.

## Data governance encoded in the pipeline

The manuscript reports two audit steps that are reproduced here exactly:

1. **Respiratory-support date correction (13 inconsistent episodes in 12 infants;
   12 corrected, 1 excluded).** The raw event table had 13 episodes whose dates
   fell wholly outside the birth-to-discharge interval (6 lay wholly before
   birth, 7 ended after discharge); 10 were a year mis-keyed and 3 an error in
   the day of the month. The correct dates were recovered for 12 of them and
   applied by `01_...`, matched by the event primary key `Itemid` (no patient
   identifiers); the remaining episode could not be verified and is excluded.
   The corrected distribution is compared with the uncorrected one in `06_...`.

2. **Gestational-age correction (2 infants).** Two infants had an obstetric GA
   in the record that was impossible given their birth weight (500 g recorded
   as 34 weeks; 910 g recorded as 36 weeks). Each is a tens-digit keying error
   (24 -> 34, 26 -> 36); the corrected weeks were taken from the medical
   record. They are located in `02_...` by the (birth weight, recorded GA
   weeks) pair, which is unique, so no identifier is needed.

## Privacy

The code never hard-codes a patient identifier (`CaseID`,
`HospitalRecordNumber`, `BABYID`, `USUBJID`). The two audit steps above locate
records by an event primary key or by a (weight, GA) feature pair, and console
output reports only aggregate counts and anonymised change numbers. Intermediate
files written at run time (e.g. `chnn_bpd_FINAL.csv`) do contain the source
`CaseID` field and must **not** be committed to a public repository — they stay
on your local machine.

## Licence

This code is provided for review and reproducibility. Reuse is permitted with
attribution; the underlying data remain subject to the CHNN data-use agreement.
