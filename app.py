"""Acadex — Detect. Support. Recover."""
from datetime import datetime
from functools import wraps
import json
import threading
import csv
import io

from flask import (
    Flask,
    Response,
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
from equity import (
    calculate_priority_score,
    detect_shortages,
    disparity_comparison,
    equity_dashboard_stats,
    generate_recommendations,
    get_active_weights,
    get_priority_ranking,
    get_school,
    list_allocations,
    list_recommendations,
    list_schools,
    list_shortages,
    list_subsidies,
    recompute_all_scores,
)
from demand import (
    demand_summary,
    forecast_all_regions,
    forecast_region,
    list_demographic_inputs,
    list_enrolment_history,
    refresh_all_projections,
)
from student_intel import school_pulse_summary, pulse_status_distribution

app = Flask(__name__)
app.secret_key = "acadex-demo-secret-key-change-in-production"
# Session cookie must survive the preview gateway (HTTPS, different host).
# Without these, the browser drops the cookie and /home bounces back to /login.
app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="None",
    SESSION_COOKIE_SECURE=True,
    SESSION_COOKIE_PATH="/",
    SESSION_COOKIE_DOMAIN=None,
)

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


# Institutional roles that can access the new equity / demand modules.
# Existing roles (admin/teacher/student/parent) are preserved exactly.
INSTITUTIONAL_ROLES = ["admin", "authority", "ngo", "school_admin"]
EQUITY_ROLES = INSTITUTIONAL_ROLES
DEMAND_ROLES = INSTITUTIONAL_ROLES


def audit(action, entity=None, entity_id=None, detail=None):
    """Write an administrative action to the audit log."""
    conn = get_db()
    conn.execute(
        """INSERT INTO audit_log (actor, role, action, entity, entity_id, detail, created_at)
           VALUES (?,?,?,?,?,?,?)""",
        (session.get("name"), session.get("role"), action, entity, entity_id,
         detail, datetime.now().strftime("%Y-%m-%d %H:%M:%S")),
    )
    conn.commit()
    conn.close()


