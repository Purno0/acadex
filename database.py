"""SQLite database setup for Acadex."""
import os
import sqlite3
from pathlib import Path

# Local: project data/. Vercel/Lambda: only /tmp is writable.
if os.environ.get("VERCEL") or os.environ.get("AWS_LAMBDA_FUNCTION_NAME"):
    DB_PATH = Path("/tmp") / "acadex.db"
else:
    DB_PATH = Path(__file__).parent / "data" / "acadex.db"


def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = get_db()
    c = conn.cursor()

    c.executescript(
        """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            role TEXT NOT NULL,
            name TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS classes (
            id INTEGER PRIMARY KEY,
            name TEXT NOT NULL,
            grade TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS teachers (
            id INTEGER PRIMARY KEY,
            user_id INTEGER NOT NULL REFERENCES users(id),
            name TEXT NOT NULL,
            subject TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS students (
            id INTEGER PRIMARY KEY,
            user_id INTEGER NOT NULL REFERENCES users(id),
            class_id INTEGER NOT NULL REFERENCES classes(id),
            name TEXT NOT NULL,
            parent_user_id INTEGER REFERENCES users(id)
        );

        CREATE TABLE IF NOT EXISTS attendance (
            id INTEGER PRIMARY KEY,
            student_id INTEGER NOT NULL REFERENCES students(id),
            date TEXT NOT NULL,
            status TEXT NOT NULL,
            subject TEXT
        );

        CREATE TABLE IF NOT EXISTS grades (
            id INTEGER PRIMARY KEY,
            student_id INTEGER NOT NULL REFERENCES students(id),
            subject TEXT NOT NULL,
            score REAL NOT NULL,
            previous_score REAL,
            recorded_at TEXT NOT NULL,
            note TEXT
        );

        CREATE TABLE IF NOT EXISTS assignments (
            id INTEGER PRIMARY KEY,
            student_id INTEGER NOT NULL REFERENCES students(id),
            title TEXT NOT NULL,
            subject TEXT NOT NULL,
            due_date TEXT NOT NULL,
            status TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS exams (
            id INTEGER PRIMARY KEY,
            title TEXT NOT NULL,
            subject TEXT NOT NULL,
            class_id INTEGER NOT NULL REFERENCES classes(id),
            exam_date TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS exam_results (
            id INTEGER PRIMARY KEY,
            exam_id INTEGER NOT NULL REFERENCES exams(id),
            student_id INTEGER NOT NULL REFERENCES students(id),
            score REAL NOT NULL
        );

        CREATE TABLE IF NOT EXISTS concepts (
            id INTEGER PRIMARY KEY,
            student_id INTEGER NOT NULL REFERENCES students(id),
            subject TEXT NOT NULL,
            concept_name TEXT NOT NULL,
            score REAL NOT NULL,
            exam_id INTEGER REFERENCES exams(id),
            difficulty_count INTEGER DEFAULT 1
        );

        CREATE TABLE IF NOT EXISTS interventions (
            id INTEGER PRIMARY KEY,
            student_id INTEGER NOT NULL REFERENCES students(id),
            teacher_id INTEGER NOT NULL REFERENCES teachers(id),
            intervention TEXT NOT NULL,
            notes TEXT,
            before_score REAL,
            after_score REAL,
            status TEXT NOT NULL DEFAULT 'Active',
            created_at TEXT NOT NULL,
            updated_at TEXT
        );

        CREATE TABLE IF NOT EXISTS school_events (
            id INTEGER PRIMARY KEY,
            event_type TEXT NOT NULL,
            title TEXT NOT NULL,
            description TEXT,
            class_id INTEGER REFERENCES classes(id),
            start_date TEXT NOT NULL,
            end_date TEXT NOT NULL,
            missed_days INTEGER NOT NULL,
            status TEXT NOT NULL DEFAULT 'Active'
        );

        CREATE TABLE IF NOT EXISTS missed_lessons (
            id INTEGER PRIMARY KEY,
            event_id INTEGER NOT NULL REFERENCES school_events(id),
            student_id INTEGER NOT NULL REFERENCES students(id),
            subject TEXT NOT NULL,
            lesson_title TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS recovery_plans (
            id INTEGER PRIMARY KEY,
            student_id INTEGER NOT NULL REFERENCES students(id),
            event_id INTEGER REFERENCES school_events(id),
            created_at TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'Active',
            available_days INTEGER NOT NULL
        );

        CREATE TABLE IF NOT EXISTS recovery_tasks (
            id INTEGER PRIMARY KEY,
            plan_id INTEGER NOT NULL REFERENCES recovery_plans(id),
            day_number INTEGER NOT NULL,
            subject TEXT NOT NULL,
            title TEXT NOT NULL,
            task_type TEXT NOT NULL,
            content TEXT,
            status TEXT NOT NULL DEFAULT 'Pending',
            progress INTEGER DEFAULT 0
        );

        CREATE TABLE IF NOT EXISTS learning_materials (
            id INTEGER PRIMARY KEY,
            title TEXT NOT NULL,
            subject TEXT NOT NULL,
            material_type TEXT NOT NULL,
            content TEXT NOT NULL,
            class_id INTEGER REFERENCES classes(id),
            student_id INTEGER REFERENCES students(id)
        );

        CREATE TABLE IF NOT EXISTS homework (
            id INTEGER PRIMARY KEY,
            title TEXT NOT NULL,
            subject TEXT NOT NULL,
            class_id INTEGER NOT NULL REFERENCES classes(id),
            due_date TEXT NOT NULL,
            description TEXT
        );

        CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY,
            from_user_id INTEGER NOT NULL REFERENCES users(id),
            to_user_id INTEGER NOT NULL REFERENCES users(id),
            subject TEXT NOT NULL,
            body TEXT NOT NULL,
            is_read INTEGER DEFAULT 0,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS notifications (
            id INTEGER PRIMARY KEY,
            user_id INTEGER NOT NULL REFERENCES users(id),
            title TEXT NOT NULL,
            body TEXT NOT NULL,
            is_read INTEGER DEFAULT 0,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS timetable (
            id INTEGER PRIMARY KEY,
            class_id INTEGER NOT NULL REFERENCES classes(id),
            day TEXT NOT NULL,
            period INTEGER NOT NULL,
            subject TEXT NOT NULL,
            teacher_name TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS student_notes (
            id INTEGER PRIMARY KEY,
            student_id INTEGER NOT NULL REFERENCES students(id),
            title TEXT NOT NULL,
            content TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS student_todos (
            id INTEGER PRIMARY KEY,
            student_id INTEGER NOT NULL REFERENCES students(id),
            title TEXT NOT NULL,
            is_done INTEGER DEFAULT 0
        );

        CREATE TABLE IF NOT EXISTS study_plans (
            id INTEGER PRIMARY KEY,
            student_id INTEGER NOT NULL REFERENCES students(id),
            day TEXT NOT NULL,
            subject TEXT NOT NULL,
            task TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS offline_sync (
            id INTEGER PRIMARY KEY,
            student_id INTEGER NOT NULL REFERENCES students(id),
            task_id INTEGER,
            payload TEXT NOT NULL,
            synced_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS school_alerts (
            id INTEGER PRIMARY KEY,
            title TEXT NOT NULL,
            body TEXT NOT NULL,
            severity TEXT NOT NULL DEFAULT 'info',
            created_at TEXT NOT NULL
        );

        -- ============================================================
        -- ACADEX platform expansion (backward-compatible)
        -- All tables below are NEW and additive. Existing tables and
        -- data are never modified or dropped by init_db().
        -- ============================================================

        -- Registered institutions monitored by the platform.
        -- A "school" here is any educational institution (primary,
        -- secondary, madrasa, NGO learning centre, etc.).
        CREATE TABLE IF NOT EXISTS schools (
            id INTEGER PRIMARY KEY,
            name TEXT NOT NULL,
            school_type TEXT NOT NULL,           -- Primary / Secondary / Madrasa / NGO Centre / Vocational
            district TEXT NOT NULL,
            region TEXT NOT NULL,                -- Urban / Peri-urban / Rural / Remote
            latitude REAL,
            longitude REAL,
            address TEXT,
            year_established INTEGER,
            contact_email TEXT,
            contact_phone TEXT,
            is_active INTEGER NOT NULL DEFAULT 1,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            notes TEXT
        );

        -- Resource + accessibility inventory for each school.
        -- One row per school (latest snapshot). History lives in
        -- school_equity_history. NULL = unknown/missing data.
        CREATE TABLE IF NOT EXISTS school_resources (
            id INTEGER PRIMARY KEY,
            school_id INTEGER NOT NULL REFERENCES schools(id) ON DELETE CASCADE,
            total_students INTEGER,
            total_teachers INTEGER,
            qualified_teachers INTEGER,         -- teachers with formal qualifications
            total_classrooms INTEGER,
            classroom_capacity INTEGER,         -- designed student capacity
            textbooks_available INTEGER,        -- % of students with required textbooks
            digital_devices INTEGER,            -- count of usable devices
            has_internet INTEGER,               -- 0/1
            has_electricity INTEGER,            -- 0/1
            has_disability_access INTEGER,      -- 0/1 (ramps, accessible toilets, etc.)
            has_multilingual_resources INTEGER, -- 0/1
            learning_material_score INTEGER,    -- 0-100 subjective availability score
            infrastructure_score INTEGER,       -- 0-100
            avg_tuition_fee REAL,               -- local currency per year, 0 if free
            financial_aid_pct REAL,             -- % of students receiving aid
            financial_barrier_flag INTEGER,     -- 0/1 reported barriers
            recorded_at TEXT NOT NULL,
            UNIQUE(school_id)
        );

        -- Append-only history of resource snapshots for trend tracking.
        CREATE TABLE IF NOT EXISTS school_equity_history (
            id INTEGER PRIMARY KEY,
            school_id INTEGER NOT NULL REFERENCES schools(id) ON DELETE CASCADE,
            total_students INTEGER,
            total_teachers INTEGER,
            total_classrooms INTEGER,
            classroom_capacity INTEGER,
            recorded_at TEXT NOT NULL,
            source TEXT                          -- 'seed' / 'admin' / 'import'
        );

        -- Yearly enrolment + dropout history per school.
        CREATE TABLE IF NOT EXISTS enrolment_history (
            id INTEGER PRIMARY KEY,
            school_id INTEGER NOT NULL REFERENCES schools(id) ON DELETE CASCADE,
            year INTEGER NOT NULL,
            grade TEXT,                          -- NULL = whole-school total
            enrolled INTEGER,
            dropouts INTEGER DEFAULT 0,
            promoted INTEGER,
            is_actual INTEGER NOT NULL DEFAULT 1, -- 1 = historical actual, 0 = projection
            UNIQUE(school_id, year, grade)
        );

        -- Demographic inputs for demand forecasting.
        CREATE TABLE IF NOT EXISTS demographic_inputs (
            id INTEGER PRIMARY KEY,
            region TEXT NOT NULL,
            year INTEGER NOT NULL,
            school_age_population INTEGER,
            birth_rate_per_1000 REAL,
            net_migration_rate REAL,             -- per 1000
            progression_rate REAL,               -- % advancing to next grade
            dropout_rate REAL,                   -- %
            is_actual INTEGER NOT NULL DEFAULT 1,
            notes TEXT,
            UNIQUE(region, year)
        );

        -- Generated demand projections (cached forecast results).
        CREATE TABLE IF NOT EXISTS demand_projections (
            id INTEGER PRIMARY KEY,
            region TEXT NOT NULL,
            year INTEGER NOT NULL,
            projected_students INTEGER,
            projected_teachers_required INTEGER,
            projected_classrooms_required INTEGER,
            capacity_gap_students INTEGER,
            capacity_gap_teachers INTEGER,
            capacity_gap_classrooms INTEGER,
            is_actual INTEGER NOT NULL DEFAULT 0,
            generated_at TEXT NOT NULL,
            notes TEXT,
            UNIQUE(region, year)
        );

        -- School capacity (separate from resources for clarity).
        CREATE TABLE IF NOT EXISTS school_capacity (
            id INTEGER PRIMARY KEY,
            school_id INTEGER NOT NULL REFERENCES schools(id) ON DELETE CASCADE,
            max_students INTEGER,
            max_classrooms INTEGER,
            max_teachers INTEGER,
            updated_at TEXT NOT NULL,
            UNIQUE(school_id)
        );

        -- Configurable equity priority scoring weights.
        -- A single active row (is_active=1); admin edits in place.
        CREATE TABLE IF NOT EXISTS equity_weights (
            id INTEGER PRIMARY KEY,
            name TEXT NOT NULL DEFAULT 'Default',
            w_teacher_ratio REAL NOT NULL DEFAULT 0.20,
            w_classroom REAL NOT NULL DEFAULT 0.15,
            w_financial REAL NOT NULL DEFAULT 0.15,
            w_materials REAL NOT NULL DEFAULT 0.10,
            w_digital REAL NOT NULL DEFAULT 0.10,
            w_infrastructure REAL NOT NULL DEFAULT 0.10,
            w_retention REAL NOT NULL DEFAULT 0.10,
            w_future_demand REAL NOT NULL DEFAULT 0.10,
            is_active INTEGER NOT NULL DEFAULT 1,
            updated_at TEXT NOT NULL,
            updated_by TEXT
        );

        -- Computed equity priority scores per school (recomputed on demand).
        CREATE TABLE IF NOT EXISTS equity_scores (
            id INTEGER PRIMARY KEY,
            school_id INTEGER NOT NULL REFERENCES schools(id) ON DELETE CASCADE,
            priority_score REAL NOT NULL,
            category TEXT NOT NULL,              -- Critical / High / Moderate / Lower
            factors_json TEXT NOT NULL,          -- explainable breakdown
            missing_data TEXT,                   -- comma-separated missing fields
            computed_at TEXT NOT NULL,
            weights_id INTEGER REFERENCES equity_weights(id),
            UNIQUE(school_id, weights_id)
        );

        -- Detected resource shortages (auto-generated + admin-managed).
        CREATE TABLE IF NOT EXISTS resource_shortages (
            id INTEGER PRIMARY KEY,
            school_id INTEGER NOT NULL REFERENCES schools(id) ON DELETE CASCADE,
            shortage_type TEXT NOT NULL,         -- teacher / classroom / textbook / device / internet / electricity / disability_access / material
            severity TEXT NOT NULL DEFAULT 'Moderate', -- Critical / High / Moderate / Low
            required_quantity INTEGER,
            current_quantity INTEGER,
            gap INTEGER,
            region TEXT NOT NULL,
            identified_at TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'Identified', -- Identified / Under review / Approved / Funded / In progress / Completed
            notes TEXT
        );

        -- Resource allocation recommendations (machine-suggested, human-reviewed).
        CREATE TABLE IF NOT EXISTS resource_recommendations (
            id INTEGER PRIMARY KEY,
            school_id INTEGER NOT NULL REFERENCES schools(id) ON DELETE CASCADE,
            recommendation_type TEXT NOT NULL,   -- classroom / teacher / material / device / infrastructure / accessibility
            description TEXT NOT NULL,
            priority TEXT NOT NULL DEFAULT 'High',
            suggested_quantity INTEGER,
            justification TEXT,
            status TEXT NOT NULL DEFAULT 'Proposed', -- Proposed / Approved / Rejected / Implemented
            created_at TEXT NOT NULL,
            reviewed_by TEXT,
            reviewed_at TEXT
        );

        -- Subsidy programmes + disbursements to beneficiary schools.
        CREATE TABLE IF NOT EXISTS subsidies (
            id INTEGER PRIMARY KEY,
            school_id INTEGER NOT NULL REFERENCES schools(id) ON DELETE CASCADE,
            programme_name TEXT NOT NULL,
            funding_source TEXT NOT NULL,        -- Government / NGO / Donor / CSR
            amount REAL NOT NULL,
            currency TEXT NOT NULL DEFAULT 'BDT',
            allocation_date TEXT NOT NULL,
            intended_purpose TEXT,               -- teacher / materials / devices / classroom / offline / student_aid / accessibility
            approval_status TEXT NOT NULL DEFAULT 'Proposed', -- Proposed / Approved / Released / Rejected
            distribution_status TEXT NOT NULL DEFAULT 'Pending', -- Pending / Partial / Disbursed / Utilised
            progress_note TEXT,
            remaining_need REAL,
            created_at TEXT NOT NULL,
            created_by TEXT
        );

        -- Allocation tracker: tracks resolution of identified shortages.
        CREATE TABLE IF NOT EXISTS allocations (
            id INTEGER PRIMARY KEY,
            shortage_id INTEGER REFERENCES resource_shortages(id) ON DELETE SET NULL,
            school_id INTEGER NOT NULL REFERENCES schools(id) ON DELETE CASCADE,
            resource_type TEXT NOT NULL,
            quantity_required INTEGER NOT NULL,
            quantity_allocated INTEGER NOT NULL DEFAULT 0,
            funding_source TEXT,
            allocation_date TEXT,
            responsible_org TEXT,
            status TEXT NOT NULL DEFAULT 'Identified', -- Identified / Under review / Approved / Funded / In progress / Completed
            completion_date TEXT,
            documentation TEXT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );

        -- Multilingual learning resources (extends learning_materials).
        CREATE TABLE IF NOT EXISTS multilingual_materials (
            id INTEGER PRIMARY KEY,
            title TEXT NOT NULL,
            subject TEXT NOT NULL,
            language TEXT NOT NULL,              -- Bangla / English / Chakma / Garo / etc.
            grade_level TEXT,
            material_type TEXT NOT NULL,         -- Lesson / Worksheet / Reader / Audio / Video
            content TEXT NOT NULL,
            is_subsidised INTEGER NOT NULL DEFAULT 0, -- 0/1 free for subsidised schools
            uploaded_by TEXT,
            created_at TEXT NOT NULL,
            tags TEXT
        );

        -- Teacher development resources (training + guidance library).
        CREATE TABLE IF NOT EXISTS teacher_dev_resources (
            id INTEGER PRIMARY KEY,
            title TEXT NOT NULL,
            category TEXT NOT NULL,              -- Training / Teaching material / Digital guidance / Recovery strategy / Resource library
            description TEXT NOT NULL,
            content TEXT,
            duration_minutes INTEGER,
            language TEXT DEFAULT 'Bangla',
            created_at TEXT NOT NULL,
            created_by TEXT
        );

        -- Subsidised access eligibility: which schools get subsidised
        -- multilingual / offline resources, and usage counts (aggregated).
        CREATE TABLE IF NOT EXISTS subsidised_access (
            id INTEGER PRIMARY KEY,
            school_id INTEGER NOT NULL REFERENCES schools(id) ON DELETE CASCADE,
            eligible INTEGER NOT NULL DEFAULT 1,
            reason TEXT,                         -- e.g. 'Equity priority Critical'
            enrolled_at TEXT NOT NULL,
            UNIQUE(school_id)
        );

        -- Generated equity / platform reports.
        CREATE TABLE IF NOT EXISTS generated_reports (
            id INTEGER PRIMARY KEY,
            report_type TEXT NOT NULL,           -- equity / disparity / shortage / subsidy / demand / priority
            title TEXT NOT NULL,
            parameters_json TEXT,
            summary_json TEXT,
            created_at TEXT NOT NULL,
            created_by TEXT
        );

        -- Audit log for important administrative actions.
        CREATE TABLE IF NOT EXISTS audit_log (
            id INTEGER PRIMARY KEY,
            actor TEXT,
            role TEXT,
            action TEXT NOT NULL,
            entity TEXT,
            entity_id INTEGER,
            detail TEXT,
            created_at TEXT NOT NULL
        );
        """
    )
    conn.commit()
    conn.close()
