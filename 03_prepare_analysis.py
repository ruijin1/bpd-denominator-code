# -*- coding: utf-8 -*-
"""
Step 03 — Finalise the infant-level analysis table.

Adds `cost_ok`, the cost variable with implausible values (< 1000 or
> 1,000,000 CNY) set to missing, as used in the resource-use models.

Input:  outputs/chnn_bpd_analysis_dataset.csv
Output: outputs/chnn_bpd_analysis_final.csv
"""
import os
import pandas as pd
from config import OUT_DIR, ensure_dirs
from common import read_csv


def main():
    ensure_dirs()
    df = read_csv(os.path.join(OUT_DIR, "chnn_bpd_analysis_dataset.csv"))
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
