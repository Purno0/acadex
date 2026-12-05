"""System 3 — Education Equity & Resource Allocation engine.

Explainable priority scoring, shortage detection, disparity comparison,
and recommendation generation. All values come from the live database;
missing data is reported explicitly rather than fabricated.
"""
from __future__ import annotations

import json
from datetime import datetime
from typing import Any

from database import get_db

DEFAULT_WEIGHTS = {
    "w_teacher_ratio": 0.20,
    "w_classroom": 0.15,
    "w_financial": 0.15,
    "w_materials": 0.10,
    "w_digital": 0.10,
    "w_infrastructure": 0.10,
    "w_retention": 0.10,
    "w_future_demand": 0.10,
}

# Reasonable default thresholds — admin can override.
THRESHOLDS = {
    "student_teacher_ratio_high": 40,   # students per teacher
    "student_teacher_ratio_critical": 60,
    "classroom_utilisation_high": 0.95, # enrolled / capacity
    "classroom_utilisation_critical": 1.10,
    "textbook_coverage_low": 70,        # %
    "digital_devices_per_student_low": 0.05,  # 1 device per 20 students
}


# ---------------------------------------------------------------- helpers
def _now() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _today() -> str:
    return datetime.now().strftime("%Y-%m-%d")


def get_active_weights(conn) -> dict:
    """Return the active weight set (or defaults if none configured)."""
    row = conn.execute(
        "SELECT * FROM equity_weights WHERE is_active = 1 ORDER BY id DESC LIMIT 1"
    ).fetchone()
    if not row:
        return dict(DEFAULT_WEIGHTS)
    return {k: row[k] for k in DEFAULT_WEIGHTS}


def _safe_div(a, b):
    return a / b if b else None


# ---------------------------------------------------------------- schools
def list_schools(region: str | None = None, school_type: str | None = None):
    """Return schools joined with their latest resource snapshot."""
    conn = get_db()
    sql = """
        SELECT s.*, r.total_students, r.total_teachers, r.qualified_teachers,
               r.total_classrooms, r.classroom_capacity, r.textbooks_available,
               r.digital_devices, r.has_internet, r.has_electricity,
               r.has_disability_access, r.has_multilingual_resources,
               r.learning_material_score, r.infrastructure_score,
               r.avg_tuition_fee, r.financial_aid_pct, r.financial_barrier_flag
        FROM schools s
        LEFT JOIN school_resources r ON r.school_id = s.id
        WHERE s.is_active = 1
    """
    params: list[Any] = []
    if region:
        sql += " AND s.region = ?"
        params.append(region)
    if school_type:
        sql += " AND s.school_type = ?"
        params.append(school_type)
    sql += " ORDER BY s.district, s.name"
    rows = conn.execute(sql, params).fetchall()
    conn.close()
    return rows


def get_school(school_id: int):
    conn = get_db()
    row = conn.execute(
        """SELECT s.*, r.* FROM schools s
           LEFT JOIN school_resources r ON r.school_id = s.id
           WHERE s.id = ?""",
        (school_id,),
    ).fetchone()
    conn.close()
    return row


def student_teacher_ratio(resources) -> float | None:
    if not resources or not resources["total_teachers"]:
        return None
    return _safe_div(resources["total_students"], resources["total_teachers"])


def classroom_utilisation(resources) -> float | None:
    if not resources or not resources["classroom_capacity"]:
        return None
    return _safe_div(resources["total_students"], resources["classroom_capacity"])


# ----------------------------------------------------- priority scoring
def _factor_teacher_ratio(resources) -> tuple[float, str, list[str]]:
    """Higher ratio -> higher need. Returns (0-1 severity, label, missing)."""
    missing = []
    if not resources or resources["total_teachers"] is None or resources["total_students"] is None:
        missing.append("teacher/student counts")
        return 0.0, "Unknown", missing
    ratio = resources["total_students"] / max(resources["total_teachers"], 1)
    if ratio >= THRESHOLDS["student_teacher_ratio_critical"]:
        sev = 1.0
        label = f"Critical ratio {ratio:.0f}:1"
    elif ratio >= THRESHOLDS["student_teacher_ratio_high"]:
        sev = 0.7
        label = f"High ratio {ratio:.0f}:1"
    elif ratio >= 30:
        sev = 0.4
        label = f"Elevated ratio {ratio:.0f}:1"
    else:
        sev = 0.1
        label = f"Adequate ratio {ratio:.0f}:1"
    return sev, label, missing


