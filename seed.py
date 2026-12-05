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

    # Users: admin, teacher, student (Aarav - demo lead), parent, extra students/teachers,
    # plus new institutional roles for the platform expansion (equity/demand/access).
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
        (11, "authority", "authority123", "authority", "Dr. Anika Hossain"),
        (12, "ngo", "ngo123", "ngo", "Tariq Mahmood"),
        (13, "school_admin", "school123", "school_admin", "Farhana Akter"),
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
    # New: seed the expanded platform data (schools, equity, demand, subsidies).
    # All values below are clearly SAMPLE data — see _PLATFORM_SAMPLE_NOTICE.
    seed_platform()
    print("Acadex demo data seeded successfully.")


_PLATFORM_SAMPLE_NOTICE = (
    "All school, equity, demand and subsidy figures below are SAMPLE data "
    "for demonstration only. They do not represent any real institution. "
    "Replace via the admin UI or CSV import before production use."
)


def seed_platform():
    """Populate the new platform tables with clearly-labelled SAMPLE data.

    Idempotent: clears only the new tables (existing ACADEX tables untouched).
    """
    from datetime import datetime
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    today = datetime.now().strftime("%Y-%m-%d")
    conn = get_db()
    c = conn.cursor()

    # Clear only the new platform tables (NEVER existing ACADEX tables)
    new_tables = [
        "audit_log", "generated_reports", "subsidised_access",
        "teacher_dev_resources", "multilingual_materials", "allocations",
        "subsidies", "resource_recommendations", "resource_shortages",
        "equity_scores", "equity_weights", "school_capacity",
        "demand_projections", "demographic_inputs", "enrolment_history",
        "school_equity_history", "school_resources", "schools",
    ]
    for t in new_tables:
        c.execute(f"DELETE FROM {t}")

    # ---- Default equity weights (active) ----
    c.execute(
        """INSERT INTO equity_weights
           (name, w_teacher_ratio, w_classroom, w_financial, w_materials,
            w_digital, w_infrastructure, w_retention, w_future_demand,
            is_active, updated_at, updated_by)
           VALUES ('Default', 0.20, 0.15, 0.15, 0.10, 0.10, 0.10, 0.10, 0.10, 1, ?, 'seed')""",
        (now,),
    )

    # ---- Schools (sample) ----
    # Coordinates are approximate Bangladesh locations for the regional map.
    schools = [
        # id, name, type, district, region, lat, lng, address, year, email, phone, active, created, updated, notes
        (1, "Dhaka Model High School", "Secondary", "Dhaka", "Urban", 23.8103, 90.4125,
         "12 Mirpur Road, Dhaka", 1985, "info@dhakamodel.edu", "+880-2-5550101", 1, now, now, "Sample data"),
        (2, "Sundarban GPS Charchool", "Primary", "Khulna", "Rural", 22.5000, 89.5500,
         "Charchool village, Khulna", 1998, None, None, 1, now, now, "Sample data — flood-prone"),
        (3, "Bandarban Hill Mission School", "Secondary", "Bandarban", "Remote", 22.1953, 92.2186,
         "Bandarban Sadar", 2002, None, None, 1, now, now, "Sample data — remote hill tract"),
        (4, "Rajshahi Collegiate School", "Secondary", "Rajshahi", "Urban", 24.3636, 88.6241,
         "College Avenue, Rajshahi", 1972, "info@rcs.edu", "+880-721-55502", 1, now, now, "Sample data"),
        (5, "Kurigram Char Education Centre", "Primary", "Kurigram", "Remote", 25.8054, 89.6691,
         "Char Rajibpur, Kurigram", 2010, None, None, 1, now, now, "Sample data — river erosion zone"),
        (6, "Chittagong City Madrasa", "Madrasa", "Chittagong", "Peri-urban", 22.3569, 91.7832,
         "Agrabad, Chittagong", 1990, "info@ccmadrasa.edu", None, 1, now, now, "Sample data"),
        (7, "Satkhira Aila Recovery School", "Primary", "Satkhira", "Rural", 22.7167, 89.0833,
         "Satkhira Sadar", 2012, None, None, 1, now, now, "Sample data — cyclone-affected"),
        (8, "Sylhet Tea Garden Learning Centre", "Primary", "Sylhet", "Rural", 24.8949, 91.8687,
         "Srimangal, Sylhet", 2015, None, None, 1, now, now, "Sample data — plantation community"),
        (9, "Barishal NGO Learning Centre", "NGO Centre", "Barishal", "Peri-urban", 22.7010, 90.3535,
         "Barishal Sadar", 2018, "info@bnc.edu", None, 1, now, now, "Sample data"),
        (10, "Mymensingh Vocational Institute", "Vocational", "Mymensingh", "Urban", 24.7471, 90.4203,
         "Mymensingh Town", 2005, "info@mvi.edu", "+880-91-55503", 1, now, now, "Sample data"),
    ]
    c.executemany(
        """INSERT INTO schools (id, name, school_type, district, region, latitude,
           longitude, address, year_established, contact_email, contact_phone,
           is_active, created_at, updated_at, notes)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        schools,
    )

    # ---- School resources (sample) ----
    # school_id, total_students, total_teachers, qualified, classrooms, capacity,
    # textbooks%, devices, internet, electricity, disability, multilingual,
    # material_score, infra_score, tuition, aid%, barrier, recorded_at
    resources = [
        (1,  980, 42, 38, 24, 1100, 95, 60, 1, 1, 1, 1, 88, 85, 8000, 35, 0, today),
        (2,  240,  6,  4,  6,  300, 55,  0, 0, 1, 0, 0, 45, 40,    0, 80, 1, today),
        (3,  185,  5,  3,  5,  220, 40,  2, 0, 0, 0, 1, 35, 30,    0, 60, 1, today),
        (4, 1120, 55, 50, 28, 1300, 92, 80, 1, 1, 1, 1, 90, 88,12000, 25, 0, today),
        (5,  160,  4,  2,  4,  180, 30,  0, 0, 0, 0, 0, 25, 20,    0, 75, 1, today),
        (6,  420, 14,  9, 10,  480, 70,  5, 0, 1, 0, 1, 60, 55, 3000, 55, 1, today),
        (7,  210,  6,  4,  5,  240, 50,  1, 0, 1, 0, 0, 40, 35,    0, 70, 1, today),
        (8,  140,  4,  3,  4,  160, 35,  0, 0, 0, 0, 1, 30, 25,    0, 65, 1, today),
        (9,  180,  5,  4,  5,  220, 60,  3, 0, 1, 0, 1, 55, 50,    0, 90, 0, today),
        (10, 360, 18, 16, 12,  420, 88, 45, 1, 1, 1, 1, 82, 80, 6000, 40, 0, today),
    ]
    c.executemany(
        """INSERT INTO school_resources
           (school_id, total_students, total_teachers, qualified_teachers,
            total_classrooms, classroom_capacity, textbooks_available,
            digital_devices, has_internet, has_electricity, has_disability_access,
            has_multilingual_resources, learning_material_score, infrastructure_score,
            avg_tuition_fee, financial_aid_pct, financial_barrier_flag, recorded_at)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        resources,
    )

    # ---- Capacity ----
    capacities = [
        (1, 1100, 24, 45, now), (2, 300, 6, 8, now), (3, 220, 5, 7, now),
        (4, 1300, 28, 58, now), (5, 180, 4, 6, now), (6, 480, 10, 16, now),
        (7, 240, 5, 8, now), (8, 160, 4, 6, now), (9, 220, 5, 7, now),
        (10, 420, 12, 20, now),
    ]
    c.executemany(
        """INSERT INTO school_capacity
           (school_id, max_students, max_classrooms, max_teachers, updated_at)
           VALUES (?,?,?,?,?)""",
        capacities,
    )

    # ---- Enrolment history (3 years actual per school) ----
    enr = []
    hist_students = {1: [920, 950, 980], 2: [220, 230, 240], 3: [170, 180, 185],
                     4: [1050, 1080, 1120], 5: [150, 155, 160], 6: [380, 400, 420],
                     7: [200, 205, 210], 8: [120, 130, 140], 9: [150, 165, 180], 10: [330, 345, 360]}
    for sid, series in hist_students.items():
        for i, enrolled in enumerate(series):
            year = 2024 + i
            dropouts = int(enrolled * (0.02 if sid in (1, 4, 10) else 0.06 if sid in (5, 3, 8) else 0.04))
            enr.append((sid, year, None, enrolled, dropouts, enrolled - dropouts, 1))
    c.executemany(
        """INSERT INTO enrolment_history
           (school_id, year, grade, enrolled, dropouts, promoted, is_actual)
           VALUES (?,?,?,?,?,?,?)""",
        enr,
    )

    # ---- Demographic inputs (sample, by region) ----
    demos = [
        # region, year, school_age_pop, birth_rate, net_migration, progression%, dropout%, actual
        ("Urban", 2024, 1850000, 18.5, 5.0, 0.96, 0.03, 1),
        ("Urban", 2025, 1880000, 18.2, 5.2, 0.96, 0.029, 1),
        ("Urban", 2026, 1910000, 18.0, 5.4, 0.965, 0.028, 1),
        ("Peri-urban", 2024, 620000, 21.0, 2.0, 0.93, 0.05, 1),
        ("Peri-urban", 2025, 635000, 20.8, 2.1, 0.93, 0.05, 1),
        ("Peri-urban", 2026, 650000, 20.5, 2.2, 0.935, 0.048, 1),
        ("Rural", 2024, 980000, 24.0, -3.0, 0.90, 0.07, 1),
        ("Rural", 2025, 995000, 23.5, -3.2, 0.90, 0.068, 1),
        ("Rural", 2026, 1010000, 23.0, -3.4, 0.905, 0.065, 1),
        ("Remote", 2024, 220000, 26.0, -8.0, 0.85, 0.10, 1),
        ("Remote", 2025, 225000, 25.5, -8.5, 0.85, 0.098, 1),
        ("Remote", 2026, 230000, 25.0, -9.0, 0.855, 0.095, 1),
    ]
    c.executemany(
        """INSERT INTO demographic_inputs
           (region, year, school_age_population, birth_rate_per_1000,
            net_migration_rate, progression_rate, dropout_rate, is_actual, notes)
           VALUES (?,?,?,?,?,?,?,?,?)""",
        [(d[0], d[1], d[2], d[3], d[4], d[5], d[6], d[7], "Sample data") for d in demos],
    )

    # ---- Subsidies (sample) ----
    subsidies = [
        # school, programme, source, amount, currency, date, purpose, approval, distribution, progress, remaining, created
        (2, "Rural School Support Fund", "Government", 350000, "BDT", "2026-07-01",
         "materials", "Approved", "Partial", "Textbooks delivered; devices pending", 120000, now, "seed"),
        (3, "Hill Tract Education Aid", "NGO", 500000, "BDT", "2026-06-15",
         "teacher", "Approved", "Disbursed", "2 teachers funded for 1 year", 0, now, "seed"),
        (5, "Char Area Recovery Grant", "Donor", 280000, "BDT", "2026-08-10",
         "classroom", "Approved", "Pending", "Awaiting contractor", 280000, now, "seed"),
        (7, "Aila Recovery Programme", "Government", 420000, "BDT", "2026-05-20",
         "infrastructure", "Released", "In progress", "Roof repair 60% complete", 150000, now, "seed"),
        (8, "Tea Garden Learning Project", "CSR", 180000, "BDT", "2026-09-01",
         "student_aid", "Proposed", "Pending", "Under review", 180000, now, "seed"),
        (6, "Madrasa Digital Access", "NGO", 220000, "BDT", "2026-07-22",
         "devices", "Approved", "Partial", "10 tablets delivered", 100000, now, "seed"),
        (9, "NGO Centre Operating Grant", "Donor", 300000, "BDT", "2026-04-10",
         "teacher", "Approved", "Disbursed", "Full year operating costs covered", 0, now, "seed"),
    ]
    c.executemany(
        """INSERT INTO subsidies
           (school_id, programme_name, funding_source, amount, currency,
            allocation_date, intended_purpose, approval_status,
            distribution_status, progress_note, remaining_need, created_at, created_by)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        subsidies,
    )

    # ---- Allocations (sample) ----
    allocations = [
        (None, 2, "material", 240, 200, "Government", "2026-07-05", "Ministry of Education",
         "Funded", None, "Textbooks procured", now, now),
        (None, 3, "teacher", 7, 5, "NGO", "2026-06-20", "BRAC Education",
         "In progress", None, "2 of 2 teachers hired", now, now),
        (None, 5, "classroom", 4, 0, "Donor", "2026-08-15", "Community Trust",
         "Approved", None, "Tender published", now, now),
        (None, 7, "infrastructure", 1, 1, "Government", "2026-05-25", "PWD Bandarban",
         "In progress", None, "Roofing underway", now, now),
        (None, 6, "device", 20, 10, "NGO", "2026-07-25", "Digital Bangladesh Trust",
         "Funded", None, "10 tablets delivered, 10 pending", now, now),
    ]
    c.executemany(
        """INSERT INTO allocations
           (shortage_id, school_id, resource_type, quantity_required,
            quantity_allocated, funding_source, allocation_date,
            responsible_org, status, completion_date, documentation,
            created_at, updated_at)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        allocations,
    )

    # ---- Multilingual materials (sample) ----
    multi = [
        ("Linear Equations Worksheet (Bangla)", "Mathematics", "Bangla", "8",
         "Worksheet", "Solve: 2x + 5 = 15. Step-by-step practice with worked examples.", 0, "seed", now, "algebra"),
        ("Linear Equations Worksheet (English)", "Mathematics", "English", "8",
         "Worksheet", "Solve: 2x + 5 = 15. Step-by-step practice with worked examples.", 0, "seed", now, "algebra"),
        ("Chakma Counting Reader", "Mathematics", "Chakma", "1-3",
         "Reader", "Numbers 1-20 in Chakma script with illustrations.", 1, "seed", now, "indigenous"),
        ("Flood Safety Reader (Bangla)", "Science", "Bangla", "3-5",
         "Reader", "What to do before, during and after a flood. Picture-based.", 1, "seed", now, "safety"),
        ("Garo Folk Tales", "English", "Garo", "2-4",
         "Reader", "Five traditional Garo stories with English translation.", 1, "seed", now, "indigenous"),
        ("Algebra Audio Lesson (Bangla)", "Mathematics", "Bangla", "8",
         "Audio", "15-minute audio explanation of one-variable equations.", 1, "seed", now, "audio"),
        ("Forces Worksheet (Bangla)", "Physics", "Bangla", "8",
         "Worksheet", "Identify forces in everyday situations. Diagram-led.", 0, "seed", now, "physics"),
        ("Reading Practice (Marma)", "English", "Marma", "1-2",
         "Reader", "Simple sentences for early readers in Marma script.", 1, "seed", now, "indigenous"),
    ]
    c.executemany(
        """INSERT INTO multilingual_materials
           (title, subject, language, grade_level, material_type, content,
            is_subsidised, uploaded_by, created_at, tags)
           VALUES (?,?,?,?,?,?,?,?,?,?)""",
        multi,
    )

    # ---- Teacher development resources (sample) ----
    tdev = [
        ("Inclusive Classroom Strategies", "Training",
         "Practical techniques for teaching mixed-ability and mixed-language classrooms.",
         "Module covers differentiation, peer learning, and formative assessment.", 90, "Bangla", now, "seed"),
        ("Digital Teaching Basics", "Digital guidance",
         "How to use a single device effectively with a class of 40.",
         "Includes offline lesson planning and low-bandwidth resources.", 60, "Bangla", now, "seed"),
        ("Recovery Lesson Planning", "Recovery strategy",
         "Designing 7-day catch-up plans after school closures.",
         "Templates linked to EduRecovery plans and missed-lesson tracking.", 45, "English", now, "seed"),
        ("Math Manipulatives Pack", "Teaching material",
         "Printable counters, fraction strips and equation balance cards.",
         "All materials designed to work without electricity or devices.", 0, "Bangla", now, "seed"),
        ("Trauma-Sensitive Teaching", "Training",
         "Supporting students after floods, cyclones or displacement.",
         "Recognising distress, classroom routines, referral pathways.", 75, "Bangla", now, "seed"),
        ("Multilingual Pedagogy Guide", "Resource library",
         "Mother-tongue based teaching for indigenous and minority students.",
         "Curated reading list and lesson examples in 5 languages.", 0, "English", now, "seed"),
    ]
    c.executemany(
        """INSERT INTO teacher_dev_resources
           (title, category, description, content, duration_minutes, language,
            created_at, created_by)
           VALUES (?,?,?,?,?,?,?,?)""",
        tdev,
    )

    # ---- Subsidised access eligibility ----
    # Critical + High priority schools (we'll recompute scores after this)
    # For seed simplicity, mark the rural/remote sample schools eligible.
    eligible = [2, 3, 5, 6, 7, 8, 9]
    for sid in eligible:
        c.execute(
            """INSERT INTO subsidised_access (school_id, eligible, reason, enrolled_at)
               VALUES (?,1,?,?)""",
            (sid, "Eligible: rural/remote or financial barrier", now),
        )

    # ---- School equity history snapshots ----
    for sid, series in hist_students.items():
        for i, enrolled in enumerate(series):
            year = 2024 + i
            c.execute(
                """INSERT INTO school_equity_history
                   (school_id, total_students, total_teachers, total_classrooms,
                    classroom_capacity, recorded_at, source)
                   VALUES (?,?,?,?,?,?,?)""",
                (sid, enrolled, None, None, None, f"{year}-12-31", "seed"),
            )

    conn.commit()
    conn.close()


if __name__ == "__main__":
    seed()
