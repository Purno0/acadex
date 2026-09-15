"""Seed fictional demo data for Acadex demo flow."""
from database import get_db, init_db


def seed():
    init_db()
    conn = get_db()
    c = conn.cursor()

    # Clear existing data for clean demo seed
    tables = [
        "offline_sync", "study_plans", "student_todos", "student_notes",
        "school_alerts", "notifications", "messages", "homework",
        "learning_materials", "recovery_tasks", "recovery_plans",
        "missed_lessons", "school_events", "interventions", "concepts",
        "exam_results", "exams", "assignments", "grades", "attendance",
        "timetable", "students", "teachers", "classes", "users",
    ]
    for t in tables:
        c.execute(f"DELETE FROM {t}")

    # Users: admin, teacher, student (Aarav - demo lead), parent, extra students/teachers
    users = [
        (1, "admin", "admin123", "admin", "Priya Sharma"),
        (2, "teacher", "teacher123", "teacher", "Ms. Rahman"),
        (3, "student", "student123", "student", "Aarav Khan"),
        (4, "parent", "parent123", "parent", "Mr. Khan"),
        (5, "teacher2", "teacher123", "teacher", "Mr. Das"),
        (6, "student2", "student123", "student", "Maya Begum"),
        (7, "student3", "student123", "student", "Rohan Ali"),
        (8, "student4", "student123", "student", "Sara Ahmed"),
        (9, "student5", "student123", "student", "Imran Hossain"),
        (10, "student6", "student123", "student", "Nadia Islam"),
    ]
    c.executemany(
        "INSERT INTO users (id, username, password, role, name) VALUES (?,?,?,?,?)",
        users,
    )

    classes = [
        (1, "8A", "8"),
        (2, "8B", "8"),
        (3, "9A", "9"),
    ]
    c.executemany("INSERT INTO classes (id, name, grade) VALUES (?,?,?)", classes)

    teachers = [
        (1, 2, "Ms. Rahman", "Mathematics"),
        (2, 5, "Mr. Das", "Science"),
    ]
    c.executemany(
        "INSERT INTO teachers (id, user_id, name, subject) VALUES (?,?,?,?)",
        teachers,
    )

    # Aarav (id=1) is the demo student in 8B who falls behind then recovers
    students = [
        (1, 3, 2, "Aarav Khan", 4),
        (2, 6, 2, "Maya Begum", None),
        (3, 7, 2, "Rohan Ali", None),
        (4, 8, 1, "Sara Ahmed", None),
        (5, 9, 1, "Imran Hossain", None),
        (6, 10, 3, "Nadia Islam", None),
    ]
    c.executemany(
        "INSERT INTO students (id, user_id, class_id, name, parent_user_id) VALUES (?,?,?,?,?)",
        students,
    )

    # Attendance — Aarav declining recently
    attendance = []
    # Earlier good attendance for Aarav
    for d in ["2026-08-01", "2026-08-04", "2026-08-05", "2026-08-06", "2026-08-07", "2026-08-08"]:
        attendance.append((1, d, "Present", "Mathematics"))
    # Recent decline for Aarav
    for d, st in [
        ("2026-08-25", "Absent"),
        ("2026-08-26", "Absent"),
        ("2026-08-27", "Present"),
        ("2026-08-28", "Absent"),
        ("2026-09-01", "Late"),
        ("2026-09-02", "Present"),
        ("2026-09-03", "Absent"),
        ("2026-09-04", "Present"),
        ("2026-09-08", "Absent"),
        ("2026-09-09", "Present"),
        ("2026-09-10", "Present"),
        ("2026-09-11", "Absent"),
    ]:
        attendance.append((1, d, st, "Mathematics"))

    # Other students mostly present
    for sid in [2, 3, 4, 5, 6]:
        for d in ["2026-09-08", "2026-09-09", "2026-09-10", "2026-09-11", "2026-09-14"]:
            attendance.append((sid, d, "Present" if sid != 3 or d != "2026-09-11" else "Absent", None))

    c.executemany(
        "INSERT INTO attendance (student_id, date, status, subject) VALUES (?,?,?,?)",
        attendance,
    )

    # Grades — Aarav Math decline 72 → 48 (core demo)
    grades = [
        (1, "Mathematics", 48, 72, "2026-09-05", "Recent assessment drop"),
        (1, "English", 74, 78, "2026-09-04", None),
        (1, "Physics", 61, 70, "2026-09-03", None),
        (1, "Bangla", 80, 82, "2026-09-02", None),
        (2, "Mathematics", 85, 84, "2026-09-05", None),
        (2, "English", 88, 86, "2026-09-04", None),
        (3, "Mathematics", 55, 62, "2026-09-05", None),
        (3, "English", 60, 65, "2026-09-04", None),
        (4, "Mathematics", 91, 90, "2026-09-05", None),
        (5, "Mathematics", 68, 70, "2026-09-05", None),
        (6, "Mathematics", 77, 75, "2026-09-05", None),
    ]
    c.executemany(
        "INSERT INTO grades (student_id, subject, score, previous_score, recorded_at, note) VALUES (?,?,?,?,?,?)",
        grades,
    )

    # Assignments — Aarav has 3 missing
    assignments = [
        (1, "Linear Equations Worksheet", "Mathematics", "2026-09-08", "Missing"),
        (1, "Algebra Practice Set B", "Mathematics", "2026-09-10", "Missing"),
        (1, "Word Problems Review", "Mathematics", "2026-09-12", "Missing"),
        (1, "Poetry Analysis", "English", "2026-09-15", "Pending"),
        (1, "Forces Lab Report", "Physics", "2026-09-16", "Pending"),
        (2, "Linear Equations Worksheet", "Mathematics", "2026-09-08", "Submitted"),
        (2, "Algebra Practice Set B", "Mathematics", "2026-09-10", "Submitted"),
        (3, "Linear Equations Worksheet", "Mathematics", "2026-09-08", "Missing"),
        (3, "Poetry Analysis", "English", "2026-09-15", "Pending"),
        (4, "Linear Equations Worksheet", "Mathematics", "2026-09-08", "Submitted"),
        (5, "Algebra Practice Set B", "Mathematics", "2026-09-10", "Pending"),
        (6, "Linear Equations Worksheet", "Mathematics", "2026-09-08", "Submitted"),
    ]
    c.executemany(
        "INSERT INTO assignments (student_id, title, subject, due_date, status) VALUES (?,?,?,?,?)",
        assignments,
    )

    # Exams
    exams = [
        (1, "Math Mid-Term", "Mathematics", 2, "2026-09-01"),
        (2, "Physics Unit Test", "Physics", 2, "2026-09-18"),
        (3, "English Quiz", "English", 2, "2026-09-20"),
        (4, "Math Chapter Test", "Mathematics", 1, "2026-09-19"),
    ]
    c.executemany(
        "INSERT INTO exams (id, title, subject, class_id, exam_date) VALUES (?,?,?,?,?)",
        exams,
    )

    exam_results = [
        (1, 1, 1, 48),
        (2, 1, 2, 86),
        (3, 1, 3, 58),
    ]
    c.executemany(
        "INSERT INTO exam_results (id, exam_id, student_id, score) VALUES (?,?,?,?)",
        exam_results,
    )

    # Concepts / ExamGap for Aarav — Linear Equations weak
    concepts = [
        (1, 1, "Mathematics", "Linear Equations", 42, 1, 3),
        (2, 1, "Mathematics", "Fractions", 81, 1, 1),
        (3, 1, "Mathematics", "Graphs", 68, 1, 1),
        (4, 1, "Physics", "Forces", 55, None, 2),
        (5, 3, "Mathematics", "Linear Equations", 51, 1, 2),
        (6, 2, "Mathematics", "Linear Equations", 88, 1, 1),
    ]
    c.executemany(
        "INSERT INTO concepts (id, student_id, subject, concept_name, score, exam_id, difficulty_count) VALUES (?,?,?,?,?,?,?)",
        concepts,
    )

    # Intervention for Aarav (started after Pulse flag — before score 48, will update after)
    interventions = [
        (
            1, 1, 1,
            "Targeted Math Practice",
            "Focus on Linear Equations with daily practice and teacher review.",
            48, None, "Active", "2026-09-06", None,
        ),
        (
            2, 3, 1,
            "Homework Check-ins",
            "Weekly check on missing work.",
            55, 60, "Improving", "2026-08-20", "2026-09-01",
        ),
    ]
    c.executemany(
        """INSERT INTO interventions
           (id, student_id, teacher_id, intervention, notes, before_score, after_score, status, created_at, updated_at)
           VALUES (?,?,?,?,?,?,?,?,?,?)""",
        interventions,
    )

    # SchoolShield — Flood closes 8B for 5 days
    school_events = [
        (
            1, "Flood", "Flood — Class 8B Closure",
            "Heavy flooding near campus. Class 8B closed for 5 days.",
            2, "2026-09-07", "2026-09-11", 5, "Active",
        ),
        (
            2, "Extreme Heat", "Heat Advisory — Class 9A",
            "Outdoor activities cancelled for 1 day.",
            3, "2026-09-05", "2026-09-05", 1, "Resolved",
        ),
    ]
    c.executemany(
        """INSERT INTO school_events
           (id, event_type, title, description, class_id, start_date, end_date, missed_days, status)
           VALUES (?,?,?,?,?,?,?,?,?)""",
        school_events,
    )

    missed = [
        (1, 1, 1, "Mathematics", "Linear Equations — Lesson 4"),
        (2, 1, 1, "Mathematics", "Linear Equations — Practice Lab"),
        (3, 1, 1, "English", "Essay Structure Workshop"),
        (4, 1, 1, "Physics", "Forces and Motion Intro"),
        (5, 1, 1, "Bangla", "Reading Comprehension"),
        (6, 1, 2, "Mathematics", "Linear Equations — Lesson 4"),
        (7, 1, 2, "English", "Essay Structure Workshop"),
        (8, 1, 3, "Mathematics", "Linear Equations — Lesson 4"),
        (9, 1, 3, "Physics", "Forces and Motion Intro"),
    ]
    c.executemany(
        "INSERT INTO missed_lessons (id, event_id, student_id, subject, lesson_title) VALUES (?,?,?,?,?)",
        missed,
    )

    # EduRecovery plan for Aarav (7-day catch-up) — generated structure matching demo story
    recovery_plans = [
        (1, 1, 1, "2026-09-12", "Active", 7),
    ]
    c.executemany(
        """INSERT INTO recovery_plans (id, student_id, event_id, created_at, status, available_days)
           VALUES (?,?,?,?,?,?)""",
        recovery_plans,
    )

    recovery_tasks = [
        (1, 1, 1, "Mathematics", "Linear Equations", "Lesson",
         "Review Linear Equations Lesson 4. Solve examples 1–5.", "Pending", 0),
        (2, 1, 2, "English", "Missed Lesson — Essay Structure", "Lesson",
         "Read the Essay Structure Workshop notes and write a short outline.", "Pending", 0),
        (3, 1, 3, "Physics", "Forces Worksheet", "Worksheet",
         "Complete the Forces and Motion intro worksheet.", "Pending", 0),
        (4, 1, 4, "Mathematics", "Linear Equations Practice", "Practice",
         "Complete 10 practice problems on Linear Equations.", "Pending", 0),
        (5, 1, 5, "General", "Review Day", "Review",
         "Review all catch-up notes and mark unclear points.", "Pending", 0),
        (6, 1, 6, "Mathematics", "Extra Practice", "Practice",
         "Targeted practice on weak concept: Linear Equations.", "Pending", 0),
        (7, 1, 7, "Mathematics", "Reassessment", "Reassessment",
         "Short reassessment on Linear Equations with teacher.", "Pending", 0),
    ]
    c.executemany(
        """INSERT INTO recovery_tasks
           (id, plan_id, day_number, subject, title, task_type, content, status, progress)
           VALUES (?,?,?,?,?,?,?,?,?)""",
        recovery_tasks,
    )

    materials = [
        (1, "Linear Equations — Lesson 4", "Mathematics", "Lesson",
         "A linear equation is an equation of the form ax + b = c.\n\n"
         "Steps:\n1. Isolate the variable\n2. Perform the same operation on both sides\n"
         "3. Check your solution\n\nExample: 2x + 4 = 10 → 2x = 6 → x = 3",
         2, None),
        (2, "Linear Equations Practice Lab", "Mathematics", "Worksheet",
         "Solve:\n1) 3x + 5 = 14\n2) 2x - 7 = 9\n3) 5x + 2 = 27\n4) x/2 + 3 = 8\n5) 4x - 1 = 15",
         2, None),
        (3, "Essay Structure Workshop", "English", "Lesson",
         "A strong essay has: Introduction, Body paragraphs (claim + evidence), Conclusion.\n"
         "Use PEEL: Point, Evidence, Explanation, Link.",
         2, None),
        (4, "Forces and Motion Intro", "Physics", "Lesson",
         "Force is a push or pull. Newton's First Law: an object stays at rest or in "
         "uniform motion unless acted on by a net force.",
         2, None),
        (5, "Forces Worksheet", "Physics", "Worksheet",
         "1) Define force.\n2) Give two examples of contact forces.\n"
         "3) Explain inertia in one sentence.\n4) Draw free-body diagram for a book on a table.",
         2, None),
        (6, "Reading Comprehension", "Bangla", "Lesson",
         "Read the assigned passage carefully. Underline main ideas. Answer comprehension questions.",
         2, None),
        (7, "Fractions Review", "Mathematics", "Notes",
         "Adding fractions: common denominator. Multiplying: numerator × numerator, denominator × denominator.",
         2, 1),
    ]
    c.executemany(
        """INSERT INTO learning_materials
           (id, title, subject, material_type, content, class_id, student_id)
           VALUES (?,?,?,?,?,?,?)""",
        materials,
    )

    homework = [
        (1, "Linear Equations Set C", "Mathematics", 2, "2026-09-16",
         "Complete problems 1–12 in the workbook."),
        (2, "Essay Outline", "English", 2, "2026-09-17",
         "Submit a one-page essay outline using PEEL."),
        (3, "Forces Questions", "Physics", 2, "2026-09-18",
         "Answer worksheet questions 1–4."),
    ]
    c.executemany(
        "INSERT INTO homework (id, title, subject, class_id, due_date, description) VALUES (?,?,?,?,?,?)",
        homework,
    )

    messages = [
        (1, 2, 3, "Math support plan",
         "Aarav, please start your targeted Linear Equations practice this week.",
         0, "2026-09-06 10:00"),
        (2, 2, 4, "Parent update — Aarav",
         "We have flagged Aarav for math review and started an intervention.",
         0, "2026-09-06 10:15"),
        (3, 1, 2, "SchoolShield alert",
         "Flood closure recorded for Class 8B. Recovery plans will be generated.",
         1, "2026-09-07 08:00"),
    ]
    c.executemany(
        """INSERT INTO messages (id, from_user_id, to_user_id, subject, body, is_read, created_at)
           VALUES (?,?,?,?,?,?,?)""",
        messages,
    )

    notifications = [
        (1, 3, "Recovery plan ready", "Your 7-day EduRecovery catch-up plan is available.", 0, "2026-09-12 09:00"),
        (2, 3, "Offline materials", "Save lessons for Offline Learning before school closures.", 0, "2026-09-07 08:30"),
        (3, 2, "Pulse Insight alert", "Aarav Khan flagged: Needs Review — Math decline + missing work.", 0, "2026-09-05 16:00"),
        (4, 2, "SchoolShield", "Flood event active for Class 8B (5 days).", 0, "2026-09-07 08:00"),
        (5, 4, "Parent notice", "Aarav has an active support intervention in Mathematics.", 0, "2026-09-06 10:20"),
        (6, 1, "Dashboard update", "New SchoolShield event and Pulse flags available.", 0, "2026-09-07 08:05"),
    ]
    c.executemany(
        """INSERT INTO notifications (id, user_id, title, body, is_read, created_at)
           VALUES (?,?,?,?,?,?)""",
        notifications,
    )

    # Timetable for 8B
    days = ["Monday", "Tuesday", "Wednesday", "Thursday", "Sunday"]
    subjects_cycle = [
        ("Mathematics", "Ms. Rahman"),
        ("English", "Ms. Karim"),
        ("Physics", "Mr. Das"),
        ("Bangla", "Ms. Akter"),
        ("ICT", "Mr. Hasan"),
        ("Mathematics", "Ms. Rahman"),
    ]
    tid = 1
    timetable = []
    for day in days:
        for period, (subj, tname) in enumerate(subjects_cycle, start=1):
            timetable.append((tid, 2, day, period, subj, tname))
            tid += 1
    # Also 8A briefly
    for period, (subj, tname) in enumerate(subjects_cycle[:4], start=1):
        timetable.append((tid, 1, "Monday", period, subj, tname))
        tid += 1
    c.executemany(
        "INSERT INTO timetable (id, class_id, day, period, subject, teacher_name) VALUES (?,?,?,?,?,?)",
        timetable,
    )

    notes = [
        (1, 1, "Linear Equations tips", "Always move constants first, then divide by coefficient.", "2026-09-10"),
        (2, 1, "Flood catch-up", "Need to finish Math Lesson 4 and Physics worksheet.", "2026-09-12"),
    ]
    c.executemany(
        "INSERT INTO student_notes (id, student_id, title, content, updated_at) VALUES (?,?,?,?,?)",
        notes,
    )

    todos = [
        (1, 1, "Finish Linear Equations worksheet", 0),
        (2, 1, "Save lessons for offline mode", 0),
        (3, 1, "Complete Day 1 recovery task", 0),
    ]
    c.executemany(
        "INSERT INTO student_todos (id, student_id, title, is_done) VALUES (?,?,?,?)",
        todos,
    )

    study = [
        (1, 1, "Monday", "Mathematics", "Practice Linear Equations 30 min"),
        (2, 1, "Tuesday", "English", "Essay outline draft"),
        (3, 1, "Wednesday", "Physics", "Forces worksheet"),
        (4, 1, "Thursday", "Mathematics", "Review recovery Day 4"),
    ]
    c.executemany(
        "INSERT INTO study_plans (id, student_id, day, subject, task) VALUES (?,?,?,?,?)",
        study,
    )

    alerts = [
        (1, "Flood closure — Class 8B", "School closed 5 days due to flooding. SchoolShield recovery active.",
         "critical", "2026-09-07"),
        (2, "Pulse Insight: students needing review", "2 students currently flagged Needs Review or higher.",
         "warning", "2026-09-05"),
        (3, "Upcoming Math reassessment", "Reassessment window opens after recovery Day 7.",
         "info", "2026-09-12"),
    ]
    c.executemany(
        "INSERT INTO school_alerts (id, title, body, severity, created_at) VALUES (?,?,?,?,?)",
        alerts,
    )

    conn.commit()
    conn.close()
    print("Acadex demo data seeded successfully.")


if __name__ == "__main__":
    seed()