def _csv_response(rows: list[dict], filename: str) -> Response:
    """Render a list of dicts as a downloadable CSV."""
    out = io.StringIO()
    if rows:
        writer = csv.DictWriter(out, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        for r in rows:
            writer.writerow(r)
    return Response(
        out.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )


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
    return render_template("login.html")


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
    if role == "authority":
        return redirect(url_for("authority_dashboard"))
    if role == "ngo":
        return redirect(url_for("ngo_dashboard"))
    if role == "school_admin":
        return redirect(url_for("school_admin_dashboard"))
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
        # Expose Python builtins to Jinja templates for chart math
        "min": min,
        "max": max,
        "round": round,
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


# ============================================================
# ACADEX PLATFORM EXPANSION
# System 2 (Demand), System 3 (Equity), System 4 (Access),
# unified dashboards, and reporting. All routes are NEW;
# existing routes above are unchanged.
# ============================================================

# ---------- Unified dashboards ----------

@app.route("/dashboard")
@login_required()
def unified_dashboard():
    """Single overview that brings the four systems together."""
    stats = equity_dashboard_stats()
    demand = demand_summary()
    pulse_summary = school_pulse_summary()
    # Top priority schools (5)
    ranking = get_priority_ranking()[:5]
    # Recent shortages
    recent_shortages = list_shortages()[:6]
    conn = get_db()
    subsidy_total = conn.execute(
        "SELECT COALESCE(SUM(amount),0) AS n FROM subsidies WHERE approval_status IN ('Approved','Released')"
    ).fetchone()["n"]
    active_subsidies = conn.execute(
        "SELECT COUNT(*) AS n FROM subsidies WHERE approval_status IN ('Approved','Released','Proposed')"
    ).fetchone()["n"]
    multi_count = conn.execute("SELECT COUNT(*) AS n FROM multilingual_materials").fetchone()["n"]
    tdev_count = conn.execute("SELECT COUNT(*) AS n FROM teacher_dev_resources").fetchone()["n"]
    conn.close()
    return render_template(
        "platform/dashboard.html",
        stats=stats, demand=demand, pulse_summary=pulse_summary,
        ranking=ranking, recent_shortages=recent_shortages,
        subsidy_total=subsidy_total, active_subsidies=active_subsidies,
        multi_count=multi_count, tdev_count=tdev_count,
    )


@app.route("/authority")
@login_required(roles=["authority", "admin"])
def authority_dashboard():
    """Education Authority landing — regional equity + demand focus."""
    stats = equity_dashboard_stats()
    demand = demand_summary()
    ranking = get_priority_ranking()[:10]
    forecasts = forecast_all_regions(5)
    return render_template(
        "platform/authority_dashboard.html",
        stats=stats, demand=demand, ranking=ranking, forecasts=forecasts,
    )


@app.route("/ngo")
@login_required(roles=["ngo", "admin"])
def ngo_dashboard():
    """NGO / development org landing — beneficiary schools + subsidies."""
    subsidies = list_subsidies()
    conn = get_db()
    beneficiary_schools = conn.execute(
        """SELECT s.id, s.name, s.district, s.region, sa.reason,
                  es.priority_score, es.category
           FROM subsidised_access sa
           JOIN schools s ON s.id = sa.school_id
           LEFT JOIN equity_scores es ON es.school_id = s.id
           WHERE sa.eligible = 1 ORDER BY es.priority_score DESC"""
    ).fetchall()
    conn.close()
    total_disbursed = sum(s["amount"] for s in subsidies if s["approval_status"] in ("Approved", "Released"))
    return render_template(
        "platform/ngo_dashboard.html",
        subsidies=subsidies, beneficiary_schools=[dict(r) for r in beneficiary_schools],
        total_disbursed=total_disbursed,
    )


@app.route("/school-admin")
@login_required(roles=["school_admin", "admin"])
def school_admin_dashboard():
    """School administrator landing — own school profile + requests."""
    schools = list_schools()
    return render_template(
        "platform/school_admin_dashboard.html",
        schools=schools,
    )


# ---------- SYSTEM 3: Education Equity & Resource Allocation ----------

@app.route("/equity")
@login_required(roles=EQUITY_ROLES)
def equity_dashboard():
    """Module 3.1 — Central equity dashboard."""
    stats = equity_dashboard_stats()
    ranking = get_priority_ranking()
    return render_template(
        "equity/dashboard.html",
        stats=stats, ranking=ranking,
    )


@app.route("/equity/schools")
@login_required(roles=EQUITY_ROLES)
def equity_schools():
    """School directory with filters."""
    region = request.args.get("region") or None
    school_type = request.args.get("school_type") or None
    schools = list_schools(region=region, school_type=school_type)
    # Attach priority scores
    conn = get_db()
    score_map = {r["school_id"]: r for r in conn.execute(
        "SELECT school_id, priority_score, category FROM equity_scores"
    ).fetchall()}
    conn.close()
    for s in schools:
        sc = score_map.get(s["id"])
        s = dict(s)
        s["priority_score"] = sc["priority_score"] if sc else None
        s["category"] = sc["category"] if sc else None
    return render_template(
        "equity/schools.html",
        schools=[dict(s) for s in schools],
        region=region, school_type=school_type,
    )


@app.route("/equity/school/<int:school_id>")
@login_required(roles=EQUITY_ROLES)
def equity_school_profile(school_id):
    """Module 3.2 — School equity profile."""
    school = get_school(school_id)
    if not school:
        flash("School not found.", "error")
        return redirect(url_for("equity_schools"))
    # Recompute score fresh so the profile always reflects current data
    score = calculate_priority_score(school_id)
    conn = get_db()
    capacity = conn.execute(
        "SELECT * FROM school_capacity WHERE school_id = ?", (school_id,)
    ).fetchone()
    shortages = conn.execute(
        """SELECT * FROM resource_shortages WHERE school_id = ? ORDER BY
           CASE severity WHEN 'Critical' THEN 0 WHEN 'High' THEN 1
           WHEN 'Moderate' THEN 2 ELSE 3 END""",
        (school_id,),
    ).fetchall()
    recommendations = conn.execute(
        """SELECT * FROM resource_recommendations WHERE school_id = ?
           ORDER BY created_at DESC""",
        (school_id,),
    ).fetchall()
    subsidies = conn.execute(
        "SELECT * FROM subsidies WHERE school_id = ? ORDER BY allocation_date DESC",
        (school_id,),
    ).fetchall()
    allocations = conn.execute(
        """SELECT * FROM allocations WHERE school_id = ? ORDER BY created_at DESC""",
        (school_id,),
    ).fetchall()
    history = conn.execute(
        """SELECT * FROM enrolment_history WHERE school_id = ?
           ORDER BY year, grade""",
        (school_id,),
    ).fetchall()
    eq_history = conn.execute(
        """SELECT * FROM school_equity_history WHERE school_id = ?
           ORDER BY recorded_at DESC LIMIT 12""",
        (school_id,),
    ).fetchall()
    conn.close()
    return render_template(
        "equity/school_profile.html",
        school=school, score=score, capacity=capacity,
        shortages=[dict(r) for r in shortages],
        recommendations=[dict(r) for r in recommendations],
        subsidies=[dict(r) for r in subsidies],
        allocations=[dict(r) for r in allocations],
        history=[dict(r) for r in history],
        eq_history=[dict(r) for r in eq_history],
    )


@app.route("/equity/school/<int:school_id>/update", methods=["POST"])
@login_required(roles=["admin", "authority", "school_admin"])
def equity_school_update(school_id):
    """Update school resource inventory (Module 3.2 — maintain historical records)."""
    conn = get_db()
    # Snapshot current to history before update
    cur = conn.execute("SELECT * FROM school_resources WHERE school_id = ?", (school_id,)).fetchone()
    if cur:
        conn.execute(
            """INSERT INTO school_equity_history
               (school_id, total_students, total_teachers, total_classrooms,
                classroom_capacity, recorded_at, source)
               VALUES (?,?,?,?,?,?,?)""",
            (school_id, cur["total_students"], cur["total_teachers"],
             cur["total_classrooms"], cur["classroom_capacity"],
             datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "admin"),
        )
    def _num(name, default=None):
        v = request.form.get(name)
        return float(v) if v not in (None, "") else default
    def _int(name, default=None):
        v = request.form.get(name)
        return int(float(v)) if v not in (None, "") else default
    total_students = _int("total_students")
    total_teachers = _int("total_teachers")
    qualified_teachers = _int("qualified_teachers")
    total_classrooms = _int("total_classrooms")
    classroom_capacity = _int("classroom_capacity")
    textbooks = _int("textbooks_available")
    devices = _int("digital_devices")
    has_internet = 1 if request.form.get("has_internet") else 0
    has_electricity = 1 if request.form.get("has_electricity") else 0
    has_disability = 1 if request.form.get("has_disability_access") else 0
    has_multi = 1 if request.form.get("has_multilingual_resources") else 0
    material_score = _int("learning_material_score")
    infra_score = _int("infrastructure_score")
    tuition = _num("avg_tuition_fee")
    aid = _num("financial_aid_pct")
    barrier = 1 if request.form.get("financial_barrier_flag") else 0
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    today = datetime.now().strftime("%Y-%m-%d")
    conn.execute(
        """INSERT INTO school_resources
           (school_id, total_students, total_teachers, qualified_teachers,
            total_classrooms, classroom_capacity, textbooks_available,
            digital_devices, has_internet, has_electricity, has_disability_access,
            has_multilingual_resources, learning_material_score, infrastructure_score,
            avg_tuition_fee, financial_aid_pct, financial_barrier_flag, recorded_at)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
           ON CONFLICT(school_id) DO UPDATE SET
             total_students=excluded.total_students,
             total_teachers=excluded.total_teachers,
             qualified_teachers=excluded.qualified_teachers,
             total_classrooms=excluded.total_classrooms,
             classroom_capacity=excluded.classroom_capacity,
             textbooks_available=excluded.textbooks_available,
             digital_devices=excluded.digital_devices,
             has_internet=excluded.has_internet,
             has_electricity=excluded.has_electricity,
             has_disability_access=excluded.has_disability_access,
             has_multilingual_resources=excluded.has_multilingual_resources,
             learning_material_score=excluded.learning_material_score,
             infrastructure_score=excluded.infrastructure_score,
             avg_tuition_fee=excluded.avg_tuition_fee,
             financial_aid_pct=excluded.financial_aid_pct,
             financial_barrier_flag=excluded.financial_barrier_flag,
             recorded_at=excluded.recorded_at""",
        (school_id, total_students, total_teachers, qualified_teachers,
         total_classrooms, classroom_capacity, textbooks, devices,
         has_internet, has_electricity, has_disability, has_multi,
         material_score, infra_score, tuition, aid, barrier, today),
    )
    # Update capacity too
    max_students = _int("max_students")
    max_classrooms = _int("max_classrooms")
    max_teachers = _int("max_teachers")
    conn.execute(
        """INSERT INTO school_capacity (school_id, max_students, max_classrooms, max_teachers, updated_at)
           VALUES (?,?,?,?,?)
           ON CONFLICT(school_id) DO UPDATE SET
             max_students=excluded.max_students,
             max_classrooms=excluded.max_classrooms,
             max_teachers=excluded.max_teachers,
             updated_at=excluded.updated_at""",
        (school_id, max_students, max_classrooms, max_teachers, now),
    )
    conn.execute("UPDATE schools SET updated_at=? WHERE id=?", (now, school_id))
    conn.commit()
    conn.close()
    audit("UPDATE_SCHOOL_RESOURCES", "school", school_id,
          f"Updated resource inventory for school {school_id}")
    flash("School resource inventory updated. A historical snapshot was saved.", "success")
    return redirect(url_for("equity_school_profile", school_id=school_id))


@app.route("/equity/disparity")
@login_required(roles=EQUITY_ROLES)
def equity_disparity():
    """Module 3.3 — Educational disparity analysis."""
    ids_raw = request.args.get("ids", "")
    school_ids = [int(x) for x in ids_raw.split(",") if x.strip().isdigit()] if ids_raw else []
    region = request.args.get("region") or None
    schools_all = list_schools(region=region)
    comparison = disparity_comparison(school_ids) if school_ids else None
    return render_template(
        "equity/disparity.html",
        schools_all=schools_all, school_ids=school_ids,
        region=region, comparison=comparison,
    )


@app.route("/equity/shortages")
@login_required(roles=EQUITY_ROLES)
def equity_shortages():
    """Module 3.4 — Resource shortage detection."""
    # Refresh shortages from latest data
    detect_shortages()
    region = request.args.get("region") or None
    shortage_type = request.args.get("shortage_type") or None
    severity = request.args.get("severity") or None
    status = request.args.get("status") or None
    shortages = list_shortages(region=region, shortage_type=shortage_type,
                               severity=severity, status=status)
    conn = get_db()
    regions = [r["region"] for r in conn.execute(
        "SELECT DISTINCT region FROM schools ORDER BY region").fetchall()]
    shortage_types = [r["shortage_type"] for r in conn.execute(
        "SELECT DISTINCT shortage_type FROM resource_shortages ORDER BY shortage_type").fetchall()]
    conn.close()
    return render_template(
        "equity/shortages.html", shortages=shortages, regions=regions,
        shortage_types=shortage_types, filters={
            "region": region, "shortage_type": shortage_type,
            "severity": severity, "status": status,
        },
    )


@app.route("/equity/shortage/<int:sid>/status", methods=["POST"])
@login_required(roles=["admin", "authority"])
def equity_shortage_status(sid):
    conn = get_db()
    status = request.form.get("status", "Identified")
    notes = request.form.get("notes")
    conn.execute(
        "UPDATE resource_shortages SET status=?, notes=COALESCE(?, notes) WHERE id=?",
        (status, notes, sid),
    )
    conn.commit()
    conn.close()
    audit("UPDATE_SHORTAGE", "resource_shortage", sid, f"Status -> {status}")
    flash("Shortage status updated.", "success")
    return redirect(url_for("equity_shortages"))


@app.route("/equity/priority")
@login_required(roles=EQUITY_ROLES)
def equity_priority():
    """Module 3.5 — Equity Priority Index."""
    # Recompute all scores fresh
    recompute_all_scores()
    ranking = get_priority_ranking()
    conn = get_db()
    weights = get_active_weights(conn)
    weight_sets = conn.execute("SELECT * FROM equity_weights ORDER BY is_active DESC, id").fetchall()
    conn.close()
    return render_template(
        "equity/priority.html", ranking=ranking, weights=weights,
        weight_sets=[dict(r) for r in weight_sets],
    )


@app.route("/equity/priority/weights", methods=["POST"])
@login_required(roles=["admin"])
def equity_priority_weights():
    """Admin can reconfigure scoring weights."""
    conn = get_db()
    name = request.form.get("name") or "Custom"
    def _w(key):
        v = request.form.get(key)
        return float(v) if v not in (None, "") else 0.0
    w = {k: _w(k) for k in [
        "w_teacher_ratio", "w_classroom", "w_financial", "w_materials",
        "w_digital", "w_infrastructure", "w_retention", "w_future_demand"]}
    total = sum(w.values())
    if total <= 0:
        flash("Weights must sum to more than 0.", "error")
        return redirect(url_for("equity_priority"))
    # Deactivate previous
    conn.execute("UPDATE equity_weights SET is_active=0")
    conn.execute(
        """INSERT INTO equity_weights
           (name, w_teacher_ratio, w_classroom, w_financial, w_materials,
            w_digital, w_infrastructure, w_retention, w_future_demand,
            is_active, updated_at, updated_by)
           VALUES (?,?,?,?,?,?,?,?,?,1,?,?)""",
        (name, w["w_teacher_ratio"], w["w_classroom"], w["w_financial"],
         w["w_materials"], w["w_digital"], w["w_infrastructure"],
         w["w_retention"], w["w_future_demand"],
         datetime.now().strftime("%Y-%m-%d %H:%M:%S"), session.get("name")),
    )
    conn.commit()
    conn.close()
    audit("UPDATE_WEIGHTS", "equity_weights", None,
          f"New active weight set '{name}' sum={total:.2f}")
    flash(f"Weight set '{name}' activated (sum {total:.2f}). Scores will use the new weights.", "success")
    return redirect(url_for("equity_priority"))


@app.route("/equity/recommendations")
@login_required(roles=EQUITY_ROLES)
def equity_recommendations():
    """Module 3.6 — Resource allocation recommendations."""
    school_id = request.args.get("school_id", type=int)
    status = request.args.get("status") or None
    recs = list_recommendations(school_id=school_id, status=status)
    conn = get_db()
    schools = conn.execute("SELECT id, name FROM schools ORDER BY name").fetchall()
    conn.close()
    return render_template(
        "equity/recommendations.html", recs=recs, schools=schools,
        school_id=school_id, status=status,
    )


@app.route("/equity/recommendations/generate/<int:school_id>", methods=["POST"])
@login_required(roles=["admin", "authority"])
def equity_recommendations_generate(school_id):
    created = generate_recommendations(school_id)
    audit("GENERATE_RECOMMENDATIONS", "school", school_id,
          f"Generated {len(created)} recommendations")
    flash(f"{len(created)} new recommendation(s) generated for this school.", "success")
    return redirect(url_for("equity_school_profile", school_id=school_id))


@app.route("/equity/recommendation/<int:rid>/status", methods=["POST"])
@login_required(roles=["admin", "authority", "ngo"])
def equity_recommendation_status(rid):
    conn = get_db()
    status = request.form.get("status", "Proposed")
    conn.execute(
        """UPDATE resource_recommendations SET status=?, reviewed_by=?, reviewed_at=?
           WHERE id=?""",
        (status, session.get("name"),
         datetime.now().strftime("%Y-%m-%d %H:%M:%S"), rid),
    )
    conn.commit()
    conn.close()
    audit("UPDATE_RECOMMENDATION", "resource_recommendation", rid, f"Status -> {status}")
    flash("Recommendation status updated.", "success")
    return redirect(url_for("equity_recommendations"))


@app.route("/equity/subsidies")
@login_required(roles=EQUITY_ROLES)
def equity_subsidies():
    """Module 3.7 — Subsidy management."""
    school_id = request.args.get("school_id", type=int)
    status = request.args.get("status") or None
    subsidies = list_subsidies(school_id=school_id, status=status)
    conn = get_db()
    schools = conn.execute("SELECT id, name FROM schools ORDER BY name").fetchall()
    purposes = ["teacher", "materials", "devices", "classroom", "offline",
                "student_aid", "accessibility", "infrastructure"]
    sources = ["Government", "NGO", "Donor", "CSR"]
    conn.close()
    return render_template(
        "equity/subsidies.html", subsidies=subsidies, schools=schools,
        purposes=purposes, sources=sources, school_id=school_id, status=status,
    )


@app.route("/equity/subsidies/create", methods=["POST"])
@login_required(roles=["admin", "authority", "ngo"])
def equity_subsidies_create():
    conn = get_db()
    school_id = int(request.form["school_id"])
    amount = float(request.form["amount"])
    conn.execute(
        """INSERT INTO subsidies
           (school_id, programme_name, funding_source, amount, currency,
            allocation_date, intended_purpose, approval_status,
            distribution_status, progress_note, remaining_need, created_at, created_by)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (school_id, request.form["programme_name"], request.form["funding_source"],
         amount, request.form.get("currency") or "BDT",
         request.form.get("allocation_date") or datetime.now().strftime("%Y-%m-%d"),
         request.form.get("intended_purpose"), request.form.get("approval_status", "Proposed"),
         request.form.get("distribution_status", "Pending"),
         request.form.get("progress_note"), amount,
         datetime.now().strftime("%Y-%m-%d %H:%M:%S"), session.get("name")),
    )
    conn.commit()
    conn.close()
    audit("CREATE_SUBSIDY", "subsidy", None,
          f"School {school_id} amount {amount}")
    flash("Subsidy record created.", "success")
    return redirect(url_for("equity_subsidies"))


@app.route("/equity/subsidy/<int:sid>/status", methods=["POST"])
@login_required(roles=["admin", "authority", "ngo"])
def equity_subsidy_status(sid):
    conn = get_db()
    approval = request.form.get("approval_status")
    distribution = request.form.get("distribution_status")
    progress = request.form.get("progress_note")
    remaining = request.form.get("remaining_need")
    conn.execute(
        """UPDATE subsidies SET approval_status=?, distribution_status=?,
           progress_note=COALESCE(?, progress_note),
           remaining_need=COALESCE(?, remaining_need)
           WHERE id=?""",
        (approval, distribution, progress,
         float(remaining) if remaining not in (None, "") else None, sid),
    )
    conn.commit()
    conn.close()
    audit("UPDATE_SUBSIDY", "subsidy", sid, f"Approval={approval} Distribution={distribution}")
    flash("Subsidy status updated.", "success")
    return redirect(url_for("equity_subsidies"))


@app.route("/equity/allocations")
@login_required(roles=EQUITY_ROLES)
def equity_allocations():
    """Module 3.8 — Resource allocation tracker."""
    school_id = request.args.get("school_id", type=int)
    status = request.args.get("status") or None
    allocations = list_allocations(school_id=school_id, status=status)
    conn = get_db()
    schools = conn.execute("SELECT id, name FROM schools ORDER BY name").fetchall()
    statuses = ["Identified", "Under review", "Approved", "Funded",
                "In progress", "Completed"]
    conn.close()
    return render_template(
        "equity/allocations.html", allocations=allocations, schools=schools,
        statuses=statuses, school_id=school_id, status=status,
    )


@app.route("/equity/allocations/create", methods=["POST"])
@login_required(roles=["admin", "authority", "ngo"])
def equity_allocations_create():
    conn = get_db()
    school_id = int(request.form["school_id"])
    conn.execute(
        """INSERT INTO allocations
           (shortage_id, school_id, resource_type, quantity_required,
            quantity_allocated, funding_source, allocation_date,
            responsible_org, status, documentation, created_at, updated_at)
           VALUES (NULL, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (school_id, request.form["resource_type"],
         int(request.form["quantity_required"]),
         int(request.form.get("quantity_allocated") or 0),
         request.form.get("funding_source"),
         request.form.get("allocation_date"),
         request.form.get("responsible_org"),
         request.form.get("status", "Identified"),
         request.form.get("documentation"),
         datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
         datetime.now().strftime("%Y-%m-%d %H:%M:%S")),
    )
    conn.commit()
    conn.close()
    audit("CREATE_ALLOCATION", "allocation", None, f"School {school_id}")
    flash("Allocation record created.", "success")
    return redirect(url_for("equity_allocations"))


@app.route("/equity/allocation/<int:aid>/status", methods=["POST"])
@login_required(roles=["admin", "authority", "ngo"])
def equity_allocation_status(aid):
    conn = get_db()
    status = request.form.get("status")
    qty = request.form.get("quantity_allocated")
    completion = request.form.get("completion_date")
    conn.execute(
        """UPDATE allocations SET status=?, quantity_allocated=COALESCE(?, quantity_allocated),
           completion_date=COALESCE(?, completion_date), updated_at=? WHERE id=?""",
        (status, int(qty) if qty not in (None, "") else None,
         completion, datetime.now().strftime("%Y-%m-%d %H:%M:%S"), aid),
    )
    conn.commit()
    conn.close()
    audit("UPDATE_ALLOCATION", "allocation", aid, f"Status -> {status}")
    flash("Allocation updated.", "success")
    return redirect(url_for("equity_allocations"))


@app.route("/equity/map")
@login_required(roles=EQUITY_ROLES)
def equity_map():
    """Module 3.9 — Geographical education equity map."""
    region = request.args.get("region") or None
    indicator = request.args.get("indicator") or "priority"
    schools = list_schools(region=region)
    # Attach priority scores
    conn = get_db()
    score_map = {r["school_id"]: r for r in conn.execute(
        "SELECT school_id, priority_score, category FROM equity_scores"
    ).fetchall()}
    shortage_map = {}
    for r in conn.execute(
        """SELECT school_id, COUNT(*) AS n FROM resource_shortages
           WHERE status NOT IN ('Completed') GROUP BY school_id"""
    ).fetchall():
        shortage_map[r["school_id"]] = r["n"]
    regions = [r["region"] for r in conn.execute(
        "SELECT DISTINCT region FROM schools ORDER BY region").fetchall()]
    conn.close()
    schools_out = []
    for s in schools:
        sc = score_map.get(s["id"])
        schools_out.append({
            "id": s["id"], "name": s["name"], "region": s["region"],
            "district": s["district"], "lat": s["latitude"], "lng": s["longitude"],
            "priority_score": sc["priority_score"] if sc else None,
            "category": sc["category"] if sc else None,
            "shortage_count": shortage_map.get(s["id"], 0),
            "total_students": s["total_students"],
        })
    return render_template(
        "equity/map.html", schools=schools_out, regions=regions,
        region=region, indicator=indicator,
    )


@app.route("/equity/reports")
@login_required(roles=EQUITY_ROLES)
def equity_reports():
    """Module 3.10 — Equity report generator."""
    report_type = request.args.get("type", "equity")
    generated = None
    if request.args.get("generate"):
        generated = _build_report(report_type)
    # List past reports
    conn = get_db()
    past = conn.execute(
        "SELECT * FROM generated_reports ORDER BY created_at DESC LIMIT 20"
    ).fetchall()
    conn.close()
    return render_template(
        "equity/reports.html", report_type=report_type,
        generated=generated, past=[dict(r) for r in past],
    )


def _build_report(report_type: str) -> dict:
    """Build a report payload and persist its summary."""
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    title_map = {
        "equity": "Educational Equity Overview",
        "disparity": "Regional Disparity Analysis",
        "shortage": "Resource Shortage Report",
        "subsidy": "Subsidy Allocation Report",
        "demand": "Future Demand Forecast",
        "priority": "Priority School List",
    }
    title = title_map.get(report_type, "Report")
    summary: dict
    if report_type == "equity":
        summary = equity_dashboard_stats()
    elif report_type == "disparity":
        summary = {"regions": [dict(r) for r in get_db().execute(
            """SELECT region, COUNT(*) AS schools FROM schools GROUP BY region"""
        ).fetchall()]}
    elif report_type == "shortage":
        summary = {"shortages": list_shortages()}
    elif report_type == "subsidy":
        summary = {"subsidies": list_subsidies()}
    elif report_type == "demand":
        summary = {"forecasts": forecast_all_regions(5), "demand_summary": demand_summary()}
    elif report_type == "priority":
        summary = {"ranking": get_priority_ranking()}
    else:
        summary = {}
    conn = get_db()
    conn.execute(
        """INSERT INTO generated_reports
           (report_type, title, parameters_json, summary_json, created_at, created_by)
           VALUES (?,?,?,?,?,?)""",
        (report_type, title, json.dumps({"type": report_type}),
         json.dumps(summary, default=str), now, session.get("name")),
    )
    conn.commit()
    conn.close()
    audit("GENERATE_REPORT", "generated_report", None, f"Type={report_type}")
    return {"title": title, "type": report_type, "summary": summary, "created_at": now}


@app.route("/equity/reports/export")
@login_required(roles=EQUITY_ROLES)
def equity_reports_export():
    """Export a report dataset as CSV."""
    report_type = request.args.get("type", "equity")
    if report_type == "shortage":
        rows = list_shortages()
        return _csv_response(rows, "shortages.csv")
    if report_type == "subsidy":
        rows = list_subsidies()
        return _csv_response(rows, "subsidies.csv")
    if report_type == "priority":
        rows = get_priority_ranking()
        return _csv_response(rows, "priority_schools.csv")
    if report_type == "demand":
        forecasts = forecast_all_regions(5)
        rows = []
        for fc in forecasts:
            for p in fc["projections"]:
                rows.append({
                    "region": fc["region"], "year": p["year"],
                    "projected_students": p["projected_students"],
                    "teachers_required": p["projected_teachers_required"],
                    "classrooms_required": p["projected_classrooms_required"],
                    "teacher_gap": p["capacity_gap_teachers"],
                    "classroom_gap": p["capacity_gap_classrooms"],
                })
        return _csv_response(rows, "demand_forecast.csv")
    # default: equity summary as flat rows
    stats = equity_dashboard_stats()
    rows = [{"metric": k, "value": v} for k, v in stats.items()
            if not isinstance(v, (list, dict))]
    return _csv_response(rows, "equity_overview.csv")


@app.route("/equity/schools/import", methods=["POST"])
@login_required(roles=["admin"])
def equity_schools_import():
    """CSV import of school resource data. Columns matched by header."""
    file = request.files.get("csv_file")
    if not file or not file.filename:
        flash("Please choose a CSV file.", "error")
        return redirect(url_for("equity_schools"))
    stream = io.StringIO(file.read().decode("utf-8-sig"), newline=None)
    reader = csv.DictReader(stream)
    conn = get_db()
    imported = 0
    errors = []
    for i, row in enumerate(reader, start=2):
        try:
            name = (row.get("name") or "").strip()
            if not name:
                errors.append(f"Row {i}: missing name")
                continue
            cur = conn.execute(
                """INSERT INTO schools (name, school_type, district, region,
                   latitude, longitude, address, is_active, created_at, updated_at, notes)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
                (name, row.get("school_type") or "Primary",
                 row.get("district") or "Unknown",
                 row.get("region") or "Urban",
                 float(row["latitude"]) if row.get("latitude") else None,
                 float(row["longitude"]) if row.get("longitude") else None,
                 row.get("address"),
                 1, datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                 datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                 row.get("notes") or "CSV import"),
            )
            sid = cur.lastrowid
            conn.execute(
                """INSERT INTO school_resources
                   (school_id, total_students, total_teachers, qualified_teachers,
                    total_classrooms, classroom_capacity, textbooks_available,
                    digital_devices, has_internet, has_electricity,
                    has_disability_access, has_multilingual_resources,
                    learning_material_score, infrastructure_score,
                    avg_tuition_fee, financial_aid_pct, financial_barrier_flag,
                    recorded_at)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (sid,
                 int(row["total_students"]) if row.get("total_students") else None,
                 int(row["total_teachers"]) if row.get("total_teachers") else None,
                 int(row["qualified_teachers"]) if row.get("qualified_teachers") else None,
                 int(row["total_classrooms"]) if row.get("total_classrooms") else None,
                 int(row["classroom_capacity"]) if row.get("classroom_capacity") else None,
                 int(row["textbooks_available"]) if row.get("textbooks_available") else None,
                 int(row["digital_devices"]) if row.get("digital_devices") else None,
                 int(row.get("has_internet", 0) or 0),
                 int(row.get("has_electricity", 0) or 0),
                 int(row.get("has_disability_access", 0) or 0),
                 int(row.get("has_multilingual_resources", 0) or 0),
                 int(row["learning_material_score"]) if row.get("learning_material_score") else None,
                 int(row["infrastructure_score"]) if row.get("infrastructure_score") else None,
                 float(row["avg_tuition_fee"]) if row.get("avg_tuition_fee") else None,
                 float(row["financial_aid_pct"]) if row.get("financial_aid_pct") else None,
                 int(row.get("financial_barrier_flag", 0) or 0),
                 datetime.now().strftime("%Y-%m-%d")),
            )
            imported += 1
        except Exception as e:
            errors.append(f"Row {i}: {e}")
    conn.commit()
    conn.close()
    audit("IMPORT_SCHOOLS", "schools", None, f"Imported {imported} schools")
    msg = f"Imported {imported} school(s)."
    if errors:
        msg += f" {len(errors)} error(s): " + "; ".join(errors[:3])
    flash(msg, "success" if not errors else "error")
    return redirect(url_for("equity_schools"))


# ---------- SYSTEM 2: Education Demand Forecasting ----------

@app.route("/demand")
@login_required(roles=DEMAND_ROLES)
def demand_dashboard():
    """System 2 main dashboard."""
    region = request.args.get("region")
    years = request.args.get("years", default=5, type=int)
    years = max(1, min(years, 15))
    if region:
        forecast = forecast_region(region, years)
    else:
        # Show all-region summary
        forecast = None
    refresh_all_projections(years)
    summary = demand_summary()
    all_forecasts = forecast_all_regions(years)
    return render_template(
        "demand/dashboard.html", forecast=forecast, summary=summary,
        all_forecasts=all_forecasts, region=region, years=years,
    )


@app.route("/demand/data")
@login_required(roles=DEMAND_ROLES)
def demand_data():
    """Demographic + enrolment data management."""
    tab = request.args.get("tab", "demographic")
    region = request.args.get("region")
    demos = list_demographic_inputs(region=region)
    enr = list_enrolment_history()
    conn = get_db()
    regions = [r["region"] for r in conn.execute(
        "SELECT DISTINCT region FROM demographic_inputs ORDER BY region").fetchall()]
    schools = conn.execute("SELECT id, name FROM schools ORDER BY name").fetchall()
    conn.close()
    return render_template(
        "demand/data.html", demos=demos, enr=enr, regions=regions,
        schools=schools, tab=tab, region=region,
    )


@app.route("/demand/demographic/create", methods=["POST"])
@login_required(roles=["admin", "authority"])
def demand_demographic_create():
    conn = get_db()
    region = request.form["region"]
    year = int(request.form["year"])
    conn.execute(
        """INSERT INTO demographic_inputs
           (region, year, school_age_population, birth_rate_per_1000,
            net_migration_rate, progression_rate, dropout_rate, is_actual, notes)
           VALUES (?,?,?,?,?,?,?,1,?)
           ON CONFLICT(region, year) DO UPDATE SET
             school_age_population=excluded.school_age_population,
             birth_rate_per_1000=excluded.birth_rate_per_1000,
             net_migration_rate=excluded.net_migration_rate,
             progression_rate=excluded.progression_rate,
             dropout_rate=excluded.dropout_rate,
             notes=excluded.notes""",
        (region, year,
         int(request.form["school_age_population"]) if request.form.get("school_age_population") else None,
         float(request.form["birth_rate_per_1000"]) if request.form.get("birth_rate_per_1000") else None,
         float(request.form["net_migration_rate"]) if request.form.get("net_migration_rate") else None,
         float(request.form["progression_rate"]) if request.form.get("progression_rate") else None,
         float(request.form["dropout_rate"]) if request.form.get("dropout_rate") else None,
         request.form.get("notes")),
    )
    conn.commit()
    conn.close()
    audit("CREATE_DEMOGRAPHIC", "demographic_inputs", None,
          f"{region} {year}")
    flash("Demographic data saved.", "success")
    return redirect(url_for("demand_data", tab="demographic"))


@app.route("/demand/enrolment/create", methods=["POST"])
@login_required(roles=["admin", "authority", "school_admin"])
def demand_enrolment_create():
    conn = get_db()
    school_id = int(request.form["school_id"])
    year = int(request.form["year"])
    grade = request.form.get("grade") or None
    conn.execute(
        """INSERT INTO enrolment_history
           (school_id, year, grade, enrolled, dropouts, promoted, is_actual)
           VALUES (?,?,?,?,?,?,1)
           ON CONFLICT(school_id, year, grade) DO UPDATE SET
             enrolled=excluded.enrolled, dropouts=excluded.dropouts,
             promoted=excluded.promoted""",
        (school_id, year, grade,
         int(request.form["enrolled"]) if request.form.get("enrolled") else None,
         int(request.form.get("dropouts") or 0),
         int(request.form.get("promoted") or 0)),
    )
    conn.commit()
    conn.close()
    audit("CREATE_ENROLMENT", "enrolment_history", None,
          f"School {school_id} {year}")
    flash("Enrolment record saved.", "success")
    return redirect(url_for("demand_data", tab="enrolment"))


@app.route("/demand/refresh", methods=["POST"])
@login_required(roles=["admin", "authority"])
def demand_refresh():
    forecasts = refresh_all_projections(5)
    audit("REFRESH_PROJECTIONS", "demand_projections", None,
          f"{len(forecasts)} regions")
    flash("Projections refreshed and saved.", "success")
    return redirect(url_for("demand_dashboard"))


# ---------- SYSTEM 4: Affordable Learning Access ----------

@app.route("/access")
@login_required()
def access_hub():
    """System 4 hub — offline learning, multilingual, subsidised, teacher dev."""
    conn = get_db()
    multi = conn.execute(
        "SELECT * FROM multilingual_materials ORDER BY language, subject, title"
    ).fetchall()
    tdev = conn.execute(
        "SELECT * FROM teacher_dev_resources ORDER BY category, title"
    ).fetchall()
    eligible = conn.execute(
        """SELECT s.id, s.name, s.district, sa.reason FROM subsidised_access sa
           JOIN schools s ON s.id = sa.school_id WHERE sa.eligible=1
           ORDER BY s.name"""
    ).fetchall()
    conn.close()
    return render_template(
        "access/hub.html", multi=[dict(r) for r in multi],
        tdev=[dict(r) for r in tdev],
        eligible=[dict(r) for r in eligible],
    )


@app.route("/access/multilingual")
@login_required()
def access_multilingual():
    conn = get_db()
    language = request.args.get("language")
    subject = request.args.get("subject")
    sql = "SELECT * FROM multilingual_materials WHERE 1=1"
    params = []
    if language:
        sql += " AND language=?"; params.append(language)
    if subject:
        sql += " AND subject=?"; params.append(subject)
    sql += " ORDER BY language, subject, title"
    rows = conn.execute(sql, params).fetchall()
    languages = [r["language"] for r in conn.execute(
        "SELECT DISTINCT language FROM multilingual_materials ORDER BY language").fetchall()]
    subjects = [r["subject"] for r in conn.execute(
        "SELECT DISTINCT subject FROM multilingual_materials ORDER BY subject").fetchall()]
    conn.close()
    return render_template(
        "access/multilingual.html", rows=[dict(r) for r in rows],
        languages=languages, subjects=subjects, language=language, subject=subject,
    )


@app.route("/access/multilingual/create", methods=["POST"])
@login_required(roles=["admin", "authority", "ngo", "teacher"])
def access_multilingual_create():
    conn = get_db()
    conn.execute(
        """INSERT INTO multilingual_materials
           (title, subject, language, grade_level, material_type, content,
            is_subsidised, uploaded_by, created_at, tags)
           VALUES (?,?,?,?,?,?,?,?,?,?)""",
        (request.form["title"], request.form["subject"], request.form["language"],
         request.form.get("grade_level"), request.form["material_type"],
         request.form["content"],
         1 if request.form.get("is_subsidised") else 0,
         session.get("name"),
         datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
         request.form.get("tags")),
    )
    conn.commit()
    conn.close()
    audit("CREATE_MATERIAL", "multilingual_materials", None,
          request.form["title"])
    flash("Multilingual resource added.", "success")
    return redirect(url_for("access_multilingual"))


@app.route("/access/multilingual/<int:mid>")
@login_required()
def access_multilingual_detail(mid):
    conn = get_db()
    row = conn.execute("SELECT * FROM multilingual_materials WHERE id=?", (mid,)).fetchone()
    conn.close()
    if not row:
        flash("Resource not found.", "error")
        return redirect(url_for("access_multilingual"))
    return render_template("access/multilingual_detail.html", m=dict(row))


@app.route("/access/teacher-dev")
@login_required(roles=["admin", "authority", "teacher", "school_admin"])
def access_teacher_dev():
    conn = get_db()
    category = request.args.get("category")
    sql = "SELECT * FROM teacher_dev_resources WHERE 1=1"
    params = []
    if category:
        sql += " AND category=?"; params.append(category)
    sql += " ORDER BY category, title"
    rows = conn.execute(sql, params).fetchall()
    categories = [r["category"] for r in conn.execute(
        "SELECT DISTINCT category FROM teacher_dev_resources ORDER BY category").fetchall()]
    conn.close()
    return render_template(
        "access/teacher_dev.html", rows=[dict(r) for r in rows],
        categories=categories, category=category,
    )


@app.route("/access/teacher-dev/create", methods=["POST"])
@login_required(roles=["admin", "authority"])
def access_teacher_dev_create():
    conn = get_db()
    conn.execute(
        """INSERT INTO teacher_dev_resources
           (title, category, description, content, duration_minutes, language,
            created_at, created_by)
           VALUES (?,?,?,?,?,?,?,?)""",
        (request.form["title"], request.form["category"],
         request.form["description"], request.form.get("content"),
         int(request.form["duration_minutes"]) if request.form.get("duration_minutes") else None,
         request.form.get("language") or "Bangla",
         datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
         session.get("name")),
    )
    conn.commit()
    conn.close()
    audit("CREATE_TEACHER_DEV", "teacher_dev_resources", None, request.form["title"])
    flash("Teacher development resource added.", "success")
    return redirect(url_for("access_teacher_dev"))


@app.route("/access/teacher-dev/<int:tid>")
@login_required(roles=["admin", "authority", "teacher", "school_admin"])
def access_teacher_dev_detail(tid):
    conn = get_db()
    row = conn.execute("SELECT * FROM teacher_dev_resources WHERE id=?", (tid,)).fetchone()
    conn.close()
    if not row:
        flash("Resource not found.", "error")
        return redirect(url_for("access_teacher_dev"))
    return render_template("access/teacher_dev_detail.html", r=dict(row))


@app.route("/access/subsidised")
@login_required(roles=["admin", "authority", "ngo"])
def access_subsidised():
    """Manage which schools are eligible for subsidised learning access."""
    conn = get_db()
    rows = conn.execute(
        """SELECT s.id, s.name, s.district, s.region, sa.eligible, sa.reason,
                  sa.enrolled_at, es.priority_score, es.category
           FROM schools s
           LEFT JOIN subsidised_access sa ON sa.school_id = s.id
           LEFT JOIN equity_scores es ON es.school_id = s.id
           ORDER BY s.name"""
    ).fetchall()
    conn.close()
    return render_template("access/subsidised.html", rows=[dict(r) for r in rows])


@app.route("/access/subsidised/<int:school_id>/toggle", methods=["POST"])
@login_required(roles=["admin", "authority", "ngo"])
def access_subsidised_toggle(school_id):
    conn = get_db()
    eligible = 1 if request.form.get("eligible") else 0
    reason = request.form.get("reason") or ""
    existing = conn.execute(
        "SELECT id FROM subsidised_access WHERE school_id=?", (school_id,)
    ).fetchone()
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    if existing:
        conn.execute(
            "UPDATE subsidised_access SET eligible=?, reason=?, enrolled_at=? WHERE school_id=?",
            (eligible, reason, now, school_id),
        )
    else:
        conn.execute(
            "INSERT INTO subsidised_access (school_id, eligible, reason, enrolled_at) VALUES (?,?,?,?)",
            (school_id, eligible, reason, now),
        )
    conn.commit()
    conn.close()
    audit("TOGGLE_SUBSIDISED", "subsidised_access", school_id,
          f"eligible={eligible}")
    flash("Subsidised access updated.", "success")
    return redirect(url_for("access_subsidised"))


# ---------- Audit log (admin) ----------

@app.route("/audit")
@login_required(roles=["admin"])
def audit_log():
    conn = get_db()
    rows = conn.execute(
        "SELECT * FROM audit_log ORDER BY created_at DESC LIMIT 200"
    ).fetchall()
    conn.close()
    return render_template("platform/audit.html", rows=[dict(r) for r in rows])


if __name__ == "__main__":
    bootstrap()
    app.run(host="0.0.0.0", port=3000, debug=True, use_reloader=False)
