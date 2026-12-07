# -*- coding: utf-8 -*-
"""
Configuration for the BPD denominator analysis (Route A).

Before running, set DATA_DIR to the directory that contains the raw
CHNN site_72 export files (the *uncorrected* original export). See
data/README.md for the required file list and schema.

No patient identifiers are hard-coded anywhere in this package.
"""
import os

# Directory holding the raw site_72_*.csv export (uncorrected dates).
# Override with the BPD_DATA_DIR environment variable if you prefer.
DATA_DIR = os.environ.get(
    "BPD_DATA_DIR",
    r"D:\workbuddy工作空间\chnn\BPD_路线A_代码包_20261207\data")

# Directory where intermediate and final outputs are written.
# Override with the BPD_OUT_DIR environment variable if you prefer.
OUT_DIR = os.environ.get(
    "BPD_OUT_DIR",
    r"D:\workbuddy工作空间\chnn\BPD_路线A_代码包_20261207\outputs")

# Respiratory support event table (raw, uncorrected dates).
RESPSUPPORT_FILE = "site_72_respsupport.csv"

# Name of the corrected respiratory support table produced by step 01.
RESPSUPPORT_CORRECTED = "respsupport_corrected.csv"


def ensure_dirs():
    os.makedirs(DATA_DIR, exist_ok=True)
    os.makedirs(OUT_DIR, exist_ok=True)
