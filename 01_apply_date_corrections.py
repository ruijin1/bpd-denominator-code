# -*- coding: utf-8 -*-
"""
Step 01 — Date correction of the respiratory-support event table.

Reads the raw (uncorrected) site_72_respsupport.csv and applies the 13
corrections that were verified against the medical record. Each correction is
matched by the event primary key `Itemid` (no patient identifiers are used).

The 13 corrections span 12 infants (one infant has two events). In every case
the returned interval fell wholly outside the birth-to-discharge interval, so
the error was apparent from the dates alone (10 were a year mis-keyed, 3 an
error in the day of the month, and 1 a year mis-keyed together with a month
mis-keyed). Corrected values were taken from the record.

Output: outputs/respsupport_corrected.csv
"""
import os
import pandas as pd
from config import DATA_DIR, OUT_DIR, RESPSUPPORT_FILE, RESPSUPPORT_CORRECTED, ensure_dirs
from common import load_table

# (Itemid, itemtype, corrected_start, corrected_end)
CORRECTIONS = [
    (723281337, "无创常频机械通气", "2022-03-17", "2022-03-18"),
    (723277484, "CPAP/Bipap",       "2022-04-04", "2022-04-09"),
    (723171194, "无创常频机械通气", "2022-06-08", "2022-06-10"),
    (723271617, "CPAP/Bipap",       "2022-12-03", "2022-12-04"),
    (723275850, "低流量吸氧",       "2022-12-04", "2022-12-10"),
    (723271624, "无创常频机械通气", "2022-12-22", "2022-12-27"),
    (723141990, "有创常频机械通气", "2023-07-08", "2023-07-13"),
    (723146956, "低流量吸氧",       "2023-11-11", "2023-11-27"),
    (723176045, "高流量吸氧",       "2023-12-22", "2023-12-31"),
    (723194004, "CPAP/Bipap",       "2024-01-14", "2024-01-15"),
    (723194005, "高流量吸氧",       "2024-01-15", "2024-01-17"),
    (723428759, "无创高频机械通气", "2024-02-01", "2024-02-02"),
    (723223783, "低流量吸氧",       "2023-07-05", "2023-07-07"),
]


def main():
    ensure_dirs()
    src = load_table(DATA_DIR, RESPSUPPORT_FILE)
    n0 = len(src)
    src["Itemid"] = pd.to_numeric(src["Itemid"], errors="coerce").astype("Int64")
    out = src.copy()

    changed = 0
    for iid, mode, ns, ne in CORRECTIONS:
        m = out["Itemid"] == iid
        if int(m.sum()) != 1:
            print(f"  [WARN] Itemid {iid} matched {int(m.sum())} rows; skipped")
            continue
        old_s = str(out.loc[m, "Startdate"].values[0])
        old_e = str(out.loc[m, "Enddate"].values[0])
        out.loc[m, "Startdate"] = ns
        out.loc[m, "Enddate"] = ne
        d1, d2 = pd.to_datetime(ns), pd.to_datetime(ne)
        out.loc[m, "Expanddays"] = (d2 - d1).days + 1
        changed += 1
        print(f"  Itemid {iid} [{mode}] {old_s}->{old_e}  ->  {ns}->{ne}")

    print(f"\nCorrected {changed}/{len(CORRECTIONS)} of {n0} episodes.")
    out.to_csv(os.path.join(OUT_DIR, RESPSUPPORT_CORRECTED),
               index=False, encoding="utf-8-sig")
    print("Wrote:", os.path.join(OUT_DIR, RESPSUPPORT_CORRECTED))


if __name__ == "__main__":
    main()