def _factor_classroom(resources) -> tuple[float, str, list[str]]:
    missing = []
    util = classroom_utilisation(resources)
    if util is None:
        missing.append("classroom capacity")
        return 0.0, "Unknown", missing
    if util >= THRESHOLDS["classroom_utilisation_critical"]:
        return 1.0, f"Over capacity ({util*100:.0f}%)", missing
    if util >= THRESHOLDS["classroom_utilisation_high"]:
        return 0.7, f"Near capacity ({util*100:.0f}%)", missing
    if util >= 0.80:
        return 0.4, f"Tight ({util*100:.0f}%)", missing
    return 0.1, f"Comfortable ({util*100:.0f}%)", missing


def _factor_financial(resources) -> tuple[float, str, list[str]]:
    missing = []
    if not resources:
        return 0.0, "Unknown", ["resource data"]
    # Combine tuition barrier + aid coverage. Higher fee + lower aid = higher need.
    fee = resources["avg_tuition_fee"]
    aid = resources["financial_aid_pct"]
    barrier = resources["financial_barrier_flag"]
    if fee is None and aid is None:
        missing.append("financial data")
        return 0.0, "Unknown", missing
    fee = fee or 0
    aid = aid or 0
    # Normalise fee severity (assume >12000 BDT/year is high barrier)
    fee_sev = min(fee / 12000.0, 1.0) if fee > 0 else 0.0
    # Aid below 30% with a fee -> higher need
    aid_sev = max(0.0, (40 - aid) / 40.0) if fee > 0 else 0.0
    barrier_sev = 0.5 if barrier else 0.0
    sev = max(fee_sev, aid_sev, barrier_sev)
    if sev >= 0.7:
        label = f"High financial barrier (fee {fee:.0f}, aid {aid:.0f}%)"
    elif sev >= 0.4:
        label = f"Moderate financial pressure (fee {fee:.0f}, aid {aid:.0f}%)"
    else:
        label = f"Accessible (fee {fee:.0f}, aid {aid:.0f}%)"
    return sev, label, missing


def _factor_materials(resources) -> tuple[float, str, list[str]]:
    missing = []
    if not resources or resources["learning_material_score"] is None:
        missing.append("material score")
        return 0.0, "Unknown", missing
    score = resources["learning_material_score"]
    sev = max(0.0, (70 - score) / 70.0)
    label = f"Material availability {score}/100"
    return sev, label, missing


def _factor_digital(resources) -> tuple[float, str, list[str]]:
    missing = []
    if not resources or resources["digital_devices"] is None or resources["total_students"] is None:
        missing.append("digital device count")
        return 0.0, "Unknown", missing
    students = max(resources["total_students"], 1)
    per_student = resources["digital_devices"] / students
    internet = resources["has_internet"]
    if per_student < 0.02 and not internet:
        sev = 1.0
        label = f"Severely limited digital access ({resources['digital_devices']} devices, no internet)"
    elif per_student < THRESHOLDS["digital_devices_per_student_low"]:
        sev = 0.7
        label = f"Low device access ({resources['digital_devices']} devices)"
    elif not internet:
        sev = 0.5
        label = "No internet access"
    else:
        sev = 0.1
        label = f"Digital access available ({resources['digital_devices']} devices, internet)"
    return sev, label, missing


def _factor_infrastructure(resources) -> tuple[float, str, list[str]]:
    missing = []
    if not resources or resources["infrastructure_score"] is None:
        missing.append("infrastructure score")
        return 0.0, "Unknown", missing
    score = resources["infrastructure_score"]
    sev = max(0.0, (70 - score) / 70.0)
    if not resources["has_electricity"]:
        sev = max(sev, 0.8)
    if not resources["has_disability_access"]:
        sev = max(sev, 0.4)
        label_extra = "no disability access"
    else:
        label_extra = "disability access present"
    label = f"Infrastructure {score}/100, {label_extra}"
    return sev, label, missing


