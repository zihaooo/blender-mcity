"""Mcity site geometry and calibrated drive views."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DRIVE = ROOT / "data/mcity_fns"
BACKBONE = DRIVE / "sfm/backbone"
WORK = ROOT / "work"
