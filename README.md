# ACADEX

**Detect. Support. Recover.**

School platform for early detection (Pulse Insight), teacher support (interventions), disruption response (SchoolShield), offline learning, and catch-up plans (EduRecovery).

## Run

```bash
pip install -r requirements.txt
python seed.py
python app.py
```

Open http://127.0.0.1:5000

## Demo logins

| Role    | Username | Password    |
|---------|----------|-------------|
| Admin   | admin    | admin123    |
| Teacher | teacher  | teacher123  |
| Student | student  | student123  |
| Parent  | parent   | parent123   |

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