def _factor_retention(conn, school_id, resources) -> tuple[float, str, list[str]]:
    """Use recent enrolment history to estimate retention pressure."""
    missing = []
    rows = conn.execute(
        """SELECT year, enrolled, dropouts FROM enrolment_history
           WHERE school_id = ? AND grade IS NULL AND is_actual = 1
           ORDER BY year DESC LIMIT 3""",
        (school_id,),
    ).fetchall()
    if not rows or rows[0]["enrolled"] is None:
        missing.append("retention history")
        return 0.0, "Unknown", missing
    latest = rows[0]
    dropout_rate = (latest["dropouts"] or 0) / max(latest["enrolled"], 1)
    if dropout_rate >= 0.10:
        sev = 1.0
        label = f"High dropout {dropout_rate*100:.1f}% ({latest['year']})"
    elif dropout_rate >= 0.05:
        sev = 0.6
        label = f"Moderate dropout {dropout_rate*100:.1f}% ({latest['year']})"
    elif dropout_rate >= 0.02:
        sev = 0.3
        label = f"Low dropout {dropout_rate*100:.1f}% ({latest['year']})"
    else:
        sev = 0.1
        label = f"Strong retention {dropout_rate*100:.1f}% dropout ({latest['year']})"
    return sev, label, missing


def _factor_future_demand(conn, school_id, resources) -> tuple[float, str, list[str]]:
    """Compare projected demand vs current capacity."""
    missing = []
    school = conn.execute("SELECT region FROM schools WHERE id = ?", (school_id,)).fetchone()
    if not school:
        return 0.0, "Unknown", ["school"]
    proj = conn.execute(
        """SELECT * FROM demand_projections
           WHERE region = ? AND is_actual = 0
           ORDER BY year DESC LIMIT 1""",
        (school["region"],),
    ).fetchone()
    cap = conn.execute(
        "SELECT max_students FROM school_capacity WHERE school_id = ?", (school_id,)
    ).fetchone()
    if not proj or not cap or cap["max_students"] is None:
        missing.append("future demand projection")
        return 0.0, "Unknown", missing
    growth = (proj["projected_students"] - (resources["total_students"] or 0)) / max(cap["max_students"], 1)
    if growth >= 0.30:
        sev = 1.0
        label = f"High future pressure (+{growth*100:.0f}% of capacity)"
    elif growth >= 0.15:
        sev = 0.7
        label = f"Moderate future pressure (+{growth*100:.0f}%)"
    elif growth >= 0.05:
        sev = 0.4
        label = f"Growing demand (+{growth*100:.0f}%)"
    else:
        sev = 0.1
        label = f"Stable demand ({growth*100:+.0f}%)"
    return sev, label, missing


FACTOR_FUNCS = {
    "w_teacher_ratio": _factor_teacher_ratio,
    "w_classroom": _factor_classroom,
    "w_financial": _factor_financial,
    "w_materials": _factor_materials,
    "w_digital": _factor_digital,
    "w_infrastructure": _factor_infrastructure,
    # w_retention and w_future_demand need conn — handled specially
}


