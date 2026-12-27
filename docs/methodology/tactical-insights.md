# Tactical insights methodology

Version `tactical-rules-1`

TACTIQ produces deterministic, descriptive observations from canonical v2 match snapshots. Rules consume the existing team, player, shot-map, passing and network calculations. There is no language model, learned classifier or new xG model in this engine. An observation does not establish tactical intent, motivation or causation.

## Evidence and coverage

Each observation includes a stable ID, match and applicable team/player IDs, rule ID and version, category, significance, sample size and unit, limitations and numeric evidence. Evidence identifies the analytics dataset, metric, entity and optional period, formula and source event IDs. The response includes the ingestion source revision and snapshot fingerprint when available. IDs are derived from the rule version, match, rule, entity and period context. Ordering is stable.

Only complete event coverage is eligible. Missing values suppress rules that require them. In particular, incomplete xG suppresses xG comparisons, unknown pass outcomes are excluded from completion denominators, and unknown progressive classifications suppress the progressive total. Source coverage is checked by the existing analytics. A rule's coverage flag refers to its required inputs and cannot establish that the provider recorded every real-world action.

## Rules and defaults

Thresholds are configurable through the `Thresholds` dataclass passed to `generate`. These are operational screening choices for a single match, not empirically calibrated football norms. Comparisons include the boundary unless a strict comparison is stated. The API uses the defaults and returns them with each response.

| Rule | Trigger and calculation |
| --- | --- |
| `shot_volume_low_xg` | At least 8 team shots and xG / shots ≤ 0.08. |
| `fewer_shots_more_xg` | At least 8 shots for the higher-xG team, strictly fewer than the opponent, and an xG advantage of at least 0.3. |
| `goals_xg_gap` | At least 5 team shots and absolute ordinary shot goals minus xG ≥ 1.0. Own goals are excluded. |
| `shot_period_share` | At least 6 team shots and one period contains ≥ 60% of them. Share is period shots / team shots. |
| `progressive_volume` | At least 20 completed progressive passes, using the existing coordinate definition. |
| `completion_gap` | Each team has ≥ 30 classified passes and the absolute completion difference is ≥ 8 percentage points. Completion is 100 × completed / classified. |
| `network_concentration` | At least 30 eligible network passes and the leading player's endpoint share is ≥ 30%. Share is (sent + received network passes) / (2 × network passes). |
| `network_share_gap` | Each team has ≥ 30 network passes and the absolute difference between leading endpoint shares is ≥ 0.10. |
| `tackle_gap` | Absolute difference in team tackle event counts ≥ 8. Counts include unattributed actions where available. |
| `high_fouls_committed` | Team foul count ≥ 15. |
| `high_yellow_cards`, `high_red_cards` | Respective team card count ≥ 3, using player metric classifications. |
| `half_shot_change` | First and second periods each have ≥ 6 match shots and their absolute difference is ≥ 4. Extra time is excluded from this comparison. |
| `player_scoring` | Player has ≥ 3 shots and ≥ 2 ordinary shot goals, with xG available. |
| `player_key_passes` | Player has ≥ 15 pass attempts and ≥ 4 key passes. |
| `player_tackles`, `player_interceptions` | Player has ≥ 5 tackles or ≥ 4 interceptions respectively. |
| `player_key_share` | Team has ≥ 5 key passes and player key passes / team key passes ≥ 0.40. Team sum includes unattributed key passes. |

All observations are notable by default. The goals/xG gap, completion gap and tackle gap become strong at twice their respective thresholds. Player scoring becomes strong at twice the configured goal threshold. Other rules remain notable. Strong indicates a larger rule-specific count or difference, with no statistical significance test implied.

## Scope and limitations

Match-play metrics use periods 1–4 and exclude shootouts. Network edges require completed passes with distinct known passer and recipient. Ties for leading involvement use the lowest player ID. The progressive-pass definition and coordinate handling are documented in [passing analytics](passing-analytics.md). See [shot analytics](shot-analytics.md) and [player metrics](player-match.md) for classifications.

Counts depend on opportunities, match duration, provider definitions and attribution. A high tackle count does not demonstrate defensive quality. xG uses supplied StatsBomb values and inherits their model limitations. Event coordinates cannot establish continuous movement or coaching decisions. Event-specific 360 snapshots do not constitute continuous tracking. Small samples and threshold effects can make observations unstable.

## Reproduction

Run the following from the repository root with the project Python environment and local canonical snapshots available.

```powershell
@'
import json
from pathlib import Path
from backend.tactiq_insights import generate
for mid in (3869685, 3869519, 8658):
    path = Path("data/processed") / str(mid) / "canonical-v2.json"
    snapshot = json.loads(path.read_text(encoding="utf-8-sig"))
    result = generate(snapshot, events_complete=True)
    print(mid, len(result["insights"]))
'@ | .\.venv\Scripts\python.exe -
```

Set `events_complete=True` only for a verified complete export. The API loads the stored snapshot and ingestion provenance. Compare the evidence to the match metrics, shots or passing-network endpoints. Period event IDs refer to records in the source snapshot. See [API conventions](../api/overview.md).
