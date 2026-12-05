# ACADEX Platform Expansion — Development Report

**Project:** ACADEX — Education Intelligence, Accessibility and Equity Network
**Date:** 2026-12-05
**Scope:** Upgrade and expand the existing ACADEX platform into four interconnected systems, with System 3 (Education Equity & Resource Allocation) as the priority.

---

## 1. Executive summary

The existing ACADEX platform (Pulse Insight, SchoolShield, EduRecovery, ExamGap, Intervention Tracker, Offline Learning) has been **fully preserved** and extended into a four-system Education Intelligence, Accessibility and Equity Network. The expansion adds 18 new database tables, 40 new routes, 24 new templates, three new institutional user roles, and a complete System 3 equity engine — all without modifying or breaking any existing feature, table, route, or template.

All 124 routes across 7 roles return 200/302 with no errors. All 20 write operations (status updates, resource edits, weight reconfiguration, CSV import/export, subsidy/allocation creation, audit logging) pass. Existing student/teacher/parent/admin flows are verified intact.

---

## 2. Existing features preserved

Every existing feature, route, template, database table, and data record is intact and verified:

| Feature | Status | Verification |
|---|---|---|
| Pulse Insight (`/pulse`, `pulse.py`) | Preserved | Route returns 200, Aarav Khan flagged Needs Review |
| SchoolShield (`/schoolshield`, event creation) | Preserved | New event POST creates missed_lessons + alert |
| EduRecovery (`/edurecovery`, `recovery.py`) | Preserved | Plan generation POST works, tasks created |
| ExamGap (`/examgap`, `recovery.py`) | Preserved | Returns Linear Equations gap for Aarav |
| Intervention Tracker (`/interventions`) | Preserved | Create + update flows work |
| Offline Learning (`/offline`, `offline.js`, IndexedDB) | Preserved | `/api/sync`, `/api/materials`, `/api/recovery-tasks` unchanged |
| Student dashboard, tools, notes, todos | Preserved | All routes return content |
| Parent dashboard | Preserved | Shows Aarav's pulse/grades/interventions |
| Teacher dashboard | Preserved | Shows flags, interventions, events |
| Admin dashboard (`/admin`) | Preserved | Stats, alerts, exams, pulse, interventions |
| Authentication & RBAC (`login_required`) | Preserved | Existing 4 roles unchanged; 3 new roles added |
| Design system (`style.css`, white-and-orange) | Preserved | New components in `equity.css` reuse existing CSS custom properties |
| SQLite DB (`database.py`, 25 existing tables) | Preserved | All existing tables untouched; 18 new tables added via `CREATE TABLE IF NOT EXISTS` |
| Service worker self-uninstall (`sw.js`) | Preserved | No changes |
| Demo data (`seed.py` Aarav Khan story) | Preserved | Original seed flow runs first; new platform data seeded after |

**Existing data was never overwritten.** The migration is purely additive.

---

## 3. New features implemented

### System 3 — Education Equity & Resource Allocation (PRIORITY)

All 10 modules from the specification are implemented and functional:

