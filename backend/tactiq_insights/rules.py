"""Operational thresholds for descriptive observations within one match."""
from dataclasses import dataclass
import math


@dataclass(frozen=True)
class Thresholds:
    min_shots: int = 8
    low_xg_per_shot: float = 0.08
    xg_gap: float = 0.3
    min_goal_shots: int = 5
    goal_xg_gap: float = 1.0
    min_period_shots: int = 6
    period_share: float = 0.60
    min_classified_passes: int = 30
    completion_gap_pp: float = 8.0
    progressive_passes: int = 20
    min_network_passes: int = 30
    network_share: float = 0.30
    network_gap: float = 0.10
    defensive_gap: int = 8
    fouls: int = 15
    cards: int = 3
    player_shots: int = 3
    player_goals: int = 2
    player_passes: int = 15
    player_key_passes: int = 4
    player_tackles: int = 5
    player_interceptions: int = 4
    period_change: int = 4
    team_key_passes: int = 5
    player_key_share: float = 0.40

    def __post_init__(self):
        if any(not math.isfinite(v) or v <= 0 for v in vars(self).values()):
            raise ValueError("Thresholds must be positive")
        if self.period_share > 1 or self.network_share > 1 or self.network_gap > 1 or self.player_key_share > 1:
            raise ValueError("Shares must not exceed one")


VERSION = "tactical-rules-1"
CATEGORIES = ("attacking", "passing", "defensive", "match_control", "player")
LEVELS = ("notable", "strong")
