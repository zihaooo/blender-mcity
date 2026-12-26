"""Mcity site geometry and calibrated drive views."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))   # makes `components` importable
DRIVE = ROOT / "data/mcity_fns"
BACKBONE = DRIVE / "sfm/backbone"
WORK = ROOT / "work"
FITTED = ROOT / "layout/fitted"      # results of scripts that others read
