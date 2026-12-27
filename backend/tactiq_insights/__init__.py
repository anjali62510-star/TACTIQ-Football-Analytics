"""Deterministic, evidence-backed match observations."""
from .engine import generate
from .rules import Thresholds

__all__ = ["generate", "Thresholds"]