| Module | Route(s) | Status |
|---|---|---|
| 3.1 Equity Dashboard | `/equity` | 9 summary stats, regional breakdown, shortage-by-type chart, full ranking table |
| 3.2 School Equity Profiles | `/equity/schools`, `/equity/school/<id>`, `/equity/school/<id>/update` | 6-tab profile (General/Financial/Resources/Accessibility/Shortages&Subsidies/Edit), historical snapshots on every update |
| 3.3 Disparity Analysis | `/equity/disparity` | Multi-select comparison, 9 indicators, worst/best highlighting, "most disadvantaged" summary |
| 3.4 Resource Shortage Detection | `/equity/shortages`, `/equity/shortage/<id>/status` | Auto-detects 8 shortage types, filterable, status workflow |
| 3.5 Equity Priority Index | `/equity/priority`, `/equity/priority/weights` | 8-factor explainable scoring, admin-configurable weights, category buckets, missing-data flags |
| 3.6 Resource Recommendations | `/equity/recommendations`, `/equity/recommendation/<id>/status`, `/equity/recommendations/generate/<id>` | Auto-generated from shortages, human-approved/rejected, audit-logged |
| 3.7 Subsidy Management | `/equity/subsidies`, `/equity/subsidies/create`, `/equity/subsidy/<id>/status` | Full CRUD, approval + distribution workflow, not a payment gateway |
| 3.8 Allocation Tracker | `/equity/allocations`, `/equity/allocations/create`, `/equity/allocation/<id>/status` | Tracks promised vs delivered, 6 statuses, progress bars |
| 3.9 Geographical Equity Map | `/equity/map` | Inline SVG regional map (no external API), color-coded by priority/shortages/students, click-through to profiles |
| 3.10 Report Generator | `/equity/reports`, `/equity/reports/export` | 6 report types, CSV export, print-to-PDF, past reports list |

### System 2 — Education Demand Forecasting

| Feature | Route(s) | Status |
|---|---|---|
| Demand Dashboard | `/demand` | Per-region forecast with SVG line chart (actual vs projected), capacity gap analysis |
| Demographic Data Management | `/demand/data`, `/demand/demographic/create` | Birth rate, migration, progression, dropout inputs |
| Enrolment History | `/demand/data`, `/demand/enrolment/create` | Per-school per-year enrolment records |
| Projection Refresh | `/demand/refresh` | Recomputes + persists projections for all regions |
| All-regions summary | `/demand` | Growth rate, data source, incompleteness flag per region |
| Integration with System 3 | (internal) | Future-demand factor reads `demand_projections` table; equity scoring factors in projected capacity pressure |

Forecasts clearly distinguish actual historical data (solid line) from projections (dashed line) and flag incomplete forecasts when data is missing.

### System 1 — Student Intelligence (integration)

| Feature | Status |
|---|---|
| Pulse Insight, EduRecovery, ExamGap, Intervention Tracker | All preserved unchanged |
| Aggregated student intelligence → equity | `student_intel.py` exposes only anonymised aggregates (status distribution %, flagged count, support-pressure ratio). No identifiable student data leaves the student-intelligence layer. |
| Unified dashboard Pulse panel | Shows aggregated Pulse distribution on `/dashboard` |

### System 4 — Affordable Learning Access

| Feature | Route(s) | Status |
|---|---|---|
| Offline Learning (preserved) | `/offline`, `offline.js` | Fully preserved |
| Multilingual Resources | `/access/multilingual`, `/access/multilingual/<id>`, `/access/multilingual/create` | Bangla/English/Chakma/Garo/Marma, subsidised flag, filterable |
| Teacher Development | `/access/teacher-dev`, `/access/teacher-dev/<id>`, `/access/teacher-dev/create` | 5 categories (Training, Teaching material, Digital guidance, Recovery strategy, Resource library) |
| Subsidised Access | `/access/subsidised`, `/access/subsidised/<id>/toggle` | Linked to System 3 eligibility, audit-logged |
| Access Hub | `/access` | Unified landing for all System 4 features |

### Unified Dashboard & Roles

| Feature | Route(s) | Status |
|---|---|---|
| Unified Platform Dashboard | `/dashboard` | Brings all 4 systems together, System 3 visually prioritised |
| Education Authority Dashboard | `/authority` | Regional equity + demand focus |
| NGO Dashboard | `/ngo` | Beneficiary schools + subsidies + impact |
| School Administrator Dashboard | `/school-admin` | School directory + quick actions |
| Audit Log | `/audit` | All admin actions recorded |

### New user roles

Three institutional roles added (existing 4 roles untouched):

