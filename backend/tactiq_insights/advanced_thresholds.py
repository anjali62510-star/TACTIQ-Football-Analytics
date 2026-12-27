"""Operational screening thresholds for advanced match observations."""
from dataclasses import dataclass
import math

VERSION = "tactical-advanced-1"
RULESET_VERSION = "tactical-rules-2"


@dataclass(frozen=True)
class AdvancedThresholds:
    half_min_shots: int = 3
    half_shot_gap: int = 4
    half_xg_gap: float = 0.5
    channel_min_attempts: int = 40
    channel_min_coverage: float = 0.85
    channel_share: float = 0.28
    channel_gap: float = 0.10
    progression_min_attempts: int = 40
    progression_gap: int = 10
    progression_min_count: int = 10
    progression_zone_share: float = 0.50
    progression_half_min_attempts: int = 20
    progression_half_gap: int = 5
    player_progression_min_attempts: int = 15
    player_progression_count: int = 5
    player_progression_team_min: int = 20
    player_progression_share: float = 0.25

    def __post_init__(self):
        if any(not math.isfinite(v) or v <= 0 for v in vars(self).values()):
            raise ValueError("Advanced thresholds must be finite and positive")
        for name in ("channel_min_coverage", "channel_share", "channel_gap",
                     "progression_zone_share", "player_progression_share"):
            if getattr(self, name) > 1:
                raise ValueError("Shares must not exceed one")
