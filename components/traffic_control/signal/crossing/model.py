"""Signals of the railway crossing. Dimensions in metres."""
from mcity.blender.parts import site
from .signal import signal


def crossing():
    for row,details in zip(site['crossing_signals'],site['crossing_details'],strict=True):
        signal(*row,details)
