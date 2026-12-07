# -*- coding: utf-8 -*-
"""
Step 02 — Build the infant-level analysis dataset from the raw site_72 tables.

Replicates the original dataset construction. The respiratory-support table
used here is the date-corrected version produced by step 01.

Output: outputs/chnn_bpd_analysis_dataset.csv
"""
import os
import numpy as np
import pandas as pd
from config import DATA_DIR, OUT_DIR, RESPSUPPORT_CORRECTED, ensure_dirs
from common import load_table, WEIGHT


def main():
    ensure_dirs()
    log = []

    def P(*a):
        s = " ".join(str(x) for x in a)
        print(s)
        log.append(s)

    # ---- backbone: medical record home page (disBPD + cost) ----
    rec = load_table(DATA_DIR, "site_72_admrec.csv")
    rec["CaseID"] = rec["CaseID"].astype(str)
    P("[1] admrec backbone n =", len(rec), " unique CaseID =", rec["CaseID"].nunique())

    df = pd.DataFrame({"CaseID": rec["CaseID"]})
    df["disBPD"] = pd.to_numeric(rec["disBPD"], errors="coerce")
    df["cost"] = pd.to_numeric(rec["Cost"], errors="coerce")
    df["sex"] = pd.to_numeric(rec["sex"], errors="coerce")
    df["adm"] = pd.to_datetime(rec["DateOfAdmission"], errors="coerce", format="mixed")
    df["dis"] = pd.to_datetime(rec["DischargeDate"], errors="coerce", format="mixed")
    df["los"] = (df["dis"] - df["adm"]).dt.days

    # ---- admission (GA, birth weight, Apgar, multiples) ----
    adm = load_table(DATA_DIR, "site_72_admission.csv")
    adm["CaseID"] = adm["CaseID"].astype(str)
    adm = adm.drop_duplicates("CaseID")
    df = df.merge(adm[["CaseID", "DateOfBirth", "BirthWeight", "ObstetricEstGAWeeks",
                       "ObstetricEstGADays", "NeonatalEstGAWeeks", "clinicalGAWeeks",
                       "Apgar1", "Apgar5", "TypeOfMultiples"]], on="CaseID", how="left")
    df["dob"] = pd.to_datetime(df["DateOfBirth"], errors="coerce", format="mixed")
    df["bw"] = pd.to_numeric(df["BirthWeight"], errors="coerce")
    ga_w = pd.to_numeric(df["ObstetricEstGAWeeks"], errors="coerce")
    ga_d = pd.to_numeric(df["ObstetricEstGADays"], errors="coerce").fillna(0)
    ga_neo = pd.to_numeric(df["NeonatalEstGAWeeks"], errors="coerce")

    # ---- gestational-age correction ----
    # Two infants had an obstetric GA in the record that was impossible given
    # their birth weight (500 g recorded as 34 weeks, 910 g recorded as 36
    # weeks). Each is a tens-digit keying error (24 -> 34, 26 -> 36); the
    # corrected weeks were taken from the medical record. Infants are located
    # by the (birth weight, recorded GA weeks) pair, which is unique, so no
    # patient identifier appears in the code.
    for fix_bw, fix_w, fix_to in [(500.0, 34.0, 24.0), (910.0, 36.0, 26.0)]:
        m = (df["bw"] == fix_bw) & (ga_w == fix_w)
        if int(m.sum()) != 1:
            print(f"  [WARN] GA correction ({fix_bw:.0f}g, {fix_w:.0f}wk) "
                  f"matched {int(m.sum())} rows; skipped")
        else:
            ga_w = ga_w.where(~m, fix_to)
            P(f"  GA correction: {fix_bw:.0f} g recorded {fix_w:.0f} wk -> {fix_to:.0f} wk")

    df["ga_obs"] = ga_w + ga_d / 7.0
    df["ga_neo"] = ga_neo
    df["ga"] = df["ga_obs"].fillna(df["ga_neo"])
    df["apgar5"] = pd.to_numeric(df["Apgar5"], errors="coerce")
    df["multiple"] = (pd.to_numeric(df["TypeOfMultiples"], errors="coerce") > 0).astype(float)

    # ---- maternal / antenatal factors ----
    mom = load_table(DATA_DIR, "site_72_mother.csv")
    mom["CaseID"] = mom["CaseID"].astype(str)
    mom = mom.drop_duplicates("CaseID")
    keep = ["CaseID", "MaternalAge", "ART", "Gravida", "Para", "Chorio",
            "SuspectedChorioOnly", "ReceiveAC", "IfACYes", "RescueSteroid",
            "ReceiveMoreThan1AC", "Diabetics", "HypertensionPreclampsia",
            "Preeclampsia", "DeliveryType", "ROM", "ReceiveMgSO4", "laborstart",
            "SystemicAntibioticsGiven"]
    mom = mom[[c for c in keep if c in mom.columns]]
    df = df.merge(mom, on="CaseID", how="left")
    for c in ["ART", "Chorio", "SuspectedChorioOnly", "ReceiveAC", "RescueSteroid",
              "Diabetics", "HypertensionPreclampsia", "Preeclampsia", "ReceiveMgSO4"]:
        if c in df.columns:
            v = pd.to_numeric(df[c], errors="coerce")
            df[c] = np.where(v == 999, np.nan, v)
    if "DeliveryType" in df.columns:
        df["cesarean"] = pd.to_numeric(df["DeliveryType"], errors="coerce").map({0: 1, 1: 0})
    else:
        df["cesarean"] = np.nan

    # ---- admission severity (TRIPS) ----
    pe = load_table(DATA_DIR, "site_72_admPE.csv")
    pe["CaseID"] = pe["CaseID"].astype(str)
    pe = pe.drop_duplicates("CaseID")
    df = df.merge(pe[["CaseID", "Tscore", "AdmissionFiO2",
                      "Admissionrespirtorysupport", "averagepresure"]],
                  on="CaseID", how="left")
    df["trips"] = pd.to_numeric(df["Tscore"], errors="coerce")

    # ---- respiratory support (date-corrected) ----
    rs = load_table(OUT_DIR, RESPSUPPORT_CORRECTED)
    rs["CaseID"] = rs["CaseID"].astype(str)
    rs["Startdate"] = pd.to_datetime(rs["Startdate"], errors="coerce", format="mixed")
    rs["Enddate"] = pd.to_datetime(rs["Enddate"], errors="coerce", format="mixed")
    rs["Expanddays"] = pd.to_numeric(rs["Expanddays"], errors="coerce")
    P("[2] respsupport episodes =", len(rs), " unique CaseID =", rs["CaseID"].nunique())

    rs["w"] = rs["itemtype"].map(WEIGHT)

    daily = []
    for _, r in rs.iterrows():
        if pd.isna(r["Startdate"]) or pd.isna(r["Enddate"]) or pd.isna(r["w"]):
            continue
        for dt in pd.date_range(r["Startdate"], r["Enddate"], freq="D"):
            daily.append((r["CaseID"], dt, r["w"]))
    dl = pd.DataFrame(daily, columns=["CaseID", "date", "w"])
    dp = dl.groupby(["CaseID", "date"], as_index=False)["w"].max()
    P("[3] daily panel cases =", dp["CaseID"].nunique(), " patient-days =", len(dp))

    auc = dp.groupby("CaseID")["w"].sum().rename("rsi_auc_total")
    df = df.merge(auc, on="CaseID", how="left")
    df["rsi_auc_total"] = df["rsi_auc_total"].fillna(0)

    d2 = dp.merge(df[["CaseID", "dob"]], on="CaseID", how="left")
    d2["day_of_life"] = (d2["date"] - d2["dob"]).dt.days
    sub = d2[(d2["day_of_life"] >= 0) & (d2["day_of_life"] <= 27)]
    df = df.merge(sub.groupby("CaseID")["w"].sum().rename("rsi_auc_d28"),
                  on="CaseID", how="left")
    df["rsi_auc_d28"] = df["rsi_auc_d28"].fillna(0)

    days_by = rs.pivot_table(index="CaseID", columns="itemtype",
                             values="Expanddays", aggfunc="sum")
    days_by.columns = ["days_" + c for c in days_by.columns]
    df = df.merge(days_by, on="CaseID", how="left")
    inv_cols = [c for c in df.columns if c.startswith("days_") and ("有创" in c)]
    df["days_invasive"] = df[inv_cols].sum(axis=1)
    niv_cols = [c for c in df.columns if c.startswith("days_") and
                ("CPAP" in c or "无创" in c)]
    df["days_niv"] = df[niv_cols].sum(axis=1)
    df["days_support"] = dp.groupby("CaseID")["date"].nunique().reindex(df["CaseID"]).values

    # ---- self-reported 36-week support status (for cross-check) ----
    bpd = load_table(DATA_DIR, "site_72_BPD.csv")
    bpd["CaseID"] = bpd["CaseID"].astype(str)
    bpd = bpd.drop_duplicates("CaseID")
    modes = {"Incubator": 1, "Box": 1, "lowflow": 1, "highflow": 2,
             "CPAP": 3, "IPPV": 4, "HFV": 4}
    bpd["report_w36_w"] = 0.0
    for k, v in modes.items():
        c = "W36" + k
        if c in bpd.columns:
            col = pd.to_numeric(bpd[c], errors="coerce").fillna(0)
            bpd.loc[col == 1, "report_w36_w"] = np.maximum(
                bpd.loc[col == 1, "report_w36_w"], v)
    bpd["report_w36_none"] = pd.to_numeric(bpd["W36None"], errors="coerce")
    bpd["report_d28_none"] = pd.to_numeric(bpd["D28None"], errors="coerce")
    bpd["disch_none"] = pd.to_numeric(bpd["DischargeNone"], errors="coerce")
    df = df.merge(bpd[["CaseID", "report_w36_w", "report_w36_none", "report_d28_none",
                       "disch_none"]], on="CaseID", how="left")

    # ---- medication / nutrition / transfusion durations ----
    def dur(fn, name):
        dd = load_table(DATA_DIR, fn)
        dd["CaseID"] = dd["CaseID"].astype(str)
        if "Expanddays" in dd.columns:
            s = dd.groupby("CaseID")["Expanddays"].sum()
        elif "StartDate" in dd.columns and "EndDate" in dd.columns:
            s = dd.assign(s=pd.to_datetime(dd["StartDate"], errors="coerce", format="mixed"),
                          e=pd.to_datetime(dd["EndDate"], errors="coerce", format="mixed")) \
                 .assign(dd=lambda x: (x["e"] - x["s"]).dt.days + 1) \
                 .groupby("CaseID")["dd"].sum()
        else:
            s = dd.groupby("CaseID").size()
        return s.rename(name)

    df = df.merge(dur("site_72_antibiotics.csv", "abx_days"), on="CaseID", how="left")
    df = df.merge(dur("site_72_parenteralnutrition.csv", "pn_days"), on="CaseID", how="left")
    df = df.merge(dur("site_72_catheter.csv", "cvc_days"), on="CaseID", how="left")
    df = df.merge(dur("site_72_postnatalsteroid.csv", "pns_days"), on="CaseID", how="left")

    fe = load_table(DATA_DIR, "site_72_feeding.csv")
    fe["CaseID"] = fe["CaseID"].astype(str)
    hm = fe[fe["itemtype"].isin(["亲母母乳", "捐赠母乳"])].groupby("CaseID")["Expanddays"].sum()
    df = df.merge(hm.rename("humanmilk_days"), on="CaseID", how="left")
    dm2 = fe[fe["itemtype"] == "捐赠母乳"].groupby("CaseID")["Expanddays"].sum()
    df = df.merge(dm2.rename("donormilk_days"), on="CaseID", how="left")
    df["humanmilk_days"] = df["humanmilk_days"].fillna(0)

    caff = load_table(DATA_DIR, "site_72_caffeine.csv")
    caff["CaseID"] = caff["CaseID"].astype(str)
    caff["sd"] = pd.to_datetime(caff["StartDate"], errors="coerce", format="mixed")
    cc = caff.groupby("CaseID")["sd"].min().rename("caffeine_start")
    df = df.merge(cc, on="CaseID", how="left")
    df["caffeine_day"] = (df["caffeine_start"] - df["dob"]).dt.days
    df["caffeine_early"] = (df["caffeine_day"] <= 3).astype(float)
    df.loc[df["caffeine_start"].isna(), "caffeine_early"] = np.nan

    surv = load_table(DATA_DIR, "site_72_surfactant.csv")
    surv["CaseID"] = surv["CaseID"].astype(str)
    df = df.merge(surv.groupby("CaseID").size().rename("surfactant_n"),
                  on="CaseID", how="left")

    # ---- discharge destination ----
    dc = load_table(DATA_DIR, "site_72_discharge.csv")
    dc["CaseID"] = dc["CaseID"].astype(str)
    dc = dc.drop_duplicates("CaseID")
    df = df.merge(dc[["CaseID", "Destination"]], on="CaseID", how="left")
    df["died"] = (pd.to_numeric(df["Destination"], errors="coerce") == 2).astype(float)

    # ---- eligibility: CHNN inclusion criteria (<32 wk or <1500 g) ----
    df["eligible"] = ((df["ga"] < 32) | (df["bw"] < 1500)).astype(int)
    P("[4] total n =", len(df), " eligible =", int(df["eligible"].sum()),
      " ineligible =", int((1 - df["eligible"]).sum()))

    df.to_csv(os.path.join(OUT_DIR, "chnn_bpd_analysis_dataset.csv"),
              index=False, encoding="utf-8-sig")
    P("[5] wrote chnn_bpd_analysis_dataset.csv")
    with open(os.path.join(OUT_DIR, "02_build_log.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(log))


if __name__ == "__main__":
    main()