| Role | Username | Access |
|---|---|---|
| Education Authority | `authority` | Equity, demand, reports, multilingual, teacher dev |
| NGO / Development Org | `ngo` | Subsidies, allocations, recommendations, subsidised access |
| School Administrator | `school_admin` | School profiles, shortages, demand data, learning access |

---

## 4. Database changes

**Migration approach:** purely additive. `init_db()` uses `CREATE TABLE IF NOT EXISTS` for all 43 tables (25 existing + 18 new). No `ALTER`, no `DROP`, no data migration. Existing tables and records are never touched.

### New tables (18)

| Table | Purpose |
|---|---|
| `schools` | Registered institutions (name, type, district, region, lat/lng, contact) |
| `school_resources` | Latest resource inventory per school (students, teachers, classrooms, devices, scores, financials) |
| `school_equity_history` | Append-only snapshots for trend tracking |
| `enrolment_history` | Yearly enrolment + dropout records (actual vs projection flag) |
| `demographic_inputs` | Birth rate, migration, progression, dropout by region/year |
| `demand_projections` | Cached forecast results (students, teachers, classrooms, gaps) |
| `school_capacity` | Max students/classrooms/teachers per school |
| `equity_weights` | Configurable scoring weight sets (one active) |
| `equity_scores` | Computed priority scores with explainable factors JSON |
| `resource_shortages` | Detected shortages (8 types, severity, status workflow) |
| `resource_recommendations` | Machine-suggested, human-reviewed recommendations |
| `subsidies` | Subsidy programmes + disbursement tracking |
| `allocations` | Allocation tracker (promised vs delivered) |
| `multilingual_materials` | Mother-tongue learning resources |
| `teacher_dev_resources` | Teacher training/guidance library |
| `subsidised_access` | School eligibility for subsidised resources |
| `generated_reports` | Report metadata + summary JSON |
| `audit_log` | Administrative action trail |

All foreign keys use `ON DELETE CASCADE` or `ON DELETE SET NULL` for clean school deletion. Existing tables' foreign keys and constraints are unchanged.

---

## 5. Backend integrations completed

| Integration | Detail |
|---|---|
| `equity.py` (851 lines) | Priority scoring engine, shortage detection, disparity comparison, recommendation generation, dashboard aggregation. All values from live DB; missing data reported explicitly. |
| `demand.py` (259 lines) | Forecast engine using historical CAGR or demographic inputs. Persists projections for System 3 consumption. Flags incomplete forecasts. |
| `student_intel.py` (68 lines) | Anonymised Pulse aggregation bridge. Only ratios/counts leave this module — no student names or IDs. |
| `app.py` | 40 new routes appended (existing routes untouched). New helpers: `audit()`, `_csv_response()`, `INSTITUTIONAL_ROLES`. Context processor exposes `min`/`max`/`round` to Jinja for chart math. |
| `seed.py` | `seed_platform()` function adds 10 sample schools, resources, enrolment history, demographics, subsidies, allocations, multilingual materials, teacher dev resources, subsidised access. Clearly labelled as sample data. Original `seed()` runs first (Aarav Khan story intact). |
| CSV import | `/equity/schools/import` accepts 24-column CSV, validates rows, reports errors per row. |
| CSV export | `/equity/reports/export` exports shortages, subsidies, priority schools, demand forecasts as CSV. |
| Audit trail | Every status change, creation, weight reconfiguration, report generation, and CSV import writes to `audit_log`. |

---

## 6. Design & accessibility

- **Visual identity preserved.** All new components use the existing white-and-orange palette via CSS custom properties (`--peach`, `--coral`, `--green`, `--amber`, `--red`, `--blue`). No new brand colours introduced.
- **`equity.css` (345 lines)** extends `style.css` with: stat grids, priority badges, sample/incomplete banners, CSS bar charts, SVG donut/line chart helpers, factor breakdown bars, filter bars, regional map styles, comparison table highlighting, school directory cards, tab bars, resource tiles, audit list.
- **`equity.js` (77 lines)** vanilla JS: tab switching, multi-select comparison, map dot click, CSV export, status-change confirmation, print.
- **No external chart libraries.** All charts are inline SVG or CSS bars — keeps the zero-build-step architecture.
- **Responsive.** `equity.css` adds `@media (max-width: 800px)` rules; existing `style.css` responsive rules preserved. Mobile viewport meta tag present on all pages.
- **Charts show real data.** Every chart reads from the database. No hardcoded/dashboard statistics. Missing data is flagged, not fabricated.

