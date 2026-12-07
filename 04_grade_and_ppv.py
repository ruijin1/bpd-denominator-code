# -*- coding: utf-8 -*-
"""
Step 04 — Assign the 2019 NICHD-NRN grade and compute registry-field accuracy.

This is the core analysis: it rebuilds the daily respiratory-support panel
from the date-corrected event table, assigns the Jensen grade at 36 weeks'
postmenstrual age, splits the cohort into classifiable / unclassifiable
infants, and compares the registry's binary BPD field against the graded
outcome.

Inputs:
  outputs/chnn_bpd_analysis_final.csv
  outputs/respsupport_corrected.csv
Outputs:
  outputs/chnn_bpd_FINAL.csv
  outputs/results.json            (key numbers for the manuscript)
"""
import os
import json
import numpy as np
import pandas as pd
from scipy import stats
from sklearn.metrics import cohen_kappa_score
from config import DATA_DIR, OUT_DIR, RESPSUPPORT_CORRECTED, ensure_dirs
from common import read_csv, JENSEN, WEIGHT, GRADE_NAMES


def main():
    ensure_dirs()
    L = []

    def P(*a):
        s = " ".join(str(x) for x in a)
        print(s)
        L.append(s)

    results = {}

    d = read_csv(os.path.join(OUT_DIR, "chnn_bpd_analysis_final.csv"))
    d["CaseID"] = d["CaseID"].astype(str)
    d = d[d["eligible"] == 1].copy()
    for c in ("dob", "adm", "dis"):
        d[c] = pd.to_datetime(d[c], errors="coerce")
    d["pma36"] = d["dob"] + pd.to_timedelta((36 * 7 - (d["ga"] * 7).round()), unit="D")

    dc = read_csv(os.path.join(DATA_DIR, "site_72_discharge.csv"))
    dc["CaseID"] = dc["CaseID"].astype(str)
    dc = dc.drop_duplicates("CaseID")
    d = d.merge(dc[["CaseID", "DischargeAgainstMA"]], on="CaseID", how="left")
    d["ama"] = pd.to_numeric(d["DischargeAgainstMA"], errors="coerce").fillna(0)
    d["dest"] = pd.to_numeric(d["Destination"], errors="coerce")

    # ---- daily panel from date-corrected respiratory support ----
    rs = read_csv(os.path.join(OUT_DIR, RESPSUPPORT_CORRECTED))
    rs["CaseID"] = rs["CaseID"].astype(str)
    rs["s0"] = pd.to_datetime(rs["Startdate"], errors="coerce", format="mixed")
    rs["e0"] = pd.to_datetime(rs["Enddate"], errors="coerce", format="mixed")
    rs = rs[rs["s0"].notna() & rs["e0"].notna()].copy()
    rs = rs.merge(d[["CaseID", "adm", "dis"]], on="CaseID", how="inner")
    rs["s"] = rs[["s0", "adm"]].max(axis=1)
    rs["e"] = rs[["e0", "dis"]].min(axis=1)
    rs = rs[(rs["e"] - rs["s"]).dt.days + 1 > 0].copy()
    rs["grade"] = rs["itemtype"].map(JENSEN)
    rs["w"] = rs["itemtype"].map(WEIGHT)

    P("episodes used for grading:", len(rs),
      " (unique infants:", rs["CaseID"].nunique(), ")")

    rows = []
    for _, x in rs.iterrows():
        if pd.isna(x["grade"]) or pd.isna(x["w"]):
            continue
        for dt in pd.date_range(x["s"], x["e"], freq="D"):
            rows.append((x["CaseID"], dt, x["w"], x["grade"], x["itemtype"]))
    dl = pd.DataFrame(rows, columns=["CaseID", "date", "w", "grade", "mode"])
    # one mode per day: keep the most intensive (highest weight) mode
    dl = dl.sort_values("w", ascending=False)
    dp = dl.drop_duplicates(["CaseID", "date"]).sort_values(["CaseID", "date"]).copy()

    P("daily panel patient-days =", len(dp))

    auc = dp.groupby("CaseID")["w"].sum().rename("rsi_auc")
    days_sup = dp.groupby("CaseID")["date"].nunique().rename("days_support")
    inv = dp[dp["grade"] == 3].groupby("CaseID")["date"].nunique().rename("days_invasive")
    niv = dp[dp["grade"] == 2].groupby("CaseID")["date"].nunique().rename("days_niv")
    oxy = dp[dp["grade"] == 1].groupby("CaseID")["date"].nunique().rename("days_oxygen")
    for col in ["rsi_auc", "days_support", "days_invasive", "days_niv", "days_oxygen"]:
        if col in d.columns:
            d = d.drop(columns=[col])
    d = d.merge(auc, on="CaseID", how="left").merge(days_sup, on="CaseID", how="left") \
         .merge(inv, on="CaseID", how="left").merge(niv, on="CaseID", how="left") \
         .merge(oxy, on="CaseID", how="left")
    for c in ["rsi_auc", "days_support", "days_invasive", "days_niv", "days_oxygen"]:
        d[c] = d[c].fillna(0)
    d["rsi_auc_d28"] = dp.merge(d[["CaseID", "dob"]], on="CaseID", how="left") \
        .assign(dol=lambda x: (x["date"] - x["dob"]).dt.days) \
        .query("0 <= dol <= 27").groupby("CaseID")["w"].sum().reindex(d["CaseID"]).values
    d["rsi_auc_d28"] = d["rsi_auc_d28"].fillna(0)

    # ---- classifiability and grade ----
    home_ok = ((d["dest"] == 1) & (d["ama"] == 0) & d["dis"].notna() &
               (d["dis"] < d["pma36"]))
    d["assess_date"] = d["pma36"]
    d.loc[home_ok, "assess_date"] = d.loc[home_ok, "dis"]
    d["gradable"] = (d["assess_date"] <= d["dis"]).fillna(False)
    d["gradable"] = d["gradable"] & ~((d["pma36"] > d["dis"]) &
                                      d["dest"].isin([2, 3, 7]))
    early_ama = (d["ama"] == 1) & (d["dis"].notna()) & (d["dis"] < d["pma36"])
    d["gradable"] = d["gradable"] & ~early_ama

    mg = dp.merge(d[["CaseID", "assess_date"]], on="CaseID", how="inner")
    on = mg[mg["date"] == mg["assess_date"]]
    jg = on.groupby("CaseID")["grade"].max().rename("jensen_grade")
    d = d.merge(jg, on="CaseID", how="left")
    d["jensen_grade"] = d["jensen_grade"].fillna(0)

    gg = d[d["gradable"]].copy()
    gg["any_bpd"] = (gg["jensen_grade"] >= 1).astype(int)
    gg["modsev"] = (gg["jensen_grade"] >= 2).astype(int)
    gg["rsi_q"] = pd.qcut(gg["rsi_auc"], 4, labels=[1, 2, 3, 4])

    # ---- cohort composition ----
    N = len(d)
    n_graded = len(gg)
    ung = d[~d["gradable"]]
    n_death = int((ung["dest"] == 2).sum())
    n_ama = int((ung["ama"] == 1).sum())
    n_pall = int((ung["dest"] == 3).sum())
    n_transfer = int((ung["dest"] == 7).sum())
    n_lst = n_death + n_ama + n_pall
    P("\n=== Cohort (n=%d) ===" % N)
    P(f"  gradable {n_graded} ({100*n_graded/N:.1f}%)  unclassifiable {N-n_graded}")
    P(f"  unclassifiable: death {n_death} | treatment-limitation {n_ama} | "
      f"palliative {n_pall} | transfer {n_transfer}")
    P(f"  death/LST {n_lst} ({100*n_lst/N:.1f}%) | transfer {n_transfer} ({100*n_transfer/N:.1f}%)")

    # ---- grade distribution ----
    dist = {k: int((gg["jensen_grade"] == k).sum()) for k in [0, 1, 2, 3]}
    n_any = int(gg["any_bpd"].sum())
    n_ms = int(gg["modsev"].sum())
    P("\n=== Grade distribution (n=%d) ===" % n_graded)
    for k in [0, 1, 2, 3]:
        P(f"  {GRADE_NAMES[k]:8s} {dist[k]:4d} ({100*dist[k]/n_graded:5.1f}%)")
    P(f"  any BPD {n_any} ({100*n_any/n_graded:.2f}%)  moderate-to-severe {n_ms} ({100*n_ms/n_graded:.2f}%)")

    # ---- registry field accuracy ----
    idx = gg["disBPD"].astype(int)
    ref = gg["any_bpd"]
    tp = int(((idx == 1) & (ref == 1)).sum())
    fp = int(((idx == 1) & (ref == 0)).sum())
    fn = int(((idx == 0) & (ref == 1)).sum())
    tn = int(((idx == 0) & (ref == 0)).sum())
    ppv = 100 * tp / (tp + fp)
    sens = 100 * tp / (tp + fn)
    spec = 100 * tn / (tn + fp)
    npv = 100 * tn / (tn + fn)
    acc = 100 * (tp + tn) / n_graded
    kappa = cohen_kappa_score(idx, ref)
    P("\n=== Registry field vs grade ===")
    P(f"  TP {tp}  FP {fp}  FN {fn}  TN {tn}")
    P(f"  sensitivity {sens:.1f}%  specificity {spec:.1f}%  PPV {ppv:.1f}%  "
      f"NPV {npv:.1f}%  accuracy {acc:.1f}%  kappa {kappa:.3f}")

    # ---- support patient-days by mode (collapsed daily panel) ----
    by_mode = dp.groupby("mode")["CaseID"].count().sort_values(ascending=False)
    P("\n=== Support patient-days by mode (total %d) ===" % len(dp))
    for m, v in by_mode.items():
        P(f"  {m:16s} {v}")

    # ---- RSI-AUC per support-day (classifiable vs unclassifiable) ----
    per_day = lambda s: (s["rsi_auc"] / s["days_support"].replace(0, np.nan)).dropna()
    a = per_day(gg)
    b = per_day(ung)
    P("\n=== RSI-AUC per support-day ===")
    P(f"  classifiable   median {a.median():.2f} (n={len(a)})")
    P(f"  unclassifiable median {b.median():.2f} (n={len(b)})")
    P(f"  Mann-Whitney p = {stats.mannwhitneyu(a, b).pvalue:.2e}")

    # ---- save ----
    d.to_csv(os.path.join(OUT_DIR, "chnn_bpd_FINAL.csv"),
             index=False, encoding="utf-8-sig")

    results["cohort"] = {"n_total": N, "n_gradable": n_graded,
                         "n_unclassifiable": N - n_graded}
    results["unclassifiable"] = {"death": n_death, "treatment_limitation": n_ama,
                                 "palliative": n_pall, "transfer": n_transfer,
                                 "death_lst": n_lst}
    results["grade_distribution"] = {"no_bpd": dist[0], "grade1": dist[1],
                                     "grade2": dist[2], "grade3": dist[3],
                                     "any_bpd": n_any, "moderate_severe": n_ms,
                                     "any_bpd_pct_graded": round(100 * n_any / n_graded, 2)}
    results["registry_accuracy"] = {"TP": tp, "FP": fp, "FN": fn, "TN": tn,
                                    "sensitivity": round(sens, 1),
                                    "specificity": round(spec, 1),
                                    "PPV": round(ppv, 1), "NPV": round(npv, 1),
                                    "accuracy": round(acc, 1),
                                    "kappa": round(float(kappa), 3)}
    results["support_patient_days_by_mode"] = {str(m): int(v) for m, v in by_mode.items()}
    results["auc_per_support_day"] = {
        "classifiable_median": round(float(a.median()), 2),
        "unclassifiable_median": round(float(b.median()), 2),
        "p": float(stats.mannwhitneyu(a, b).pvalue)}

    with open(os.path.join(OUT_DIR, "results.json"), "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)
    with open(os.path.join(OUT_DIR, "04_grade_log.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(L))
    print("\nWrote: chnn_bpd_FINAL.csv, results.json, 04_grade_log.txt")


if __name__ == "__main__":
    main()
