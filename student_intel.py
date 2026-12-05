"""System 1 → System 3 bridge.

Aggregates Pulse Insight risk data into school-level (anonymised) summary
statistics so the equity engine can factor 'learning support pressure'
into resource decisions WITHOUT exposing identifiable student information.

Only aggregated counts leave this module: e.g. "School X has 42% of
students flagged Watch-or-above". No student names, IDs or individual
scores are returned by these functions.
"""
from __future__ import annotations

from database import get_db
from pulse import calculate_pulse, get_all_pulse


def school_pulse_summary() -> dict:
    """Return aggregated Pulse statistics keyed by class_id.

    The demo ACADEX has one "school" worth of classes. In the expanded
    platform we treat the existing class cohorts as the in-school student
    body and expose only summary ratios.

    Returns:
        {
          "total_students": N,
          "stable_pct": float,
          "watch_pct": float,
          "needs_review_pct": float,
          "high_priority_pct": float,
          "flagged_count": int,        # Watch + Needs Review + High Priority
          "support_pressure": float,   # 0-1, used as a soft equity signal
        }
    """
    results = get_all_pulse()
    total = len(results)
    if total == 0:
        return {
            "total_students": 0, "stable_pct": 0, "watch_pct": 0,
            "needs_review_pct": 0, "high_priority_pct": 0,
            "flagged_count": 0, "support_pressure": 0.0,
        }
    counts = {"Stable": 0, "Watch": 0, "Needs Review": 0, "High Priority": 0}
    for r in results:
        counts[r["status"]] = counts.get(r["status"], 0) + 1
    flagged = counts["Watch"] + counts["Needs Review"] + counts["High Priority"]
    # Support pressure: weighted blend — High Priority counts 3x, Needs Review 2x, Watch 1x
    pressure_weight = (counts["High Priority"] * 3 + counts["Needs Review"] * 2 + counts["Watch"]) / (total * 3)
    return {
        "total_students": total,
        "stable_pct": round(counts["Stable"] / total * 100, 1),
        "watch_pct": round(counts["Watch"] / total * 100, 1),
        "needs_review_pct": round(counts["Needs Review"] / total * 100, 1),
        "high_priority_pct": round(counts["High Priority"] / total * 100, 1),
        "flagged_count": flagged,
        "support_pressure": round(min(pressure_weight, 1.0), 3),
    }


def pulse_status_distribution():
    """Return list of {status, count} for chart rendering."""
    summary = school_pulse_summary()
    return [
        {"status": "Stable", "count": int(summary["total_students"] * summary["stable_pct"] / 100)},
        {"status": "Watch", "count": int(summary["total_students"] * summary["watch_pct"] / 100)},
        {"status": "Needs Review", "count": int(summary["total_students"] * summary["needs_review_pct"] / 100)},
        {"status": "High Priority", "count": int(summary["total_students"] * summary["high_priority_pct"] / 100)},
    ]
