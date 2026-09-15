"""Pulse Insight — explainable student risk scoring from database data."""
from database import get_db


def _attendance_stats(conn, student_id):
    rows = conn.execute(
        "SELECT status FROM attendance WHERE student_id = ? ORDER BY date DESC LIMIT 12",
        (student_id,),
    ).fetchall()
    if not rows:
        return 100.0, 0, []
    absent = sum(1 for r in rows if r["status"] == "Absent")
    late = sum(1 for r in rows if r["status"] == "Late")
    rate = 100.0 * (len(rows) - absent - late * 0.5) / len(rows)
    return rate, absent, rows


def calculate_pulse(student_id):
    """Return risk score, status, reasons, and recommendation from live DB data."""
    conn = get_db()
    student = conn.execute(
        "SELECT s.*, c.name AS class_name FROM students s JOIN classes c ON c.id = s.class_id WHERE s.id = ?",
        (student_id,),
    ).fetchone()
    if not student:
        conn.close()
        return None

    score = 0
    reasons = []
    details = {"grades": [], "missing": [], "concepts": [], "attendance": {}}

    # 1) Attendance decline
    rate, absent, _ = _attendance_stats(conn, student_id)
    details["attendance"] = {"rate": round(rate, 1), "recent_absences": absent}
    if rate < 70:
        score += 10
        reasons.append(f"Attendance decline: {rate:.0f}% recent rate ({absent} absences)")
    elif rate < 85:
        score += 5
        reasons.append(f"Attendance watch: {rate:.0f}% recent rate")

    # 2) Grade decline
    grades = conn.execute(
        "SELECT subject, score, previous_score FROM grades WHERE student_id = ?",
        (student_id,),
    ).fetchall()
    for g in grades:
        drop = (g["previous_score"] or g["score"]) - g["score"]
        details["grades"].append(
            {"subject": g["subject"], "score": g["score"], "previous": g["previous_score"], "drop": drop}
        )
        if drop >= 20:
            score += 25
            reasons.append(f"{g['subject']}: {g['previous_score']:.0f}% -> {g['score']:.0f}%")
        elif drop >= 10:
            score += 10
            reasons.append(f"{g['subject']} declining: {g['previous_score']:.0f}% -> {g['score']:.0f}%")

    # 3) Missing assignments
    missing = conn.execute(
        "SELECT title, subject FROM assignments WHERE student_id = ? AND status = 'Missing'",
        (student_id,),
    ).fetchall()
    details["missing"] = [dict(m) for m in missing]
    miss_count = len(missing)
    if miss_count >= 3:
        score += 15
        reasons.append(f"{miss_count} missing assignments")
    elif miss_count >= 1:
        score += 8
        reasons.append(f"{miss_count} missing assignment{'s' if miss_count > 1 else ''}")

    # 4) Repeated concept difficulty
    concepts = conn.execute(
        """SELECT subject, concept_name, score, difficulty_count
           FROM concepts WHERE student_id = ? AND (score < 50 OR difficulty_count >= 2)
           ORDER BY score ASC""",
        (student_id,),
    ).fetchall()
    details["concepts"] = [dict(c) for c in concepts]
    for c in concepts:
        if c["difficulty_count"] >= 2 or c["score"] < 50:
            score += 15
            reasons.append(
                f"Repeated difficulty: {c['concept_name']} ({c['score']:.0f}%, seen {c['difficulty_count']}x)"
            )
            break  # one primary concept reason for clarity

    score = min(score, 100)

    if score >= 70:
        status = "High Priority"
    elif score >= 45:
        status = "Needs Review"
    elif score >= 25:
        status = "Watch"
    else:
        status = "Stable"

    if status == "High Priority":
        recommendation = "Immediate teacher conference + targeted practice + reassessment this week"
    elif status == "Needs Review":
        recommendation = "Targeted practice + teacher review + reassessment"
    elif status == "Watch":
        recommendation = "Monitor next assessments and check missing work"
    else:
        recommendation = "Continue regular learning routine"

    # Deduplicate reasons while preserving order
    seen = set()
    unique_reasons = []
    for r in reasons:
        if r not in seen:
            seen.add(r)
            unique_reasons.append(r)

    result = {
        "student_id": student_id,
        "student_name": student["name"],
        "class_name": student["class_name"],
        "risk_score": score,
        "status": status,
        "reasons": unique_reasons,
        "recommendation": recommendation,
        "details": details,
    }
    conn.close()
    return result


def get_all_pulse():
    conn = get_db()
    students = conn.execute("SELECT id FROM students ORDER BY name").fetchall()
    conn.close()
    results = [calculate_pulse(s["id"]) for s in students]
    order = {"High Priority": 0, "Needs Review": 1, "Watch": 2, "Stable": 3}
    results.sort(key=lambda x: (order.get(x["status"], 9), -x["risk_score"]))
    return results


def get_flagged(min_status="Watch"):
    order = {"Stable": 0, "Watch": 1, "Needs Review": 2, "High Priority": 3}
    threshold = order.get(min_status, 1)
    return [p for p in get_all_pulse() if order.get(p["status"], 0) >= threshold]