def calculate_priority_score(school_id: int, weights: dict | None = None) -> dict | None:
    """Compute the explainable Equity Priority Score for a school.

    Returns dict with score (0-100), category, factors (list), missing_data.
    """
    conn = get_db()
    school = conn.execute("SELECT * FROM schools WHERE id = ?", (school_id,)).fetchone()
    if not school:
        conn.close()
        return None
    resources = conn.execute(
        "SELECT * FROM school_resources WHERE school_id = ?", (school_id,)
    ).fetchone()
    if weights is None:
        weights = get_active_weights(conn)

    factors: list[dict] = []
    missing_all: list[str] = []
    total_weight = 0.0
    total_severity = 0.0

    for weight_key, func in FACTOR_FUNCS.items():
        sev, label, missing = func(resources)
        w = weights.get(weight_key, 0)
        factors.append({
            "key": weight_key,
            "label": label,
            "severity": round(sev, 3),
            "weight": w,
            "contribution": round(sev * w * 100, 1),
        })
        total_severity += sev * w
        total_weight += w
        missing_all.extend(missing)

    # Retention (needs conn)
    sev, label, missing = _factor_retention(conn, school_id, resources)
    w = weights.get("w_retention", 0)
    factors.append({
        "key": "w_retention",
        "label": label,
        "severity": round(sev, 3),
        "weight": w,
        "contribution": round(sev * w * 100, 1),
    })
    total_severity += sev * w
    total_weight += w
    missing_all.extend(missing)

    # Future demand (needs conn)
    sev, label, missing = _factor_future_demand(conn, school_id, resources)
    w = weights.get("w_future_demand", 0)
    factors.append({
        "key": "w_future_demand",
        "label": label,
        "severity": round(sev, 3),
        "weight": w,
        "contribution": round(sev * w * 100, 1),
    })
    total_severity += sev * w
    total_weight += w
    missing_all.extend(missing)

    # Normalise to 0-100 (if weights don't sum to 1, scale)
    score = (total_severity / total_weight * 100) if total_weight > 0 else 0.0
    score = round(min(max(score, 0), 100), 1)

    if score >= 70:
        category = "Critical"
    elif score >= 50:
        category = "High"
    elif score >= 30:
        category = "Moderate"
    else:
        category = "Lower"

    # Deduplicate missing list
    seen = set()
    missing_unique = [m for m in missing_all if not (m in seen or seen.add(m))]

    # Persist the score
    factors_json = json.dumps(factors)
    conn.execute(
        """INSERT INTO equity_scores
           (school_id, priority_score, category, factors_json, missing_data,
            computed_at, weights_id)
           VALUES (?,?,?,?,?,?,?)
           ON CONFLICT(school_id, weights_id) DO UPDATE SET
             priority_score=excluded.priority_score,
             category=excluded.category,
             factors_json=excluded.factors_json,
             missing_data=excluded.missing_data,
             computed_at=excluded.computed_at""",
        (school_id, score, category, factors_json, ", ".join(missing_unique) or None,
         _now(), None),
    )
    conn.commit()
    conn.close()

    return {
        "school_id": school_id,
        "school_name": school["name"],
        "priority_score": score,
        "category": category,
        "factors": factors,
        "missing_data": ", ".join(missing_unique) if missing_unique else None,
    }


def recompute_all_scores() -> list[dict]:
    """Recompute priority scores for every active school."""
    conn = get_db()
    weights = get_active_weights(conn)
    school_ids = [r["id"] for r in conn.execute(
        "SELECT id FROM schools WHERE is_active = 1 ORDER BY name"
    ).fetchall()]
    conn.close()
    return [calculate_priority_score(sid, weights) for sid in school_ids]