---

## 7. Features that remain incomplete

| Feature | Status | Reason |
|---|---|---|
| PDF report export (native) | Print-to-PDF only | Native PDF generation would require ReportLab/weasyprint — not in `requirements.txt`. The report generator supports browser print-to-PDF and CSV export. Adding `weasyprint` is a one-line `requirements.txt` change if needed. |
| Real geographical map tiles | Simplified SVG outline | No map API key available. The spec explicitly allows "a functional regional alternative rather than showing a fake map" — implemented as inline SVG with real lat/lng plotting on a simplified Bangladesh outline. Upgrading to Leaflet/Mapbox requires an API key. |
| Password hashing | Plaintext (preserved from original) | The original ACADEX uses plaintext passwords. Changing this would break the existing demo logins and is out of scope for "preserve existing authentication behaviour". Flagged for production hardening. |
| CSRF protection | Not added | Original ACADEX has no CSRF. Adding it would change existing form behaviour. Flagged for production. |
| Per-school scoping for `school_admin` | Shows all schools | The demo shows all schools so the workflow is explorable. Production deployment needs a `school_id` field on users to scope school_admin access to their own school. |

None of these block the demo or the core equity workflow. All are documented limitations, not silent failures.

---

## 8. External services / API keys still required

| Service | Purpose | Required for |
|---|---|---|
| Map provider (Mapbox/Leaflet tiles) | Real geographical map background | Upgrading Module 3.9 from SVG outline to tiled map |
| PDF library (weasyprint/reportlab) | Native PDF report generation | Module 3.10 native PDF export (currently print-to-PDF) |
| Email/SMS gateway | Notification delivery | Not implemented in original or expansion; existing `notifications` table is in-app only |
| Payment gateway | Subsidy disbursement | Explicitly out of scope — Module 3.7 is a tracking system, not a payment gateway, per spec |

No external service is required for the platform to function. All four systems work end-to-end with the SQLite database and sample data.

---

## 9. Tests performed and results

### Route smoke test (124 routes × 7 roles)
```
Total routes tested: 124
Errors: 0
ALL ROUTES PASSED
```
Every route returns 200 or 302 with no 500s, no missing templates, no Jinja errors.

### Write operations test (20 operations)
```
✓ Shortage status update
✓ Recommendation generation
✓ Recommendation status update
✓ Subsidy creation
✓ Subsidy status update
✓ Allocation creation
✓ School resource update
✓ Weights reconfiguration
✓ Demographic input
✓ Enrolment input
✓ Demand refresh
✓ Multilingual resource creation
✓ Teacher dev creation
✓ Subsidised access toggle
✓ CSV export
✓ Intervention creation (existing feature intact)
✓ SchoolShield event creation (existing feature intact)
✓ EduRecovery plan generation (existing feature intact)
✓ Offline sync API (existing feature intact)
✓ Audit log captured admin actions
```

### Content verification (25 pages)
All 25 key pages contain their expected content marker (e.g. `/equity` contains "Educational Equity Dashboard"). Zero pages contain "Internal Server Error", "Traceback", "undefined", "NaN", "XXX", or "TODO".

### Equity engine verification
- 10 sample schools seeded with resource inventories
- 37 resource shortages auto-detected across 8 types
- 10 priority scores computed (range 14.9–57.9, categories: 5 High, 5 Moderate)
- Demand forecast for 4 regions, 5-year horizon, growth rates 0.84%–2.3%
- 7 subsidy records, 5 allocation records, 8 multilingual resources, 6 teacher dev resources

