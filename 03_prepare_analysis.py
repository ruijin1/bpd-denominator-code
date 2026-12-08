# -*- coding: utf-8 -*-
"""
Step 03 — Finalise the infant-level analysis table.

Two twin infants had a hospitalisation cost keyed in the source file with a
spurious multiplier (about 1.8 x 10^10 CNY); both values were verified against
the medical record and are restored here. The records are located by the
(birth weight, date of admission) pair, which is unique within this cohort, so
no patient identifier is used.

Then adds `cost_ok`, the cost variable with implausible values (< 1000 or
> 1,000,000 CNY) set to missing, as used in the resource-use models.

Input:  outputs/chnn_bpd_analysis_dataset.csv
Output: outputs/chnn_bpd_analysis_final.csv
"""
import os
import pandas as pd
from config import OUT_DIR, ensure_dirs
from common import read_csv

# (birth weight in g, date of admission, verified cost in CNY)
COST_FIXES = [
    (1500, "2022-08-16", 68974.89),
    (1650, "2022-08-16", 66770.17),
]


def main():
    ensure_dirs()
    df = read_csv(os.path.join(OUT_DIR, "chnn_bpd_analysis_dataset.csv"))

    adm = df["adm"].astype(str).str[:10]
    for bw, adm_date, value in COST_FIXES:
        m = (pd.to_numeric(df["bw"], errors="coerce") == bw) & (adm == adm_date)
        if int(m.sum()) == 1:
            df.loc[m, "cost"] = value
            print(f"  cost correction: {bw} g, admitted {adm_date} -> {value:,.2f}")
        else:
            print(f"  [WARN] cost correction matched {int(m.sum())} rows; skipped")

    c = pd.to_numeric(df["cost"], errors="coerce")
    df["cost_ok"] = c.where((c > 1000) & (c < 1_000_000))
    n_all = len(df)
    n_ok = int(df["cost_ok"].notna().sum())
    print(f"n = {n_all} | cost within plausible range = {n_ok} "
          f"(excluded {n_all - n_ok} implausible)")
    df.to_csv(os.path.join(OUT_DIR, "chnn_bpd_analysis_final.csv"),
              index=False, encoding="utf-8-sig")
    print("Wrote: chnn_bpd_analysis_final.csv")


if __name__ == "__main__":
    main()
