# -*- coding: utf-8 -*-
"""
Step 05 — Assessment-window sensitivity analysis.

Re-grades the cohort under assessment windows of 0, +-1 and +-3 days around
the 36-week PMA date, recomputes the diagnostic accuracy of the registry's
binary BPD field under each window, and runs the denominator projection
(what happens to the reported rate if treatment limitation were twice as
frequent).

Inputs:
  outputs/chnn_bpd_FINAL.csv
  outputs/respsupport_corrected.csv
Outputs:
  outputs/A_grade_by_window.csv
  outputs/B_registry_accuracy_by_window.csv
  outputs/D_denominator_projection.csv
  outputs/summary_window.json
"""
import os
import json
import numpy as np
import pandas as pd
from scipy import stats
from sklearn.metrics import cohen_kappa_score
from config import OUT_DIR, RESPSUPPORT_CORRECTED, ensure_dirs
from common import read_csv, JENSEN, WEIGHT


def main():
    ensure_dirs()
    d = read_csv(os.path.join(OUT_DIR, "chnn_bpd_FINAL.csv"))
    d["CaseID"] = d["CaseID"].astype(str)
    for c in ("dob", "adm", "dis", "assess_date"):
        d[c] = pd.to_datetime(d[c], errors="coerce")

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

    rows = []
    for _, x in rs.iterrows():
        for dt in pd.date_range(x["s"], x["e"], freq="D"):
            rows.append((x["CaseID"], dt, x["w"], x["grade"]))
    dl = pd.DataFrame(rows, columns=["CaseID", "date", "w", "grade"])
    dp = dl.groupby(["CaseID", "date"], as_index=False).agg(
        w=("w", "max"), grade=("grade", "max"))

    # ---- grade under windows ----
    WINDOWS = [0, 1, 3]
    for w in WINDOWS:
        res = []
        for x in d.itertuples():
            if pd.isna(x.assess_date):
                res.append(np.nan)
                continue
            lo = x.assess_date - pd.Timedelta(days=w)
            hi = x.assess_date + pd.Timedelta(days=w)
            sub = dp[(dp.CaseID == x.CaseID) & (dp.date >= lo) & (dp.date <= hi)]
            res.append(0 if len(sub) == 0 else int(sub["grade"].max()))
        d["grade_w%d" % w] = res

    gg = d[d["gradable"]].copy()

    # ---- A. grade distribution by window ----
    print("=== A. Grade distribution by assessment window (n=%d gradable) ===" % len(gg))
    tabA = []
    for w in WINDOWS:
        g = gg["grade_w%d" % w].fillna(0)
        row = {"window": "exact" if w == 0 else "+-%dd" % w}
        for k in [0, 1, 2, 3]:
            row["g%d_n" % k] = int((g == k).sum())
            row["g%d_pct" % k] = round(100 * (g == k).mean(), 1)
        row["any_n"] = int((g >= 1).sum())
        row["any_pct"] = round(100 * (g >= 1).mean(), 2)
        row["modsev_n"] = int((g >= 2).sum())
        row["modsev_pct"] = round(100 * (g >= 2).mean(), 2)
        tabA.append(row)
        print("  %-7s G0 %3d (%4.1f) G1 %2d (%4.1f) G2 %2d (%4.1f) G3 %d  "
              "any %2d/%d=%5.2f%%  MS %2d/%d=%4.2f%%"
              % (row["window"], row["g0_n"], row["g0_pct"], row["g1_n"], row["g1_pct"],
                 row["g2_n"], row["g2_pct"], row["g3_n"],
                 row["any_n"], len(gg), row["any_pct"], row["modsev_n"], len(gg),
                 row["modsev_pct"]))
    tabA = pd.DataFrame(tabA)

    # ---- B. registry accuracy by window ----
    print("\n=== B. Registry field vs reference grade, by window ===")
    tabB = []
    kappas = {}
    for w in WINDOWS:
        ref = (gg["grade_w%d" % w].fillna(0) >= 1).astype(int)
        idx = gg["disBPD"].astype(int)
        tp = int(((idx == 1) & (ref == 1)).sum())
        fp = int(((idx == 1) & (ref == 0)).sum())
        fn = int(((idx == 0) & (ref == 1)).sum())
        tn = int(((idx == 0) & (ref == 0)).sum())
        sens = 100 * tp / (tp + fn)
        spec = 100 * tn / (tn + fp)
        ppv = 100 * tp / (tp + fp)
        npv = 100 * tn / (tn + fn)
        acc = 100 * (tp + tn) / len(gg)
        k = cohen_kappa_score(idx, ref)
        kappas["w%d" % w] = round(float(k), 3)
        tabB.append(dict(window="exact" if w == 0 else "+-%dd" % w, TP=tp, FP=fp, FN=fn,
                         TN=tn, sens=round(sens, 1), spec=round(spec, 1), ppv=round(ppv, 1),
                         npv=round(npv, 1), acc=round(acc, 1), kappa=round(float(k), 3)))
        print("  %-7s TP %2d FP %2d FN %2d TN %3d | sens %5.1f spec %5.1f PPV %5.1f "
              "NPV %5.1f acc %5.1f kappa %.3f"
              % (tabB[-1]["window"], tp, fp, fn, tn, sens, spec, ppv, npv, acc, k))
    tabB = pd.DataFrame(tabB)

    # ---- C. RSI-AUC per support-day ----
    print("\n=== C. RSI-AUC per support-day ===")
    ung = d[~d["gradable"]]
    a = (gg["rsi_auc"] / gg["days_support"].replace(0, np.nan)).dropna()
    b = (ung["rsi_auc"] / ung["days_support"].replace(0, np.nan)).dropna()
    print("  classifiable median %.2f | unclassifiable median %.2f | p = %.2e"
          % (a.median(), b.median(), stats.mannwhitneyu(a, b).pvalue))

    # ---- D. denominator projection ----
    print("\n=== D. Denominator projection: doubling treatment limitation ===")
    N = len(d)
    n_graded = int(d["gradable"].sum())
    n_any = int((gg["jensen_grade"] >= 1).sum())
    n_ms = int((gg["jensen_grade"] >= 2).sum())
    lst = ((ung["dest"] == 2) | (ung["ama"] == 1) | (ung["dest"] == 3))
    n_lst = int(lst.sum())
    proj = []
    for lab, extra, bpd_removed in [("observed (34 excluded)", 0, 0),
                                    ("2x limitation, extra excluded NOT BPD", 34, 0),
                                    ("2x limitation, extra excluded BPD", 34, n_any)]:
        den = n_graded - extra
        num = n_any - bpd_removed
        comp = n_lst + extra + n_ms
        proj.append(dict(scenario=lab, excluded=34 + extra,
                         excluded_pct=round(100 * (34 + extra) / N, 1),
                         bpd=f"{num}/{den}", bpd_pct=round(100 * num / den, 1),
                         comp=f"{comp}/{N}", comp_pct=round(100 * comp / N, 1)))
        print("  %-52s excluded %3d (%4.1f%%)  any-BPD %3d/%3d=%5.1f%%  composite %2d/%d=%5.1f%%"
              % (lab, proj[-1]["excluded"], proj[-1]["excluded_pct"], num, den,
                 proj[-1]["bpd_pct"], comp, N, proj[-1]["comp_pct"]))
    proj = pd.DataFrame(proj)

    tabA.to_csv(os.path.join(OUT_DIR, "A_grade_by_window.csv"), index=False,
                encoding="utf-8-sig")
    tabB.to_csv(os.path.join(OUT_DIR, "B_registry_accuracy_by_window.csv"), index=False,
                encoding="utf-8-sig")
    proj.to_csv(os.path.join(OUT_DIR, "D_denominator_projection.csv"), index=False,
                encoding="utf-8-sig")
    summary = {"kappa_by_window": kappas,
               "auc_per_day": {"classifiable_median": round(float(a.median()), 2),
                               "unclassifiable_median": round(float(b.median()), 2),
                               "p": float(stats.mannwhitneyu(a, b).pvalue)}}
    with open(os.path.join(OUT_DIR, "summary_window.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)
    print("\nWrote: A_grade_by_window.csv, B_registry_accuracy_by_window.csv, "
          "D_denominator_projection.csv, summary_window.json")


if __name__ == "__main__":
    main()
