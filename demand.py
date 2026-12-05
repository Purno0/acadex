"""System 2 — Education Demand Forecasting.

Projections are computed from real historical data in enrolment_history
and demographic_inputs. When data is missing, the forecast is clearly
marked incomplete rather than fabricated.
"""
from __future__ import annotations

from datetime import datetime
from typing import Any

from database import get_db

IDEAL_STUDENT_TEACHER = 30        # students per qualified teacher (national target)
IDEAL_STUDENT_CLASSROOM = 40      # students per classroom
ASSUMED_DROPOUT_FALLBACK = 0.04   # used only when no historical dropout exists
ASSUMED_PROGRESSION_FALLBACK = 0.95


def _now() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def list_demographic_inputs(region: str | None = None):
    conn = get_db()
    if region:
        rows = conn.execute(
            "SELECT * FROM demographic_inputs WHERE region=? ORDER BY year", (region,)
        ).fetchall()
    else:
        rows = conn.execute("SELECT * FROM demographic_inputs ORDER BY region, year").fetchall()
    conn.close()
    return [dict(r) for r in rows]


def list_enrolment_history(school_id: int | None = None):
    conn = get_db()
    if school_id:
        rows = conn.execute(
            "SELECT * FROM enrolment_history WHERE school_id=? ORDER BY year, grade",
            (school_id,),
        ).fetchall()
    else:
        rows = conn.execute(
            """SELECT e.*, s.name AS school_name, s.region
               FROM enrolment_history e
               JOIN schools s ON s.id = e.school_id
               ORDER BY e.year DESC, s.name"""
        ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def _historical_growth(rows: list[dict], key: str = "enrolled") -> float | None:
    """Compound annual growth rate from historical series. Returns None if too short."""
    vals = [r[key] for r in rows if r.get(key) is not None]
    if len(vals) < 2 or vals[0] == 0:
        return None
    years = len(vals) - 1
    return (vals[-1] / vals[0]) ** (1.0 / years) - 1.0


def forecast_region(region: str, years_ahead: int = 5) -> dict:
    """Project student population, teacher and classroom demand for a region.

    Uses the latest actual enrolment total for the region as the base, then
    applies historical growth (or demographic inputs when available).
    """
    conn = get_db()
    # Base year = latest year with actual enrolment data for this region's schools
    base = conn.execute(
        """SELECT MAX(year) AS y, SUM(enrolled) AS enrolled, SUM(dropouts) AS dropouts
           FROM enrolment_history
           WHERE is_actual=1 AND grade IS NULL
           AND school_id IN (SELECT id FROM schools WHERE region=?)""",
        (region,),
    ).fetchone()
    history_rows = [dict(r) for r in conn.execute(
        """SELECT year, SUM(enrolled) AS enrolled, SUM(dropouts) AS dropouts
           FROM enrolment_history
           WHERE is_actual=1 AND grade IS NULL
           AND school_id IN (SELECT id FROM schools WHERE region=?)
           GROUP BY year ORDER BY year""",
        (region,),
    ).fetchall()]
    demo = conn.execute(
        "SELECT * FROM demographic_inputs WHERE region=? ORDER BY year",
        (region,),
    ).fetchall()
    # Current capacity for region
    cap = conn.execute(
        """SELECT COALESCE(SUM(sc.max_students),0) AS max_students,
                  COALESCE(SUM(sc.max_classrooms),0) AS max_classrooms,
                  COALESCE(SUM(sc.max_teachers),0) AS max_teachers,
                  COALESCE(SUM(r.total_teachers),0) AS cur_teachers,
                  COALESCE(SUM(r.total_classrooms),0) AS cur_classrooms
           FROM schools s
           LEFT JOIN school_capacity sc ON sc.school_id = s.id
           LEFT JOIN school_resources r ON r.school_id = s.id
           WHERE s.region=? AND s.is_active=1""",
        (region,),
    ).fetchone()
    conn.close()

    base_year = base["y"] if base and base["y"] else datetime.now().year
    base_enrolled = base["enrolled"] if base and base["enrolled"] else 0
    has_actual_data = base_enrolled > 0

    # Growth rate: prefer demographic progression_rate; fall back to historical CAGR
    growth_rate = None
    data_source = "none"
    if demo:
        latest_demo = demo[-1]
        if latest_demo["progression_rate"] is not None:
            # progression_rate is % advancing; net growth ~ progression - dropout
            prog = latest_demo["progression_rate"] / 100.0
            drop = (latest_demo["dropout_rate"] or 0) / 100.0
            # Add birth-rate pressure as a small uplift (simplified)
            growth_rate = prog - drop
            data_source = "demographic inputs"
    if growth_rate is None:
        cagr = _historical_growth(history_rows)
        if cagr is not None:
            growth_rate = cagr
            data_source = "historical enrolment trend"

    # Build projection series
    projections = []
    incomplete = False
    if not has_actual_data:
        incomplete = True
    if growth_rate is None:
        incomplete = True
        growth_rate = 0.0  # no growth assumed; flagged incomplete

    for i in range(1, years_ahead + 1):
        year = base_year + i
        projected = int(base_enrolled * ((1 + growth_rate) ** i)) if has_actual_data else None
        teachers_required = int(projected / IDEAL_STUDENT_TEACHER) if projected else None
        classrooms_required = int(projected / IDEAL_STUDENT_CLASSROOM) if projected else None
        cap_students = cap["max_students"] if cap else 0
        cap_teachers = cap["max_teachers"] if cap else 0
        cap_classrooms = cap["max_classrooms"] if cap else 0
        projections.append({
            "year": year,
            "projected_students": projected,
            "projected_teachers_required": teachers_required,
            "projected_classrooms_required": classrooms_required,
            "capacity_gap_students": (projected - cap_students) if projected else None,
            "capacity_gap_teachers": ((teachers_required - cap_teachers) if teachers_required else None),
            "capacity_gap_classrooms": ((classrooms_required - cap_classrooms) if classrooms_required else None),
            "is_actual": 0,
        })

    return {
        "region": region,
        "base_year": base_year,
        "base_enrolled": base_enrolled,
        "growth_rate": round(growth_rate * 100, 2) if growth_rate is not None else None,
        "data_source": data_source,
        "incomplete": incomplete,
        "current_capacity": {
            "max_students": cap["max_students"] if cap else 0,
            "max_classrooms": cap["max_classrooms"] if cap else 0,
            "max_teachers": cap["max_teachers"] if cap else 0,
            "current_teachers": cap["cur_teachers"] if cap else 0,
            "current_classrooms": cap["cur_classrooms"] if cap else 0,
        },
        "history": history_rows,
        "projections": projections,
    }


def forecast_all_regions(years_ahead: int = 5) -> list[dict]:
    conn = get_db()
    regions = [r["region"] for r in conn.execute(
        "SELECT DISTINCT region FROM schools WHERE is_active=1 ORDER BY region"
    ).fetchall()]
    conn.close()
    return [forecast_region(r, years_ahead) for r in regions]


def save_projection(region: str, proj_row: dict):
    """Persist a projection row so System 3 can read future demand pressure."""
    conn = get_db()
    conn.execute(
        """INSERT INTO demand_projections
           (region, year, projected_students, projected_teachers_required,
            projected_classrooms_required, capacity_gap_students,
            capacity_gap_teachers, capacity_gap_classrooms, is_actual,
            generated_at, notes)
           VALUES (?,?,?,?,?,?,?,?,0,?,?)
           ON CONFLICT(region, year) DO UPDATE SET
             projected_students=excluded.projected_students,
             projected_teachers_required=excluded.projected_teachers_required,
             projected_classrooms_required=excluded.projected_classrooms_required,
             capacity_gap_students=excluded.capacity_gap_students,
             capacity_gap_teachers=excluded.capacity_gap_teachers,
             capacity_gap_classrooms=excluded.capacity_gap_classrooms,
             generated_at=excluded.generated_at""",
        (region, proj_row["year"], proj_row["projected_students"],
         proj_row["projected_teachers_required"], proj_row["projected_classrooms_required"],
         proj_row["capacity_gap_students"], proj_row["capacity_gap_teachers"],
         proj_row["capacity_gap_classrooms"], _now(),
         "Auto-generated from forecast_region"),
    )
    conn.commit()
    conn.close()


def refresh_all_projections(years_ahead: int = 5):
    """Recompute and persist projections for every region. Returns summary."""
    forecasts = forecast_all_regions(years_ahead)
    for fc in forecasts:
        if fc["incomplete"]:
            continue
        for p in fc["projections"]:
            save_projection(fc["region"], p)
    return forecasts


def demand_summary() -> dict:
    """High-level numbers for the demand dashboard."""
    conn = get_db()
    regions = [r["region"] for r in conn.execute(
        "SELECT DISTINCT region FROM schools WHERE is_active=1 ORDER BY region"
    ).fetchall()]
    total_students = conn.execute(
        "SELECT COALESCE(SUM(total_students),0) AS n FROM school_resources"
    ).fetchone()["n"]
    total_capacity = conn.execute(
        "SELECT COALESCE(SUM(max_students),0) AS n FROM school_capacity"
    ).fetchone()["n"]
    latest_proj_year = conn.execute(
        "SELECT MAX(year) AS y FROM demand_projections WHERE is_actual=0"
    ).fetchone()["y"]
    projected_total = conn.execute(
        "SELECT COALESCE(SUM(projected_students),0) AS n FROM demand_projections WHERE is_actual=0 AND year=?",
        (latest_proj_year,),
    ).fetchone()["n"] if latest_proj_year else 0
    teacher_gap = conn.execute(
        "SELECT COALESCE(SUM(capacity_gap_teachers),0) AS n FROM demand_projections WHERE is_actual=0 AND year=?",
        (latest_proj_year,),
    ).fetchone()["n"] if latest_proj_year else 0
    classroom_gap = conn.execute(
        "SELECT COALESCE(SUM(capacity_gap_classrooms),0) AS n FROM demand_projections WHERE is_actual=0 AND year=?",
        (latest_proj_year,),
    ).fetchone()["n"] if latest_proj_year else 0
    conn.close()
    return {
        "regions_count": len(regions),
        "current_students": total_students,
        "current_capacity": total_capacity,
        "latest_proj_year": latest_proj_year,
        "projected_students": projected_total,
        "projected_teacher_gap": teacher_gap,
        "projected_classroom_gap": classroom_gap,
        "utilisation_pct": round(total_students / total_capacity * 100, 1) if total_capacity else None,
    }
