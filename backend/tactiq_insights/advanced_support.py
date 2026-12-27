"""Shared structured evidence for advanced rules."""
from .advanced_thresholds import VERSION

REFERENCE = "docs/methodology/tactical-insights.md#advanced-rules"


def evidence(metric, value, unit, dataset, entity_id=None, period=None, zone=None,
             event_ids=(), formula=None):
    return {"metric": metric, "value": value, "unit": unit, "dataset": dataset,
            "entity_id": entity_id, "period": period, "zone": zone,
            "event_ids": list(event_ids), "formula": formula}


def advanced_options(coverage):
    return {"version": VERSION, "methodology": REFERENCE, "coverage": coverage}


def references(rows):
    # A deterministic subset keeps responses small. Counts use the full group.
    return sorted(r["event_id"] for r in rows)[:12]