def get_priority_ranking() -> list[dict]:
    """Return all schools ranked by priority score (highest first)."""
    conn = get_db()
    rows = conn.execute(
        """SELECT s.id, s.name, s.district, s.region, s.school_type,
                  es.priority_score, es.category, es.missing_data,
                  r.total_students, r.total_teachers
           FROM schools s
           LEFT JOIN equity_scores es ON es.school_id = s.id
           LEFT JOIN school_resources r ON r.school_id = s.id
           WHERE s.is_active = 1
           ORDER BY (es.priority_score IS NULL), es.priority_score DESC, s.name"""
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


# --------------------------------------------------- shortage detection
def detect_shortages(school_id: int | None = None) -> list[dict]:
    """Scan resources and insert/update shortage records.

    Returns the list of currently-detected shortages for the school(s).
    Existing human-managed shortages (status != 'Identified') are preserved.
    """
    conn = get_db()
    if school_id:
        schools = conn.execute(
            """SELECT s.*, r.* FROM schools s
               LEFT JOIN school_resources r ON r.school_id = s.id
               WHERE s.id = ? AND s.is_active = 1""",
            (school_id,),
        ).fetchall()
    else:
        schools = conn.execute(
            """SELECT s.*, r.* FROM schools s
               LEFT JOIN school_resources r ON r.school_id = s.id
               WHERE s.is_active = 1"""
        ).fetchall()

    detected: list[dict] = []
    for sch in schools:
        sid = sch["id"]
        region = sch["region"]
        # Teacher shortage
        ratio = student_teacher_ratio(sch)
        if ratio is not None and ratio >= THRESHOLDS["student_teacher_ratio_high"]:
            required = int(sch["total_students"] / THRESHOLDS["student_teacher_ratio_high"]) + 1
            current = sch["total_teachers"]
            sev = "Critical" if ratio >= THRESHOLDS["student_teacher_ratio_critical"] else "High"
            detected.append(_upsert_shortage(
                conn, sid, region, "teacher", sev, required, current,
                f"Student-teacher ratio {ratio:.0f}:1 exceeds {THRESHOLDS['student_teacher_ratio_high']}:1 threshold"
            ))
        # Classroom shortage
        util = classroom_utilisation(sch)
        if util is not None and util >= THRESHOLDS["classroom_utilisation_high"]:
            required = int(sch["total_students"] / 40) + 1  # ideal 40/classroom
            current = sch["total_classrooms"] or 0
            sev = "Critical" if util >= THRESHOLDS["classroom_utilisation_critical"] else "High"
            detected.append(_upsert_shortage(
                conn, sid, region, "classroom", sev, required, current,
                f"Enrolment at {util*100:.0f}% of classroom capacity"
            ))
        # Textbook shortage
        if sch["textbooks_available"] is not None and sch["textbooks_available"] < THRESHOLDS["textbook_coverage_low"]:
            required = sch["total_students"] or 0
            current = int(required * sch["textbooks_available"] / 100)
            sev = "Critical" if sch["textbooks_available"] < 40 else "Moderate"
            detected.append(_upsert_shortage(
                conn, sid, region, "textbook", sev, required, current,
                f"Textbook coverage only {sch['textbooks_available']}%"
            ))
        # Digital device shortage
        if sch["digital_devices"] is not None and sch["total_students"]:
            per_student = sch["digital_devices"] / sch["total_students"]
            if per_student < THRESHOLDS["digital_devices_per_student_low"]:
                required = int(sch["total_students"] * 0.10)  # target 1 device / 10 students
                current = sch["digital_devices"]
                sev = "High" if per_student < 0.02 else "Moderate"
                detected.append(_upsert_shortage(
                    conn, sid, region, "device", sev, required, current,
                    f"Only {sch['digital_devices']} devices for {sch['total_students']} students"
                ))
        # Internet
        if sch["has_internet"] == 0 and sch["total_students"]:
            detected.append(_upsert_shortage(
                conn, sid, region, "internet", "High", 1, 0,
                "No internet connectivity"
            ))
        # Electricity
        if sch["has_electricity"] == 0 and sch["total_students"]:
            detected.append(_upsert_shortage(
                conn, sid, region, "electricity", "Critical", 1, 0,
                "No reliable electricity supply"
            ))
        # Disability access
        if sch["has_disability_access"] == 0 and sch["total_students"]:
            detected.append(_upsert_shortage(
                conn, sid, region, "disability_access", "Moderate", 1, 0,
                "No accessibility infrastructure for students with disabilities"
            ))
        # Learning materials
        if sch["learning_material_score"] is not None and sch["learning_material_score"] < 50:
            sev = "High" if sch["learning_material_score"] < 30 else "Moderate"
            detected.append(_upsert_shortage(
                conn, sid, region, "material", sev, 100, sch["learning_material_score"],
                f"Material availability score {sch['learning_material_score']}/100"
            ))
    conn.commit()
    conn.close()
    return detected


def _upsert_shortage(conn, school_id, region, shortage_type, severity,
                     required, current, note) -> dict:
    """Insert a shortage only if an open one of the same type doesn't exist."""
    gap = max((required or 0) - (current or 0), 0)
    existing = conn.execute(
        """SELECT id FROM resource_shortages
           WHERE school_id = ? AND shortage_type = ?
           AND status IN ('Identified','Under review','Approved','Funded','In progress')""",
        (school_id, shortage_type),
    ).fetchone()
    if existing:
        conn.execute(
            """UPDATE resource_shortages SET severity=?, required_quantity=?,
               current_quantity=?, gap=?, notes=?, region=?, identified_at=?
               WHERE id=?""",
            (severity, required, current, gap, note, region, _today(), existing["id"]),
        )
        sid = existing["id"]
    else:
        cur = conn.execute(
            """INSERT INTO resource_shortages
               (school_id, shortage_type, severity, required_quantity,
                current_quantity, gap, region, identified_at, status, notes)
               VALUES (?,?,?,?,?,?,?,?, 'Identified', ?)""",
            (school_id, shortage_type, severity, required, current, gap,
             region, _today(), note),
        )
        sid = cur.lastrowid
    return {
        "id": sid, "school_id": school_id, "shortage_type": shortage_type,
        "severity": severity, "required": required, "current": current,
        "gap": gap, "note": note,
    }


def list_shortages(region=None, shortage_type=None, severity=None, status=None):
    conn = get_db()
    sql = """
        SELECT rs.*, s.name AS school_name, s.district, s.region, s.school_type
        FROM resource_shortages rs
        JOIN schools s ON s.id = rs.school_id
        WHERE 1=1
    """
    params = []
    if region:
        sql += " AND rs.region = ?"; params.append(region)
    if shortage_type:
        sql += " AND rs.shortage_type = ?"; params.append(shortage_type)
    if severity:
        sql += " AND rs.severity = ?"; params.append(severity)
    if status:
        sql += " AND rs.status = ?"; params.append(status)
    sql += " ORDER BY CASE rs.severity WHEN 'Critical' THEN 0 WHEN 'High' THEN 1 WHEN 'Moderate' THEN 2 ELSE 3 END, rs.identified_at DESC"
    rows = conn.execute(sql, params).fetchall()
    conn.close()
    return [dict(r) for r in rows]


# ----------------------------------------------------- recommendations
def generate_recommendations(school_id: int) -> list[dict]:
    """Turn detected shortages into actionable recommendations."""
    conn = get_db()
    school = conn.execute("SELECT * FROM schools WHERE id = ?", (school_id,)).fetchone()
    if not school:
        conn.close()
        return []
    # Ensure shortages are fresh
    detect_shortages(school_id)
    shortages = conn.execute(
        """SELECT * FROM resource_shortages
           WHERE school_id = ? AND status IN ('Identified','Under review')""",
        (school_id,),
    ).fetchall()

    type_map = {
        "teacher": ("teacher", "Additional qualified teachers", "Reduce student-teacher ratio"),
        "classroom": ("classroom", "Additional classroom capacity", "Relieve overcrowding"),
        "textbook": ("material", "Textbook supply", "Ensure every student has required texts"),
        "device": ("device", "Digital learning devices", "Enable digital learning access"),
        "internet": ("infrastructure", "Internet connectivity", "Connect school to online resources"),
        "electricity": ("infrastructure", "Reliable electricity", "Power learning and devices"),
        "disability_access": ("accessibility", "Accessibility improvements", "Include students with disabilities"),
        "material": ("material", "Learning material supply", "Raise material availability"),
    }
    sev_priority = {"Critical": "Critical", "High": "High", "Moderate": "Moderate", "Low": "Low"}
    created = []
    for sh in shortages:
        rec_type, title, why = type_map.get(sh["shortage_type"], ("material", "Resource support", "Address shortage"))
        # Don't duplicate a Proposed recommendation of the same type
        existing = conn.execute(
            """SELECT id FROM resource_recommendations
               WHERE school_id = ? AND recommendation_type = ? AND status = 'Proposed'""",
            (school_id, rec_type),
        ).fetchone()
        if existing:
            continue
        qty = sh["gap"] or sh["required_quantity"] or 1
        cur = conn.execute(
            """INSERT INTO resource_recommendations
               (school_id, recommendation_type, description, priority,
                suggested_quantity, justification, status, created_at)
               VALUES (?,?,?,?,?,?, 'Proposed', ?)""",
            (school_id, rec_type, f"{title}: {qty} unit(s)",
             sev_priority.get(sh["severity"], "Moderate"), qty,
             f"{why}. Detected: {sh['notes']}", _now()),
        )
        created.append({
            "id": cur.lastrowid, "school_id": school_id, "type": rec_type,
            "description": f"{title}: {qty} unit(s)", "priority": sev_priority.get(sh["severity"], "Moderate"),
            "qty": qty, "justification": f"{why}. Detected: {sh['notes']}",
        })
    conn.commit()
    conn.close()
    return created


def list_recommendations(school_id: int | None = None, status: str | None = None):
    conn = get_db()
    sql = """
        SELECT rr.*, s.name AS school_name, s.district, s.region
        FROM resource_recommendations rr
        JOIN schools s ON s.id = rr.school_id
        WHERE 1=1
    """
    params = []
    if school_id:
        sql += " AND rr.school_id = ?"; params.append(school_id)
    if status:
        sql += " AND rr.status = ?"; params.append(status)
    sql += " ORDER BY CASE rr.priority WHEN 'Critical' THEN 0 WHEN 'High' THEN 1 WHEN 'Moderate' THEN 2 ELSE 3 END, rr.created_at DESC"
    rows = conn.execute(sql, params).fetchall()
    conn.close()
    return [dict(r) for r in rows]


# ----------------------------------------------------------- disparity
def disparity_comparison(school_ids: list[int]) -> dict:
    """Compare selected schools across all equity indicators.

    Returns structured data for charts + a 'most_disadvantaged' summary
    that flags the school with the worst reading on each indicator.
    """
    if not school_ids:
        return {"schools": [], "indicators": [], "disadvantaged": {}}
    conn = get_db()
    placeholders = ",".join("?" * len(school_ids))
    rows = conn.execute(
        f"""SELECT s.id, s.name, s.district, s.region, s.school_type,
               r.total_students, r.total_teachers, r.qualified_teachers,
               r.total_classrooms, r.classroom_capacity, r.textbooks_available,
               r.digital_devices, r.has_internet, r.has_electricity,
               r.has_disability_access, r.has_multilingual_resources,
               r.learning_material_score, r.infrastructure_score,
               r.avg_tuition_fee, r.financial_aid_pct,
               es.priority_score, es.category
           FROM schools s
           LEFT JOIN school_resources r ON r.school_id = s.id
           LEFT JOIN equity_scores es ON es.school_id = s.id
           WHERE s.id IN ({placeholders})""",
        school_ids,
    ).fetchall()
    conn.close()

    schools = [dict(r) for r in rows]
    # Compute derived indicators per school
    for s in schools:
        s["student_teacher_ratio"] = (
            round(s["total_students"] / s["total_teachers"], 1)
            if s["total_students"] and s["total_teachers"] else None
        )
        s["classroom_utilisation"] = (
            round(s["total_students"] / s["classroom_capacity"] * 100, 1)
            if s["total_students"] and s["classroom_capacity"] else None
        )
        s["devices_per_student"] = (
            round(s["digital_devices"] / s["total_students"], 3)
            if s["digital_devices"] is not None and s["total_students"] else None
        )

    indicators = [
        ("Student-teacher ratio", "student_teacher_ratio", "lower_better"),
        ("Classroom utilisation %", "classroom_utilisation", "lower_better"),
        ("Textbook coverage %", "textbooks_available", "higher_better"),
        ("Devices per student", "devices_per_student", "higher_better"),
        ("Learning material score", "learning_material_score", "higher_better"),
        ("Infrastructure score", "infrastructure_score", "higher_better"),
        ("Financial aid %", "financial_aid_pct", "higher_better"),
        ("Avg tuition fee", "avg_tuition_fee", "lower_better"),
        ("Equity priority score", "priority_score", "lower_better"),
    ]
    # Determine most disadvantaged per indicator (worst value)
    disadvantaged = {}
    for label, key, direction in indicators:
        valid = [(s["name"], s[key]) for s in schools if s[key] is not None]
        if not valid:
            disadvantaged[label] = None
            continue
        if direction == "lower_better":
            worst = max(valid, key=lambda x: x[1])
        else:
            worst = min(valid, key=lambda x: x[1])
        disadvantaged[label] = worst[0]
    return {"schools": schools, "indicators": indicators, "disadvantaged": disadvantaged}


# ----------------------------------------------------------- subsidies
def list_subsidies(school_id: int | None = None, status: str | None = None):
    conn = get_db()
    sql = """
        SELECT sub.*, s.name AS school_name, s.district, s.region
        FROM subsidies sub
        JOIN schools s ON s.id = sub.school_id
        WHERE 1=1
    """
    params = []
    if school_id:
        sql += " AND sub.school_id = ?"; params.append(school_id)
    if status:
        sql += " AND sub.approval_status = ?"; params.append(status)
    sql += " ORDER BY sub.allocation_date DESC"
    rows = conn.execute(sql, params).fetchall()
    conn.close()
    return [dict(r) for r in rows]


# ----------------------------------------------------------- allocations
def list_allocations(school_id: int | None = None, status: str | None = None):
    conn = get_db()
    sql = """
        SELECT a.*, s.name AS school_name, s.district, s.region
        FROM allocations a
        JOIN schools s ON s.id = a.school_id
        WHERE 1=1
    """
    params = []
    if school_id:
        sql += " AND a.school_id = ?"; params.append(school_id)
    if status:
        sql += " AND a.status = ?"; params.append(status)
    sql += " ORDER BY a.created_at DESC"
    rows = conn.execute(sql, params).fetchall()
    conn.close()
    return [dict(r) for r in rows]


# ----------------------------------------------------------- dashboard
def equity_dashboard_stats() -> dict:
    """Aggregate counts for the central equity dashboard. Always real DB counts."""
    conn = get_db()
    stats = {
        "total_schools": conn.execute("SELECT COUNT(*) AS n FROM schools WHERE is_active=1").fetchone()["n"],
        "total_students": conn.execute("SELECT COALESCE(SUM(total_students),0) AS n FROM school_resources").fetchone()["n"],
        "total_teachers": conn.execute("SELECT COALESCE(SUM(total_teachers),0) AS n FROM school_resources").fetchone()["n"],
        "underserved": conn.execute(
            """SELECT COUNT(*) AS n FROM equity_scores WHERE category IN ('Critical','High')"""
        ).fetchone()["n"],
        "needs_resources": conn.execute(
            """SELECT COUNT(DISTINCT school_id) AS n FROM resource_shortages
               WHERE status IN ('Identified','Under review','Approved','Funded','In progress')"""
        ).fetchone()["n"],
        "teacher_shortages": conn.execute(
            """SELECT COUNT(DISTINCT school_id) AS n FROM resource_shortages
               WHERE shortage_type='teacher' AND status NOT IN ('Completed')"""
        ).fetchone()["n"],
        "classroom_shortages": conn.execute(
            """SELECT COUNT(DISTINCT school_id) AS n FROM resource_shortages
               WHERE shortage_type='classroom' AND status NOT IN ('Completed')"""
        ).fetchone()["n"],
        "limited_digital": conn.execute(
            """SELECT COUNT(*) AS n FROM school_resources
               WHERE has_internet=0 OR digital_devices=0 OR digital_devices IS NULL"""
        ).fetchone()["n"],
        "subsidised_schools": conn.execute(
            """SELECT COUNT(DISTINCT school_id) AS n FROM subsidies
               WHERE approval_status IN ('Approved','Released')"""
        ).fetchone()["n"],
        "total_subsidy_amount": conn.execute(
            """SELECT COALESCE(SUM(amount),0) AS n FROM subsidies
               WHERE approval_status IN ('Approved','Released')"""
        ).fetchone()["n"],
        "still_needs_assistance": conn.execute(
            """SELECT COUNT(DISTINCT school_id) AS n FROM resource_shortages
               WHERE status IN ('Identified','Under review','Approved','Funded','In progress')"""
        ).fetchone()["n"],
        "critical_priority": conn.execute(
            "SELECT COUNT(*) AS n FROM equity_scores WHERE category='Critical'"
        ).fetchone()["n"],
        "high_priority": conn.execute(
            "SELECT COUNT(*) AS n FROM equity_scores WHERE category='High'"
        ).fetchone()["n"],
    }
    # Regional breakdown
    stats["by_region"] = [dict(r) for r in conn.execute(
        """SELECT s.region,
                  COUNT(*) AS school_count,
                  COALESCE(SUM(r.total_students),0) AS students,
                  COALESCE(SUM(r.total_teachers),0) AS teachers,
                  SUM(CASE WHEN es.category='Critical' THEN 1 ELSE 0 END) AS critical,
                  SUM(CASE WHEN es.category='High' THEN 1 ELSE 0 END) AS high
           FROM schools s
           LEFT JOIN school_resources r ON r.school_id = s.id
           LEFT JOIN equity_scores es ON es.school_id = s.id
           WHERE s.is_active=1
           GROUP BY s.region ORDER BY s.region"""
    ).fetchall()]
    # Shortage type breakdown
    stats["shortages_by_type"] = [dict(r) for r in conn.execute(
        """SELECT shortage_type, COUNT(*) AS n,
                  SUM(CASE WHEN severity='Critical' THEN 1 ELSE 0 END) AS critical
           FROM resource_shortages
           WHERE status NOT IN ('Completed')
           GROUP BY shortage_type ORDER BY n DESC"""
    ).fetchall()]
    conn.close()
    return stats