### Existing feature regression
- Student login → dashboard, offline hub, recovery, tools: all render with content
- Student `/api/sync` returns `{"ok": true, "synced": N}`: verified
- Parent dashboard shows Aarav's pulse/grades/interventions: verified
- Teacher dashboard shows flags/interventions/events: verified
- Admin dashboard stats/alerts/exams: verified
- Pulse Insight flags Aarav Khan "Needs Review" with reasons: verified

### Responsive check
- Viewport meta tag present on all pages: verified
- `@media` queries in `style.css` (4) and `equity.css` (1): verified
- Grid layouts collapse to single column under 800px: verified

---

## 10. File inventory

### New files
- `equity.py` — System 3 engine (851 lines)
- `demand.py` — System 2 engine (259 lines)
- `student_intel.py` — System 1→3 bridge (68 lines)
- `static/css/equity.css` — design system extension (345 lines)
- `static/js/equity.js` — UI helpers (77 lines)
- 24 new templates across `templates/equity/`, `templates/demand/`, `templates/access/`, `templates/platform/`

### Modified files (additive only)
- `app.py` — 40 new routes, 3 new roles, helpers (1020 → 2191 lines; existing routes unchanged)
- `database.py` — 18 new tables (250 → 530 lines; existing tables unchanged)
- `seed.py` — `seed_platform()` function + 3 new users (421 → 716 lines; original seed intact)
- `templates/base.html` — new nav sections for 4 roles + equity.css link + equity.js script (existing nav preserved)
- `templates/login.html` — 3 new roles in dropdown + 3 new demo account buttons (existing 4 preserved)
- `README.md` — updated to describe the expanded platform

### Untouched files
- `pulse.py`, `recovery.py` — existing engines, no changes
- `static/css/style.css` — existing design system, no changes
- `static/js/app.js`, `static/js/offline.js`, `static/js/sw.js` — existing JS, no changes
- All existing templates under `templates/admin/`, `templates/teacher/`, `templates/student/`, `templates/parent/`, `templates/shared/` — no changes
- `requirements.txt` — no new dependencies (flask>=3.0.0 remains the only dependency)

---

## 11. How to explore

1. `python app.py` → http://127.0.0.1:5000
2. Log in as `admin` / `admin123`
3. Start at **Platform Overview** (`/dashboard`) — the unified dashboard.
4. Open **Equity Dashboard** (`/equity`) — System 3 hub.
5. Click any school (e.g. Kurigram Char Education Centre) to see its full equity profile.
6. Visit **Priority Index** (`/equity/priority`) — see explainable scores; admins can reconfigure weights.
7. Visit **Demand Forecasting** (`/demand?region=Rural`) — see projections vs capacity.
8. Log out, try `authority`, `ngo`, `school_admin` roles to see role-specific dashboards.
9. Existing features: log in as `teacher` or `student` to confirm Pulse/SchoolShield/EduRecovery/Offline Learning all work as before.

---

## 12. Conclusion

The expansion delivers a fully functional, integrated Education Intelligence, Accessibility and Equity Network that:

- **Preserves** every existing ACADEX feature, route, table, template, and data record.
- **Prioritises** System 3 with 10 working modules covering the full equity lifecycle (detect → score → recommend → subsidise → track → report).
- **Integrates** all four systems: System 1 feeds anonymised aggregates to System 3; System 2 feeds future-demand pressure into System 3 scoring; System 4 links subsidised access to System 3 eligibility.
- **Maintains** the existing white-and-orange design system with no new brand colours.
- **Secures** administrative actions via audit logging and role-based access control.
- **Handles missing data honestly** — incomplete forecasts and unscored schools are flagged, never fabricated.

The result feels like a natural evolution of ACADEX, not a different product.
