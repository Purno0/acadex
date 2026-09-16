"""Acadex — Detect. Support. Recover."""
from datetime import datetime
from functools import wraps
import json
import threading

from flask import (
    Flask,
    flash,
    g,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

from database import get_db, init_db
from pulse import calculate_pulse, get_all_pulse, get_flagged
from recovery import exam_gap, generate_recovery_plan, get_student_plans
from seed import seed

app = Flask(__name__)
app.secret_key = "acadex-demo-secret-key-change-in-production"

_db_ready = False
_db_lock = threading.Lock()


def _ensure_db():
    """Create schema and seed demo users. Needed on Vercel (no __main__)."""
    global _db_ready
    if _db_ready:
        return
    with _db_lock:
        if _db_ready:
            return
        bootstrap()
        _db_ready = True


def login_required(roles=None):
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            if "user_id" not in session:
                return redirect(url_for("login"))
            if roles and session.get("role") not in roles:
                flash("You do not have access to that page.", "error")
                return redirect(url_for("home"))
            return fn(*args, **kwargs)

        return wrapper

    return decorator


@app.before_request
def load_user():
    _ensure_db()
    g.user = None
    g.student = None
    g.teacher = None
    if "user_id" in session:
        conn = get_db()
        g.user = conn.execute("SELECT * FROM users WHERE id = ?", (session["user_id"],)).fetchone()
        if g.user and g.user["role"] == "student":
            g.student = conn.execute(
                "SELECT * FROM students WHERE user_id = ?", (g.user["id"],)
            ).fetchone()
        if g.user and g.user["role"] == "teacher":
            g.teacher = conn.execute(
                "SELECT * FROM teachers WHERE user_id = ?", (g.user["id"],)
            ).fetchone()
        conn.close()


def today_name():
    # Demo school week includes Sunday; map Python weekday
    names = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    return names[datetime.now().weekday()]


# ---------- Auth ----------
@app.route("/")
def index():
    if "user_id" in session:
        return redirect(url_for("home"))
    return redirect(url_for("login"))


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        role_hint = request.form.get("role")
        conn = get_db()
        user = conn.execute(
            "SELECT * FROM users WHERE username = ? AND password = ?",
            (username, password),
        ).fetchone()
        conn.close()
        if user and (not role_hint or user["role"] == role_hint):
            session.clear()
            session["user_id"] = user["id"]
            session["role"] = user["role"]
            session["name"] = user["name"]
            return redirect(url_for("home"))
        flash("Invalid credentials. Try the demo accounts below.", "error")
    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


@app.route("/home")
@login_required()
def home():
    role = session["role"]
    if role == "admin":
        return redirect(url_for("admin_dashboard"))
    if role == "teacher":
        return redirect(url_for("teacher_dashboard"))
    if role == "student":
        return redirect(url_for("student_dashboard"))
    if role == "parent":
        return redirect(url_for("parent_dashboard"))
    return redirect(url_for("login"))


# ---------- Admin ----------
@app.route("/admin")
@login_required(roles=["admin"])
def admin_dashboard():
    conn = get_db()
    stats = {
        "students": conn.execute("SELECT COUNT(*) AS n FROM students").fetchone()["n"],
        "teachers": conn.execute("SELECT COUNT(*) AS n FROM teachers").fetchone()["n"],
        "classes": conn.execute("SELECT COUNT(*) AS n FROM classes").fetchone()["n"],
        "interventions": conn.execute(
            "SELECT COUNT(*) AS n FROM interventions WHERE status IN ('Active','Improving')"
        ).fetchone()["n"],
        "assignments_missing": conn.execute(
            "SELECT COUNT(*) AS n FROM assignments WHERE status = 'Missing'"
        ).fetchone()["n"],
        "events": conn.execute(
            "SELECT COUNT(*) AS n FROM school_events WHERE status = 'Active'"
        ).fetchone()["n"],
    }
    attendance_today = conn.execute(
        """SELECT status, COUNT(*) AS n FROM attendance
           WHERE date = (SELECT MAX(date) FROM attendance) GROUP BY status"""
    ).fetchall()
    alerts = conn.execute(
        "SELECT * FROM school_alerts ORDER BY created_at DESC LIMIT 5"
    ).fetchall()
    exams = conn.execute(
        """SELECT e.*, c.name AS class_name FROM exams e
           JOIN classes c ON c.id = e.class_id
           WHERE e.exam_date >= date('now') ORDER BY e.exam_date LIMIT 5"""
    ).fetchall()
    # Fallback upcoming including past-near for demo
    if not exams:
        exams = conn.execute(
            """SELECT e.*, c.name AS class_name FROM exams e
               JOIN classes c ON c.id = e.class_id
               ORDER BY e.exam_date DESC LIMIT 5"""
        ).fetchall()
    pulse = get_flagged("Watch")
    interventions = conn.execute(
        """SELECT i.*, s.name AS student_name FROM interventions i
           JOIN students s ON s.id = i.student_id
           WHERE i.status IN ('Active','Improving') ORDER BY i.created_at DESC LIMIT 5"""
    ).fetchall()
    conn.close()
    return render_template(
        "admin/dashboard.html",
        stats=stats,
        attendance_today=attendance_today,
        alerts=alerts,
        exams=exams,
        pulse=pulse,
        interventions=interventions,
    )


# ---------- Teacher ----------
@app.route("/teacher")
@login_required(roles=["teacher"])
def teacher_dashboard():
    conn = get_db()
    pulse = get_flagged("Watch")
    interventions = conn.execute(
        """SELECT i.*, s.name AS student_name FROM interventions i
           JOIN students s ON s.id = i.student_id
           ORDER BY i.created_at DESC LIMIT 8"""
    ).fetchall()
    events = conn.execute(
        """SELECT e.*, c.name AS class_name FROM school_events e
           LEFT JOIN classes c ON c.id = e.class_id
           WHERE e.status = 'Active'"""
    ).fetchall()
    alerts = conn.execute(
        "SELECT * FROM school_alerts ORDER BY created_at DESC LIMIT 4"
    ).fetchall()
    missing = conn.execute(
        """SELECT a.*, s.name AS student_name FROM assignments a
           JOIN students s ON s.id = a.student_id
           WHERE a.status = 'Missing' ORDER BY a.due_date LIMIT 8"""
    ).fetchall()
    conn.close()
    return render_template(
        "teacher/dashboard.html",
        pulse=pulse,
        interventions=interventions,
        events=events,
        alerts=alerts,
        missing=missing,
    )


@app.route("/pulse")
@login_required(roles=["admin", "teacher"])
def pulse_insight():
    results = get_all_pulse()
    selected_id = request.args.get("student", type=int)
    selected = None
    if selected_id:
        selected = calculate_pulse(selected_id)
    elif results:
        selected = results[0]
    return render_template("shared/pulse.html", results=results, selected=selected)


@app.route("/schoolshield")
@login_required(roles=["admin", "teacher"])
def schoolshield():
    conn = get_db()
    events = conn.execute(
        """SELECT e.*, c.name AS class_name FROM school_events e
           LEFT JOIN classes c ON c.id = e.class_id
           ORDER BY e.start_date DESC"""
    ).fetchall()
    event_id = request.args.get("event", type=int) or (events[0]["id"] if events else None)
    detail = None
    affected = []
    missed = []
    if event_id:
        detail = conn.execute(
            """SELECT e.*, c.name AS class_name FROM school_events e
               LEFT JOIN classes c ON c.id = e.class_id WHERE e.id = ?""",
            (event_id,),
        ).fetchone()
        affected = conn.execute(
            """SELECT DISTINCT s.id, s.name, c.name AS class_name
               FROM missed_lessons m
               JOIN students s ON s.id = m.student_id
               JOIN classes c ON c.id = s.class_id
               WHERE m.event_id = ?""",
            (event_id,),
        ).fetchall()
        missed = conn.execute(
            """SELECT m.*, s.name AS student_name FROM missed_lessons m
               JOIN students s ON s.id = m.student_id
               WHERE m.event_id = ? ORDER BY s.name, m.subject""",
            (event_id,),
        ).fetchall()
    conn.close()
    return render_template(
        "shared/schoolshield.html",
        events=events,
        detail=detail,
        affected=affected,
        missed=missed,
        event_types=["Flood", "Cyclone", "Extreme Heat", "Emergency", "School Closure"],
    )


@app.route("/schoolshield/create", methods=["POST"])
@login_required(roles=["admin", "teacher"])
def schoolshield_create():
    event_type = request.form["event_type"]
    class_id = int(request.form["class_id"])
    missed_days = int(request.form["missed_days"])
    start = request.form["start_date"]
    end = request.form["end_date"]
    title = f"{event_type} — Class closure"
    desc = request.form.get("description") or f"{event_type} disruption recorded."

    conn = get_db()
    cur = conn.execute(
        """INSERT INTO school_events
           (event_type, title, description, class_id, start_date, end_date, missed_days, status)
           VALUES (?,?,?,?,?,?,?, 'Active')""",
        (event_type, title, desc, class_id, start, end, missed_days),
    )
    event_id = cur.lastrowid
    students = conn.execute("SELECT id FROM students WHERE class_id = ?", (class_id,)).fetchall()
    # Simple missed lesson set based on timetable subjects
    subjects = conn.execute(
        "SELECT DISTINCT subject FROM timetable WHERE class_id = ? LIMIT 4",
        (class_id,),
    ).fetchall()
    for s in students:
        for sub in subjects:
            conn.execute(
                """INSERT INTO missed_lessons (event_id, student_id, subject, lesson_title)
                   VALUES (?,?,?,?)""",
                (event_id, s["id"], sub["subject"], f"{sub['subject']} — Missed lesson"),
            )
    conn.execute(
        """INSERT INTO school_alerts (title, body, severity, created_at)
           VALUES (?,?,?,?)""",
        (title, desc, "critical", datetime.now().strftime("%Y-%m-%d")),
    )
    conn.commit()
    conn.close()
    flash("SchoolShield event created. Affected students identified.", "success")
    return redirect(url_for("schoolshield", event=event_id))


@app.route("/schoolshield/recover/<int:student_id>")
@login_required(roles=["admin", "teacher", "student"])
def schoolshield_recover(student_id):
    # Students can only trigger for themselves
    if session["role"] == "student" and (not g.student or g.student["id"] != student_id):
        flash("Not allowed.", "error")
        return redirect(url_for("home"))
    event_id = request.args.get("event", type=int)
    plan = generate_recovery_plan(student_id, event_id=event_id)
    flash("EduRecovery catch-up plan created.", "success")
    if session["role"] == "student":
        return redirect(url_for("student_recovery"))
    return redirect(url_for("edurecovery", student=student_id, plan=plan["id"] if plan else None))


@app.route("/edurecovery")
@login_required(roles=["admin", "teacher", "student"])
def edurecovery():
    conn = get_db()
    if session["role"] == "student":
        student_id = g.student["id"]
        plans = get_student_plans(student_id)
        return render_template("student/recovery.html", plans=plans, student=g.student)

    students = conn.execute(
        "SELECT s.id, s.name, c.name AS class_name FROM students s JOIN classes c ON c.id = s.class_id ORDER BY s.name"
    ).fetchall()
    student_id = request.args.get("student", type=int) or (students[0]["id"] if students else None)
    plans = get_student_plans(student_id) if student_id else []
    plan_id = request.args.get("plan", type=int)
    selected = None
    if plan_id:
        for p in plans:
            if p["id"] == plan_id:
                selected = p
                break
    if not selected and plans:
        selected = plans[0]
    conn.close()
    return render_template(
        "shared/edurecovery.html",
        students=students,
        student_id=student_id,
        plans=plans,
        selected=selected,
    )


@app.route("/edurecovery/generate", methods=["POST"])
@login_required(roles=["admin", "teacher"])
def edurecovery_generate():
    student_id = int(request.form["student_id"])
    days = int(request.form.get("available_days") or 7)
    event_id = request.form.get("event_id")
    event_id = int(event_id) if event_id else None
    plan = generate_recovery_plan(student_id, event_id=event_id, available_days=days)
    flash("Catch-up plan generated from missed lessons and weak concepts.", "success")
    return redirect(url_for("edurecovery", student=student_id, plan=plan["id"]))


@app.route("/examgap")
@login_required(roles=["admin", "teacher", "student", "parent"])
def examgap_view():
    conn = get_db()
    if session["role"] == "student":
        student_id = g.student["id"]
        students = [g.student]
    elif session["role"] == "parent":
        child = conn.execute(
            "SELECT * FROM students WHERE parent_user_id = ?", (session["user_id"],)
        ).fetchone()
        student_id = child["id"] if child else None
        students = [child] if child else []
    else:
        students = conn.execute("SELECT * FROM students ORDER BY name").fetchall()
        student_id = request.args.get("student", type=int) or (students[0]["id"] if students else None)

    gap = exam_gap(student_id) if student_id else None
    exams = []
    if student_id:
        student = conn.execute("SELECT * FROM students WHERE id = ?", (student_id,)).fetchone()
        exams = conn.execute(
            """SELECT e.*, er.score FROM exams e
               LEFT JOIN exam_results er ON er.exam_id = e.id AND er.student_id = ?
               WHERE e.class_id = ? ORDER BY e.exam_date DESC""",
            (student_id, student["class_id"]),
        ).fetchall()
    conn.close()
    return render_template(
        "shared/examgap.html",
        students=students,
        student_id=student_id,
        gap=gap,
        exams=exams,
    )


@app.route("/interventions")
@login_required(roles=["admin", "teacher"])
def interventions():
    conn = get_db()
    rows = conn.execute(
        """SELECT i.*, s.name AS student_name, t.name AS teacher_name
           FROM interventions i
           JOIN students s ON s.id = i.student_id
           JOIN teachers t ON t.id = i.teacher_id
           ORDER BY i.created_at DESC"""
    ).fetchall()
    students = conn.execute("SELECT id, name FROM students ORDER BY name").fetchall()
    conn.close()
    return render_template("shared/interventions.html", rows=rows, students=students)


@app.route("/interventions/create", methods=["POST"])
@login_required(roles=["admin", "teacher"])
def interventions_create():
    conn = get_db()
    teacher_id = g.teacher["id"] if g.teacher else 1
    student_id = int(request.form["student_id"])
    # Default before score from latest math/main grade
    grade = conn.execute(
        "SELECT score FROM grades WHERE student_id = ? ORDER BY recorded_at DESC LIMIT 1",
        (student_id,),
    ).fetchone()
    before = float(request.form.get("before_score") or (grade["score"] if grade else 0))
    conn.execute(
        """INSERT INTO interventions
           (student_id, teacher_id, intervention, notes, before_score, after_score, status, created_at)
           VALUES (?,?,?,?,?, NULL, 'Active', ?)""",
        (
            student_id,
            teacher_id,
            request.form["intervention"],
            request.form.get("notes") or "",
            before,
            datetime.now().strftime("%Y-%m-%d"),
        ),
    )
    conn.commit()
    conn.close()
    flash("Intervention recorded.", "success")
    return redirect(url_for("interventions"))


@app.route("/interventions/<int:iid>/update", methods=["POST"])
@login_required(roles=["admin", "teacher"])
def interventions_update(iid):
    conn = get_db()
    after = request.form.get("after_score")
    status = request.form.get("status") or "Active"
    notes = request.form.get("notes")
    after_val = float(after) if after not in (None, "") else None
    conn.execute(
        """UPDATE interventions SET after_score = ?, status = ?, notes = COALESCE(?, notes),
           updated_at = ? WHERE id = ?""",
        (after_val, status, notes, datetime.now().strftime("%Y-%m-%d"), iid),
    )
    conn.commit()
    conn.close()
    flash("Intervention updated.", "success")
    return redirect(url_for("interventions"))


# ---------- School modules ----------
@app.route("/students")
@login_required(roles=["admin", "teacher"])
def students_list():
    conn = get_db()
    rows = conn.execute(
        """SELECT s.*, c.name AS class_name,
           (SELECT ROUND(AVG(score),1) FROM grades g WHERE g.student_id = s.id) AS avg_grade
           FROM students s JOIN classes c ON c.id = s.class_id ORDER BY s.name"""
    ).fetchall()
    # Attach pulse status
    enriched = []
    for r in rows:
        p = calculate_pulse(r["id"])
        enriched.append({**dict(r), "pulse_status": p["status"], "risk_score": p["risk_score"]})
    conn.close()
    return render_template("shared/students.html", students=enriched)


@app.route("/teachers")
@login_required(roles=["admin"])
def teachers_list():
    conn = get_db()
    rows = conn.execute("SELECT * FROM teachers").fetchall()
    conn.close()
    return render_template("shared/teachers.html", teachers=rows)


@app.route("/classes")
@login_required(roles=["admin", "teacher"])
def classes_list():
    conn = get_db()
    rows = conn.execute(
        """SELECT c.*, COUNT(s.id) AS student_count
           FROM classes c LEFT JOIN students s ON s.class_id = c.id
           GROUP BY c.id ORDER BY c.name"""
    ).fetchall()
    conn.close()
    return render_template("shared/classes.html", classes=rows)


@app.route("/timetable")
@login_required()
def timetable_view():
    conn = get_db()
    class_id = None
    if session["role"] == "student":
        class_id = g.student["class_id"]
    elif session["role"] == "parent":
        child = conn.execute(
            "SELECT * FROM students WHERE parent_user_id = ?", (session["user_id"],)
        ).fetchone()
        class_id = child["class_id"] if child else None
    else:
        class_id = request.args.get("class_id", type=int) or 2

    classes = conn.execute("SELECT * FROM classes ORDER BY name").fetchall()
    rows = conn.execute(
        "SELECT * FROM timetable WHERE class_id = ? ORDER BY day, period",
        (class_id,),
    ).fetchall()
    conn.close()
    return render_template(
        "shared/timetable.html",
        rows=rows,
        classes=classes,
        class_id=class_id,
        today=today_name(),
    )


@app.route("/attendance")
@login_required(roles=["admin", "teacher"])
def attendance_view():
    conn = get_db()
    rows = conn.execute(
        """SELECT a.*, s.name AS student_name, c.name AS class_name
           FROM attendance a
           JOIN students s ON s.id = a.student_id
           JOIN classes c ON c.id = s.class_id
           ORDER BY a.date DESC, s.name LIMIT 80"""
    ).fetchall()
    conn.close()
    return render_template("shared/attendance.html", rows=rows)


@app.route("/grades")
@login_required(roles=["admin", "teacher"])
def grades_view():
    conn = get_db()
    rows = conn.execute(
        """SELECT g.*, s.name AS student_name FROM grades g
           JOIN students s ON s.id = g.student_id
           ORDER BY g.recorded_at DESC"""
    ).fetchall()
    conn.close()
    return render_template("shared/grades.html", rows=rows)


@app.route("/homework")
@login_required()
def homework_view():
    conn = get_db()
    if session["role"] == "student":
        rows = conn.execute(
            "SELECT * FROM homework WHERE class_id = ? ORDER BY due_date",
            (g.student["class_id"],),
        ).fetchall()
    elif session["role"] == "parent":
        child = conn.execute(
            "SELECT * FROM students WHERE parent_user_id = ?", (session["user_id"],)
        ).fetchone()
        rows = (
            conn.execute(
                "SELECT * FROM homework WHERE class_id = ? ORDER BY due_date",
                (child["class_id"],),
            ).fetchall()
            if child
            else []
        )
    else:
        rows = conn.execute(
            """SELECT h.*, c.name AS class_name FROM homework h
               JOIN classes c ON c.id = h.class_id ORDER BY h.due_date"""
        ).fetchall()
    conn.close()
    return render_template("shared/homework.html", rows=rows)


@app.route("/exams")
@login_required()
def exams_view():
    conn = get_db()
    rows = conn.execute(
        """SELECT e.*, c.name AS class_name FROM exams e
           JOIN classes c ON c.id = e.class_id ORDER BY e.exam_date"""
    ).fetchall()
    conn.close()
    return render_template("shared/exams.html", rows=rows)


@app.route("/materials")
@login_required()
def materials_view():
    conn = get_db()
    if session["role"] == "student":
        rows = conn.execute(
            """SELECT * FROM learning_materials
               WHERE class_id = ? OR student_id = ?
               ORDER BY subject, title""",
            (g.student["class_id"], g.student["id"]),
        ).fetchall()
    else:
        rows = conn.execute("SELECT * FROM learning_materials ORDER BY subject, title").fetchall()
    conn.close()
    return render_template("shared/materials.html", rows=rows)


@app.route("/materials/<int:mid>")
@login_required()
def material_detail(mid):
    conn = get_db()
    row = conn.execute("SELECT * FROM learning_materials WHERE id = ?", (mid,)).fetchone()
    conn.close()
    if not row:
        flash("Material not found.", "error")
        return redirect(url_for("materials_view"))
    return render_template("shared/material_detail.html", material=row)


@app.route("/messages")
@login_required()
def messages_view():
    conn = get_db()
    rows = conn.execute(
        """SELECT m.*, u.name AS from_name FROM messages m
           JOIN users u ON u.id = m.from_user_id
           WHERE m.to_user_id = ? ORDER BY m.created_at DESC""",
        (session["user_id"],),
    ).fetchall()
    conn.close()
    return render_template("shared/messages.html", rows=rows)


@app.route("/notifications")
@login_required()
def notifications_view():
    conn = get_db()
    rows = conn.execute(
        "SELECT * FROM notifications WHERE user_id = ? ORDER BY created_at DESC",
        (session["user_id"],),
    ).fetchall()
    conn.close()
    return render_template("shared/notifications.html", rows=rows)


@app.route("/reports")
@login_required(roles=["admin", "teacher"])
def reports_view():
    pulse = get_all_pulse()
    conn = get_db()
    intervention_stats = conn.execute(
        """SELECT status, COUNT(*) AS n FROM interventions GROUP BY status"""
    ).fetchall()
    event_stats = conn.execute(
        """SELECT event_type, COUNT(*) AS n FROM school_events GROUP BY event_type"""
    ).fetchall()
    conn.close()
    return render_template(
        "shared/reports.html",
        pulse=pulse,
        intervention_stats=intervention_stats,
        event_stats=event_stats,
    )


# ---------- Student ----------
@app.route("/student")
@login_required(roles=["student"])
def student_dashboard():
    sid = g.student["id"]
    conn = get_db()
    today = today_name()
    # Demo: show Monday schedule if weekend Friday/Saturday for richer demo
    if today in ("Friday", "Saturday"):
        today = "Monday"
    timetable = conn.execute(
        "SELECT * FROM timetable WHERE class_id = ? AND day = ? ORDER BY period",
        (g.student["class_id"], today),
    ).fetchall()
    homework = conn.execute(
        "SELECT * FROM homework WHERE class_id = ? ORDER BY due_date LIMIT 5",
        (g.student["class_id"],),
    ).fetchall()
    exams = conn.execute(
        "SELECT * FROM exams WHERE class_id = ? ORDER BY exam_date LIMIT 5",
        (g.student["class_id"],),
    ).fetchall()
    plans = get_student_plans(sid)
    tasks = plans[0]["tasks"] if plans else []
    materials = conn.execute(
        """SELECT * FROM learning_materials
           WHERE class_id = ? OR student_id = ? LIMIT 6""",
        (g.student["class_id"], sid),
    ).fetchall()
    notifications = conn.execute(
        "SELECT * FROM notifications WHERE user_id = ? ORDER BY created_at DESC LIMIT 5",
        (session["user_id"],),
    ).fetchall()
    pulse = calculate_pulse(sid)
    gap = exam_gap(sid)
    conn.close()
    return render_template(
        "student/dashboard.html",
        timetable=timetable,
        today=today,
        homework=homework,
        exams=exams,
        recovery_tasks=tasks[:5],
        materials=materials,
        notifications=notifications,
        pulse=pulse,
        gap=gap,
    )


@app.route("/student/recovery")
@login_required(roles=["student"])
def student_recovery():
    plans = get_student_plans(g.student["id"])
    return render_template("student/recovery.html", plans=plans, student=g.student)


@app.route("/student/tools")
@login_required(roles=["student"])
def student_tools():
    conn = get_db()
    notes = conn.execute(
        "SELECT * FROM student_notes WHERE student_id = ? ORDER BY updated_at DESC",
        (g.student["id"],),
    ).fetchall()
    todos = conn.execute(
        "SELECT * FROM student_todos WHERE student_id = ? ORDER BY id",
        (g.student["id"],),
    ).fetchall()
    study = conn.execute(
        "SELECT * FROM study_plans WHERE student_id = ? ORDER BY id",
        (g.student["id"],),
    ).fetchall()
    conn.close()
    return render_template("student/tools.html", notes=notes, todos=todos, study=study)


@app.route("/student/notes", methods=["POST"])
@login_required(roles=["student"])
def student_notes_add():
    conn = get_db()
    conn.execute(
        "INSERT INTO student_notes (student_id, title, content, updated_at) VALUES (?,?,?,?)",
        (
            g.student["id"],
            request.form["title"],
            request.form["content"],
            datetime.now().strftime("%Y-%m-%d"),
        ),
    )
    conn.commit()
    conn.close()
    return redirect(url_for("student_tools"))


@app.route("/student/todos", methods=["POST"])
@login_required(roles=["student"])
def student_todos_add():
    conn = get_db()
    conn.execute(
        "INSERT INTO student_todos (student_id, title, is_done) VALUES (?,?,0)",
        (g.student["id"], request.form["title"]),
    )
    conn.commit()
    conn.close()
    return redirect(url_for("student_tools"))


@app.route("/student/todos/<int:tid>/toggle", methods=["POST"])
@login_required(roles=["student"])
def student_todos_toggle(tid):
    conn = get_db()
    row = conn.execute(
        "SELECT * FROM student_todos WHERE id = ? AND student_id = ?",
        (tid, g.student["id"]),
    ).fetchone()
    if row:
        conn.execute(
            "UPDATE student_todos SET is_done = ? WHERE id = ?",
            (0 if row["is_done"] else 1, tid),
        )
        conn.commit()
    conn.close()
    return redirect(url_for("student_tools"))


@app.route("/offline")
@login_required(roles=["student"])
def offline_hub():
    conn = get_db()
    materials = conn.execute(
        """SELECT * FROM learning_materials
           WHERE class_id = ? OR student_id = ?
           ORDER BY subject""",
        (g.student["class_id"], g.student["id"]),
    ).fetchall()
    plans = get_student_plans(g.student["id"])
    tasks = plans[0]["tasks"] if plans else []
    conn.close()
    return render_template(
        "student/offline.html",
        materials=materials,
        tasks=tasks,
        student_id=g.student["id"],
    )


# ---------- Parent ----------
@app.route("/parent")
@login_required(roles=["parent"])
def parent_dashboard():
    conn = get_db()
    child = conn.execute(
        "SELECT s.*, c.name AS class_name FROM students s JOIN classes c ON c.id = s.class_id WHERE parent_user_id = ?",
        (session["user_id"],),
    ).fetchone()
    if not child:
        conn.close()
        return render_template("parent/dashboard.html", child=None)

    pulse = calculate_pulse(child["id"])
    grades = conn.execute(
        "SELECT * FROM grades WHERE student_id = ?", (child["id"],)
    ).fetchall()
    interventions = conn.execute(
        "SELECT * FROM interventions WHERE student_id = ? ORDER BY created_at DESC",
        (child["id"],),
    ).fetchall()
    plans = get_student_plans(child["id"])
    gap = exam_gap(child["id"])
    notifications = conn.execute(
        "SELECT * FROM notifications WHERE user_id = ? ORDER BY created_at DESC LIMIT 5",
        (session["user_id"],),
    ).fetchall()
    conn.close()
    return render_template(
        "parent/dashboard.html",
        child=child,
        pulse=pulse,
        grades=grades,
        interventions=interventions,
        plans=plans,
        gap=gap,
        notifications=notifications,
    )


# ---------- API for offline sync ----------
@app.route("/api/materials")
@login_required(roles=["student"])
def api_materials():
    conn = get_db()
    rows = conn.execute(
        """SELECT * FROM learning_materials
           WHERE class_id = ? OR student_id = ?""",
        (g.student["class_id"], g.student["id"]),
    ).fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])


