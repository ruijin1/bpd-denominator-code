# -*- coding: utf-8 -*-
"""
Configuration for the BPD denominator analysis (Route A).

Before running, set DATA_DIR to the directory that contains the raw
CHNN site_72 export files (the *uncorrected* original export). See
data/README.md for the required file list and schema.

No patient identifiers are hard-coded anywhere in this package.
"""
import os

# Directory of this package (works regardless of where it is cloned).
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# Directory holding the raw site_72_*.csv export (uncorrected dates).
# Defaults to ./data inside the package; override with BPD_DATA_DIR.
DATA_DIR = os.environ.get("BPD_DATA_DIR", os.path.join(BASE_DIR, "data"))

# Directory where intermediate and final outputs are written.
# Defaults to ./outputs inside the package; override with BPD_OUT_DIR.
OUT_DIR = os.environ.get("BPD_OUT_DIR", os.path.join(BASE_DIR, "outputs"))

# Respiratory support event table (raw, uncorrected dates).
RESPSUPPORT_FILE = "site_72_respsupport.csv"

# Name of the corrected respiratory support table produced by step 01.
RESPSUPPORT_CORRECTED = "respsupport_corrected.csv"


def ensure_dirs():
    os.makedirs(DATA_DIR, exist_ok=True)
    os.makedirs(OUT_DIR, exist_ok=True)
