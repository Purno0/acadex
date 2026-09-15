"""EduRecovery — generate catch-up plans from missed lessons + weak concepts."""
from datetime import datetime
from database import get_db


def generate_recovery_plan(student_id, event_id=None, available_days=7):
    """
    Build a catch-up plan from:
    - missed lessons (SchoolShield)
    - weak concepts (ExamGap / Pulse)
    - available recovery days
    """
    conn = get_db()
    student = conn.execute("SELECT * FROM students WHERE id = ?", (student_id,)).fetchone()
    if not student:
        conn.close()
        return None

    if event_id is None:
        event = conn.execute(
            """SELECT e.* FROM school_events e
               JOIN missed_lessons m ON m.event_id = e.id
               WHERE m.student_id = ? AND e.status = 'Active'
               ORDER BY e.start_date DESC LIMIT 1""",
            (student_id,),
        ).fetchone()
        event_id = event["id"] if event else None
        if event:
            available_days = max(event["missed_days"] + 2, available_days)

    missed = []
    if event_id:
        missed = conn.execute(
            """SELECT subject, lesson_title FROM missed_lessons
               WHERE student_id = ? AND event_id = ?""",
            (student_id, event_id),
        ).fetchall()

    weak = conn.execute(
        """SELECT subject, concept_name, score FROM concepts
           WHERE student_id = ? AND score < 70
           ORDER BY score ASC""",
        (student_id,),
    ).fetchall()

    tasks = []
    day = 1

    # Day-by-day: missed lessons first, then weak concept practice, review, reassessment
    for m in missed:
        if day > available_days - 2:
            break
        task_type = "Worksheet" if "Worksheet" in m["lesson_title"] or "Practice" in m["lesson_title"] else "Lesson"
        tasks.append(
            {
                "day_number": day,
                "subject": m["subject"],
                "title": m["lesson_title"] if task_type == "Lesson" else f"{m['subject']}: Worksheet",
                "task_type": task_type,
                "content": f"Catch up: {m['lesson_title']}. Complete reading and practice.",
            }
        )
        day += 1

    for w in weak:
        if day > available_days - 2:
            break
        # Avoid duplicate subject/title already scheduled
        if any(t["title"] == w["concept_name"] or w["concept_name"] in t["title"] for t in tasks):
            tasks.append(
                {
                    "day_number": day,
                    "subject": w["subject"],
                    "title": f"{w['concept_name']} Practice",
                    "task_type": "Practice",
                    "content": f"Targeted practice on weak concept: {w['concept_name']} ({w['score']:.0f}%).",
                }
            )
            day += 1
        else:
            tasks.append(
                {
                    "day_number": day,
                    "subject": w["subject"],
                    "title": w["concept_name"],
                    "task_type": "Practice",
                    "content": f"Focus on {w['concept_name']} — scored {w['score']:.0f}%.",
                }
            )
            day += 1

    # Fill remaining days with review / practice / reassessment
    while day <= available_days:
        if day == available_days:
            primary = weak[0]["subject"] if weak else (missed[0]["subject"] if missed else "General")
            concept = weak[0]["concept_name"] if weak else "recent topics"
            tasks.append(
                {
                    "day_number": day,
                    "subject": primary,
                    "title": "Reassessment",
                    "task_type": "Reassessment",
                    "content": f"Short reassessment on {concept} with teacher.",
                }
            )
        elif day == available_days - 1 or (day % 5 == 0):
            tasks.append(
                {
                    "day_number": day,
                    "subject": "General",
                    "title": "Review",
                    "task_type": "Review",
                    "content": "Review all catch-up notes and mark unclear points.",
                }
            )
        else:
            subj = weak[0]["subject"] if weak else "Mathematics"
            concept = weak[0]["concept_name"] if weak else "core skills"
            tasks.append(
                {
                    "day_number": day,
                    "subject": subj,
                    "title": "Practice",
                    "task_type": "Practice",
                    "content": f"Extra practice: {concept}.",
                }
            )
        day += 1

    # Replace any existing active plan for this student+event
    existing = conn.execute(
        "SELECT id FROM recovery_plans WHERE student_id = ? AND status = 'Active'",
        (student_id,),
    ).fetchall()
    for ex in existing:
        conn.execute("DELETE FROM recovery_tasks WHERE plan_id = ?", (ex["id"],))
        conn.execute("DELETE FROM recovery_plans WHERE id = ?", (ex["id"],))

    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    cur = conn.execute(
        """INSERT INTO recovery_plans (student_id, event_id, created_at, status, available_days)
           VALUES (?,?,?,?,?)""",
        (student_id, event_id, now, "Active", available_days),
    )
    plan_id = cur.lastrowid

    for t in tasks:
        conn.execute(
            """INSERT INTO recovery_tasks
               (plan_id, day_number, subject, title, task_type, content, status, progress)
               VALUES (?,?,?,?,?,?, 'Pending', 0)""",
            (plan_id, t["day_number"], t["subject"], t["title"], t["task_type"], t["content"]),
        )

    conn.commit()
    plan = get_plan(plan_id, conn)
    conn.close()
    return plan


def get_plan(plan_id, conn=None):
    own = conn is None
    if own:
        conn = get_db()
    plan = conn.execute("SELECT * FROM recovery_plans WHERE id = ?", (plan_id,)).fetchone()
    if not plan:
        if own:
            conn.close()
        return None
    tasks = conn.execute(
        "SELECT * FROM recovery_tasks WHERE plan_id = ? ORDER BY day_number",
        (plan_id,),
    ).fetchall()
    result = dict(plan)
    result["tasks"] = [dict(t) for t in tasks]
    if own:
        conn.close()
    return result


def get_student_plans(student_id):
    conn = get_db()
    plans = conn.execute(
        "SELECT * FROM recovery_plans WHERE student_id = ? ORDER BY created_at DESC",
        (student_id,),
    ).fetchall()
    out = []
    for p in plans:
        out.append(get_plan(p["id"], conn))
    conn.close()
    return out


def exam_gap(student_id, exam_id=None):
    """Identify weak concepts after an exam."""
    conn = get_db()
    q = "SELECT * FROM concepts WHERE student_id = ?"
    params = [student_id]
    if exam_id:
        q += " AND exam_id = ?"
        params.append(exam_id)
    q += " ORDER BY score ASC"
    concepts = [dict(r) for r in conn.execute(q, params).fetchall()]
    conn.close()
    if not concepts:
        return {"concepts": [], "priority_gap": None, "recommendation": "No exam concept data yet."}
    priority = concepts[0]
    return {
        "concepts": concepts,
        "priority_gap": priority,
        "recommendation": f"Targeted practice on {priority['concept_name']} ({priority['score']:.0f}%)",
    }
