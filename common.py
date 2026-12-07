# -*- coding: utf-8 -*-
"""Shared constants and helpers for the BPD denominator analysis."""

import os
import pandas as pd

# 2019 NICHD Neonatal Research Network grading: support mode -> grade.
# Source: Jensen EA, et al. Am J Respir Crit Care Med. 2019;200(6):751-759.
JENSEN = {
    "低流量吸氧": 1,            # low-flow oxygen
    "高流量吸氧": 2,            # high-flow nasal cannula
    "CPAP/Bipap": 2,
    "无创常频机械通气": 2,       # non-invasive conventional ventilation
    "无创高频机械通气": 2,       # non-invasive high-frequency ventilation
    "有创常频机械通气": 3,       # invasive conventional ventilation
    "有创高频机械通气": 3,       # invasive high-frequency ventilation
}

# Intensity weight used to accumulate the Respiratory Support Index (RSI-AUC).
WEIGHT = {
    "低流量吸氧": 2,
    "高流量吸氧": 3,
    "CPAP/Bipap": 4,
    "无创常频机械通气": 5,
    "无创高频机械通气": 5,
    "有创常频机械通气": 6,
    "有创高频机械通气": 7,
}

GRADE_NAMES = {0: "No BPD", 1: "Grade 1", 2: "Grade 2", 3: "Grade 3"}


def read_csv(path, **kw):
    """Read a CSV trying several common encodings."""
    for enc in ("utf-8-sig", "gbk", "gb18030", "latin-1"):
        try:
            return pd.read_csv(path, encoding=enc, low_memory=False,
                               encoding_errors="replace", **kw)
        except Exception:
            continue
    raise IOError(path)


def load_table(data_dir, fn, **kw):
    return read_csv(os.path.join(data_dir, fn), **kw)
