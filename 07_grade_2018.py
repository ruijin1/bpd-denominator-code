# -*- coding: utf-8 -*-
"""
Step 07 — Parallel grading by the 2018 revised NICHD definition.

The 2019 NRN definition grades severity from the mode of support alone. The
2018 workshop definition graded it from the mode *and* the fractional inspired
oxygen concentration (FiO2), and added grade IIIA (death between 14 days of
postnatal age and 36 weeks' PMA from persistent parenchymal lung disease and
respiratory failure). Reviewers of registry studies routinely ask which of the
two was used, so every classifiable infant is graded a second time here.

Inputs:
  outputs/chnn_bpd_FINAL.csv     (produced by step 04)
  <DATA_DIR>/site_72_BPD.csv     (36-week mode and FiO2 fields)
  <DATA_DIR>/site_72_discharge.csv, site_72_admrec.csv (for the IIIA check)
Outputs:
  outputs/results_2018.json
  outputs/grade_2018_by_infant.csv  (no patient identifiers)

Two passes are produced:
  * main   — an infant with no recorded FiO2 is graded as if FiO2 < 0.30, which
             is what the returned data support for 2018 grades I and II;
  * strict — a grade is withheld whenever FiO2 is missing, which quantifies how
             far the 2018 definition can be operationalised from this registry.
"""
import json
import os
import numpy as np
import pandas as pd
from config import DATA_DIR, OUT_DIR, ensure_dirs
from common import read_csv

# registry mode -> 2018 category
#   'low'   nasal cannula (flow stratum not recorded)
#   'high'  nasal cannula > 2 L/min
#   'nippv' CPAP / BiPAP / non-invasive ventilation
#   'imv'   invasive ventilation
MODE_2018 = {
    "低流量吸氧": "low",
    "高流量吸氧": "high",
    "CPAP/Bipap": "nippv",
    "无创常频机械通气": "nippv",
    "无创高频机械通气": "nippv",
    "有创常频机械通气": "imv",
    "有创高频机械通气": "imv",
}


def mode_at_36w(row):
    """Mode in use at the 36-week assessment point.

    The 2019 grade was assigned from the dated respiratory-support table, so the
    grade fixes the mode (0 none, 1 low-flow, 3 invasive). Grade 2 is split into
    high-flow, CPAP and other non-invasive positive-pressure support using the
    36-week form, which is also the only source of FiO2.
    """
    jg = row["jensen_grade"]
    if jg == 0:
        return "none"
    if jg == 1:
        return "low"
    if jg == 3:
        return "imv"
    if row.get("W36highflow") == 1:
        return "high"
    if row.get("W36CPAP") == 1:
        return "cpap"
    return "niv"


def fio2_of(row, mode):
    if mode == "high":
        return row.get("W36highflowoxygenPercent")
    if mode == "cpap":
        return row.get("W36CPAPOxygenPercent")
    if mode == "low":
        return row.get("W36lowflowoxygenPercent")
    return np.nan          # NIV carries no FiO2 field in this registry


def grade_2018(mode, fio2, strict):
    """Return (grade, graded?) under the 2018 workshop definition."""
    if mode in ("none", "headbox"):
        return 0, True
    if mode == "imv":
        return 3, True
    known = pd.notna(fio2)
    if strict and not known:
        return np.nan, False
    high_o2 = known and fio2 >= 30
    if mode == "low":
        return (3 if high_o2 else 1), True      # 1 = grade I, 3 = grade III
    if mode in ("high", "cpap", "niv"):
        return (3 if high_o2 else 2), True
    return np.nan, False


