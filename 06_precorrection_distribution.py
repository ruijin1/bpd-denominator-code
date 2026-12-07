# -*- coding: utf-8 -*-
"""
Step 06 — Grade distribution before vs after date correction.

Re-grades the classifiable cohort using (a) the raw, uncorrected
respiratory-support dates and (b) the corrected dates, and reports the
distribution shift and the (anonymised) grade changes.

Inputs:
  outputs/chnn_bpd_FINAL.csv
  data/site_72_respsupport.csv          (raw, uncorrected)
  outputs/respsupport_corrected.csv     (corrected)
Outputs:
  outputs/changed_grades.json           (anonymised grade changes)
"""
import os
import json
import numpy as np
import pandas as pd
from config import DATA_DIR, OUT_DIR, RESPSUPPORT_FILE, RESPSUPPORT_CORRECTED, ensure_dirs
from common import read_csv, JENSEN, WEIGHT


def build_daily_panel(path, d):
    ep = read_csv(path)
    ep["CaseID"] = ep["CaseID"].astype(str)
    ep["s"] = pd.to_datetime(ep["Startdate"], errors="coerce", format="mixed")
    ep["t"] = pd.to_datetime(ep["Enddate"], errors="coerce", format="mixed")
    ep = ep[ep["s"].notna() & ep["t"].notna()]
    ep = ep.merge(d[["CaseID", "adm", "dis"]], on="CaseID", how="inner")
    ep["s2"] = ep[["s", "adm"]].max(axis=1)
    ep["t2"] = ep[["t", "dis"]].min(axis=1)
    ep = ep[((ep["t2"] - ep["s2"]).dt.days + 1) > 0]
    rows = []
    for _, x in ep.iterrows():
        for dt in pd.date_range(x["s2"], x["t2"], freq="D"):
            rows.append((x["CaseID"], dt, WEIGHT.get(x["itemtype"]),
                         JENSEN.get(x["itemtype"])))
    dl = pd.DataFrame(rows, columns=["CaseID", "date", "w", "grade"]).dropna()
    dp = dl.groupby(["CaseID", "date"], as_index=False).agg(
        w=("w", "max"), grade=("grade", "max"))
    return dp


def grade_all(dp, d, w=0):
    out = {}
    for x in d.itertuples():
        if pd.isna(x.assess_date):
            out[x.CaseID] = np.nan
            continue
        sub = dp[(dp.CaseID == x.CaseID) &
                 (dp.date >= x.assess_date - pd.Timedelta(days=w)) &
                 (dp.date <= x.assess_date + pd.Timedelta(days=w))]
        out[x.CaseID] = 0 if len(sub) == 0 else int(sub["grade"].max())
    return out


def main():
    ensure_dirs()
    d = read_csv(os.path.join(OUT_DIR, "chnn_bpd_FINAL.csv"))
    d["CaseID"] = d["CaseID"].astype(str)
    for c in ("dob", "adm", "dis", "assess_date"):
        d[c] = pd.to_datetime(d[c], errors="coerce")

    dp_post = build_daily_panel(os.path.join(OUT_DIR, RESPSUPPORT_CORRECTED), d)
    dp_pre = build_daily_panel(os.path.join(DATA_DIR, RESPSUPPORT_FILE), d)

    d["g_post"] = d["CaseID"].map(grade_all(dp_post, d))
    d["g_pre"] = d["CaseID"].map(grade_all(dp_pre, d))
    gg = d[d["gradable"]]

    print("=== Grade distribution before vs after date correction (n=%d) ===" % len(gg))
    for lab, col in [("before", "g_pre"), ("after", "g_post")]:
        g = gg[col].fillna(0)
        print("  %-7s G0 %3d  G1 %2d  G2 %2d  G3 %d | any %2d (%.1f%%)  MS %2d (%.1f%%)"
              % (lab, (g == 0).sum(), (g == 1).sum(), (g == 2).sum(), (g == 3).sum(),
                 (g >= 1).sum(), 100 * (g >= 1).mean(), (g >= 2).sum(),
                 100 * (g >= 2).mean()))

    ch = gg[gg["g_pre"].fillna(0) != gg["g_post"].fillna(0)]
    print("\nInfants whose grade changed:", len(ch))
    anonymised = [(i + 1, int(ch["g_pre"].fillna(0).iloc[i]),
                   int(ch["g_post"].fillna(0).iloc[i])) for i in range(len(ch))]
    for sid, pre, post in anonymised:
        print(f"  infant #{sid:02d}: grade {pre} -> {post}")

    # cost-model denominator check
    print("\n=== cost-model n (gradable) ===")
    print("  gradable:", len(gg), " cost_ok non-missing:", int(gg["cost_ok"].notna().sum()))
    print("  implausible cost (<1000 or >1e6):",
          int(((gg["cost"] < 1000) | (gg["cost"] > 1e6)).sum()))

    json.dump({"n_changed": len(ch), "changes": anonymised},
              open(os.path.join(OUT_DIR, "changed_grades.json"), "w"),
              indent=1)
    print("\nWrote: changed_grades.json")


if __name__ == "__main__":
    main()
