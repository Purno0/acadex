# ACADEX

**Detect. Support. Recover.**

ACADEX is an Education Intelligence, Accessibility and Equity Network. It helps
governments, educational authorities, NGOs and school networks make better
educational decisions using reliable data.

The platform is organised around four interconnected systems:

1. **Student Intelligence** — Pulse Insight, EduRecovery, ExamGap, Intervention Tracker (existing, preserved).
2. **Education Demand Forecasting** — project future student populations, teacher and classroom demand.
3. **Education Equity & Resource Allocation** — the central system. Identify disadvantaged schools, measure disparities, detect shortages, prioritise communities, and monitor support distribution.
4. **Affordable Learning Access** — offline learning (preserved), multilingual resources, subsidised access, and teacher development.

## Run

```bash
pip install -r requirements.txt
python app.py          # boots schema + seeds demo data automatically
```

Open http://127.0.0.1:5000

To re-seed from scratch, delete `data/acadex.db` and restart.

## Demo logins

| Role                  | Username      | Password      |
|-----------------------|---------------|---------------|
| Admin                 | admin         | admin123      |
| Education Authority   | authority     | authority123  |
| NGO / Development Org | ngo           | ngo123        |
| School Administrator  | school_admin  | school123     |
| Teacher               | teacher       | teacher123    |
| Student               | student       | student123    |
| Parent                | parent        | parent123     |

## Demo story (Aarav Khan, Class 8B)

1. Grades fall (Math 72% → 48%)
2. Pulse Insight flags **Needs Review** with reasons
3. Teacher creates intervention
4. Flood closes school (SchoolShield)
5. Student uses Offline Learning
6. Progress syncs when online
7. EduRecovery catch-up plan
8. ExamGap shows Linear Equations gap
9. Teacher reassesses → improvement

## Platform expansion (System 3 priority)

The equity and resource allocation system is the focal point of the expansion.
All school, equity, demand and subsidy figures in the demo are clearly-labelled
**sample data** — replace via the admin UI or CSV import before production use.

Key modules:

- **Equity Dashboard** — overall equity situation across registered schools.
- **School Equity Profiles** — per-school resource inventory, financial accessibility, accessibility flags, historical snapshots, and an editable inventory form.
- **Disparity Analysis** — multi-school comparison across nine indicators, highlighting the most disadvantaged on each without ranking schools as "good" or "bad".
- **Resource Shortage Detection** — automatic detection of teacher, classroom, textbook, device, internet, electricity, disability-access and material shortages.
- **Equity Priority Index** — transparent, configurable, explainable scoring (8 factors, admin-editable weights). Higher score = greater need.
- **Resource Recommendations** — machine-suggested from verified shortages; human-approved/rejected; audit-logged.
- **Subsidy Management** — track financial assistance programmes; not a payment gateway.
- **Allocation Tracker** — distinguish promised resources from delivered ones.
- **Geographical Equity Map** — inline SVG regional map (no external API required).
- **Report Generator** — equity, disparity, shortage, subsidy, demand and priority reports with CSV export.

## Architecture

- **Backend:** Python + Flask, SQLite. Backward-compatible migration (18 new tables, all `CREATE TABLE IF NOT EXISTS`; existing tables and data untouched).
- **Frontend:** server-rendered Jinja2 templates, vanilla JS, no external chart libraries (inline SVG + CSS bar charts).
- **Design:** extends the existing white-and-orange design system (`style.css`); new components live in `equity.css` and reuse the same CSS custom properties.
- **Auth/RBAC:** existing roles preserved; three new institutional roles added (authority, ngo, school_admin).
- **Audit log:** all administrative actions (status changes, subsidy creation, weight reconfiguration, report generation, CSV import) are recorded.

See `DEVELOPMENT_REPORT.md` for the full build report.