def main():
    ensure_dirs()
    L = []

    def P(*a):
        s = " ".join(str(x) for x in a)
        print(s)
        L.append(s)

    d = read_csv(os.path.join(OUT_DIR, "chnn_bpd_FINAL.csv"))
    d["CaseID"] = d["CaseID"].astype(str)
    d = d[d["eligible"] == 1].copy()
    g = d[d["gradable"]].copy()

    bpd = read_csv(os.path.join(DATA_DIR, "site_72_BPD.csv"))
    bpd["CaseID"] = bpd["CaseID"].astype(str)
    bpd = bpd.drop_duplicates("CaseID")
    g = g.merge(bpd[[c for c in bpd.columns if c.startswith("W36")] + ["CaseID"]],
                on="CaseID", how="left")

    g["mode36"] = g.apply(mode_at_36w, axis=1)
    g["fio2"] = g.apply(lambda r: fio2_of(r, r["mode36"]), axis=1)

    rows = []
    for _, r in g.iterrows():
        gm, ok_m = grade_2018(r["mode36"], r["fio2"], strict=False)
        gs, ok_s = grade_2018(r["mode36"], r["fio2"], strict=True)
        rows.append({"CaseID": r["CaseID"], "ga": r["ga"], "los": r["los"],
                     "rsi_auc": r["rsi_auc"], "jensen_grade": r["jensen_grade"],
                     "mode36": r["mode36"], "fio2": r["fio2"],
                     "grade2018": gm, "graded2018": ok_m,
                     "grade2018_strict": gs, "graded2018_strict": ok_s})
    out = pd.DataFrame(rows)

    n = len(out)
    P("=== 2018 revised NICHD definition (n=%d classifiable infants) ===" % n)
    cnt = out["grade2018"].value_counts().sort_index()
    label = {0: "No BPD", 1: "Grade I", 2: "Grade II", 3: "Grade III"}
    for k in [0, 1, 2, 3]:
        c = int(cnt.get(k, 0))
        P("  %-9s %4d (%5.1f%%)" % (label[k], c, 100 * c / n))
    any18 = int((out["grade2018"] >= 1).sum())
    ms18 = int((out["grade2018"] >= 2).sum())
    P("  any BPD %d (%.1f%%)  moderate-to-severe %d (%.1f%%)"
      % (any18, 100 * any18 / n, ms18, 100 * ms18 / n))

    P("")
    P("=== FiO2 availability at the assessment point ===")
    for m, name in [("high", "high-flow nasal cannula"), ("cpap", "CPAP"),
                    ("niv", "non-invasive ventilation"), ("low", "low-flow nasal cannula")]:
        s = out[out["mode36"] == m]
        P("  %-32s %d infant(s), FiO2 recorded for %d"
          % (name, len(s), int(s["fio2"].notna().sum())))

    P("")
    P("=== Strict pass: grade withheld whenever FiO2 is missing ===")
    strict_missing = int((~out["graded2018_strict"]).sum())
    P("  could not be graded: %d of %d (%.1f%%)" % (strict_missing, n, 100 * strict_missing / n))
    P("  grade I assignable: %d" % int((out["grade2018_strict"] == 1).sum()))

    P("")
    P("=== Resource use by 2018 grade ===")
    for k in [2, 3]:
        s = out[out["grade2018"] == k]
        if len(s):
            P("  %-9s n=%d  LOS median %.1f d  RSI-AUC median %.0f"
              % (label[k], len(s), s["los"].median(), s["rsi_auc"].median()))

    P("")
    P("=== Restricted to infants born before 32 weeks (the 2018 population) ===")
    sub = out[out["ga"] < 32]
    P("  n=%d  grade III %d (%.1f%%)"
      % (len(sub), int((sub["grade2018"] == 3).sum()),
         100 * (sub["grade2018"] == 3).sum() / max(len(sub), 1)))

    # ---- grade IIIA: death between 14 days of age and 36 weeks' PMA ----
    dc = read_csv(os.path.join(DATA_DIR, "site_72_discharge.csv"))
    dc["CaseID"] = dc["CaseID"].astype(str)
    am = read_csv(os.path.join(DATA_DIR, "site_72_admrec.csv"))
    am["CaseID"] = am["CaseID"].astype(str)
    dd = d[["CaseID", "dob", "dis"]].copy()
    dd["dob"] = pd.to_datetime(dd["dob"], errors="coerce")
    dd["dis"] = pd.to_datetime(dd["dis"], errors="coerce")
    dd["age_at_exit"] = (dd["dis"] - dd["dob"]).dt.days
    dd = dd.merge(dc[["CaseID", "Destination"]].drop_duplicates("CaseID"), on="CaseID", how="left")
    deaths = dd[dd["Destination"] == 2]
    n_iiia = int(((deaths["age_at_exit"] >= 14)).sum())
    P("")
    P("=== Grade IIIA (death between day 14 and 36 weeks) ===")
    P("  in-hospital deaths: %d; meeting the postnatal-age criterion: %d"
      % (len(deaths), n_iiia))

    res = {"n": n,
           "distribution": {label[k]: int(cnt.get(k, 0)) for k in [0, 1, 2, 3]},
           "any_bpd": any18, "moderate_to_severe": ms18,
           "fio2_available": {m: [int((out["mode36"] == m).sum()),
                                  int(out[out["mode36"] == m]["fio2"].notna().sum())]
                              for m in ["high", "cpap", "niv", "low"]},
           "strict_ungradable": strict_missing,
           "strict_ungradable_pct": round(100 * strict_missing / n, 1),
           "grade_i_assignable_strict": int((out["grade2018_strict"] == 1).sum()),
           "los_by_grade": {label[k]: float(out[out["grade2018"] == k]["los"].median())
                            for k in [2, 3]},
           "rsi_auc_by_grade": {label[k]: float(out[out["grade2018"] == k]["rsi_auc"].median())
                                for k in [2, 3]},
           "under32w_grade_iii": int((sub["grade2018"] == 3).sum()),
           "under32w_n": len(sub),
           "deaths": len(deaths), "deaths_meeting_14d": n_iiia}
    with open(os.path.join(OUT_DIR, "results_2018.json"), "w", encoding="utf-8") as f:
        json.dump(res, f, indent=2, ensure_ascii=False)
    out.drop(columns=["CaseID"]).to_csv(os.path.join(OUT_DIR, "grade_2018_by_infant.csv"),
                                        index=False, encoding="utf-8-sig")
    P("")
    P("Wrote: results_2018.json, grade_2018_by_infant.csv")


if __name__ == "__main__":
    main()