@app.route("/api/recovery-tasks")
@login_required(roles=["student"])
def api_recovery_tasks():
    plans = get_student_plans(g.student["id"])
    tasks = plans[0]["tasks"] if plans else []
    return jsonify(tasks)


@app.route("/api/sync", methods=["POST"])
@login_required(roles=["student"])
def api_sync():
    data = request.get_json(force=True, silent=True) or {}
    progress_items = data.get("progress", [])
    conn = get_db()
    synced = 0
    for item in progress_items:
        task_id = item.get("task_id")
        status = item.get("status", "Completed")
        progress = int(item.get("progress", 100))
        if task_id:
            # Ensure task belongs to this student
            row = conn.execute(
                """SELECT rt.id FROM recovery_tasks rt
                   JOIN recovery_plans rp ON rp.id = rt.plan_id
                   WHERE rt.id = ? AND rp.student_id = ?""",
                (task_id, g.student["id"]),
            ).fetchone()
            if row:
                conn.execute(
                    "UPDATE recovery_tasks SET status = ?, progress = ? WHERE id = ?",
                    (status, progress, task_id),
                )
                synced += 1
        conn.execute(
            """INSERT INTO offline_sync (student_id, task_id, payload, synced_at)
               VALUES (?,?,?,?)""",
            (
                g.student["id"],
                task_id,
                json.dumps(item),
                datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            ),
        )
    conn.commit()
    conn.close()
    return jsonify(
        {
            "ok": True,
            "synced": synced,
            "synced_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        }
    )


@app.route("/api/ping")
def api_ping():
    """Lightweight reachability check. Do not use navigator.onLine for the badge."""
    return jsonify({"ok": True, "online": True})


@app.route("/api/me")
@login_required()
def api_me():
    return jsonify(
        {
            "id": session["user_id"],
            "role": session["role"],
            "name": session["name"],
            "student_id": g.student["id"] if g.student else None,
        }
    )


# Service worker must be served from root scope
@app.route("/sw.js")
def service_worker():
    response = app.send_static_file("js/sw.js")
    response.headers["Content-Type"] = "application/javascript"
    response.headers["Service-Worker-Allowed"] = "/"
    response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
    return response


@app.after_request
def disable_html_cache(response):
    if response.content_type and "text/html" in response.content_type:
        response.headers["Cache-Control"] = "no-store"
    return response


@app.context_processor
def inject_globals():
    return {
        "app_name": "ACADEX",
        "tagline": "Detect. Support. Recover.",
        "current_role": session.get("role"),
        "current_name": session.get("name"),
    }


def bootstrap():
    global _db_ready
    init_db()
    conn = get_db()
    count = conn.execute("SELECT COUNT(*) AS n FROM users").fetchone()["n"]
    conn.close()
    if count == 0:
        seed()
    _db_ready = True


if __name__ == "__main__":
    bootstrap()
    app.run(debug=True, port=5000, use_reloader=False)
