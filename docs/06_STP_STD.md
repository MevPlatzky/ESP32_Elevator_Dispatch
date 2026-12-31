# STP & STD — Test Plan, Test Description & Traceability

## חלק א': Software Test Plan (STP)

### 1. Scope & Items Under Test
הבדיקות מכסות את כל המודולים:
- `src/models/` (סכמה וכללי סעיף 13)
- `src/generator/` (חוקיות ודטרמיניסטיות)
- `src/simulator/` (פיזיקה, דלתות, קיבולת, `output.csv`)
- `src/algorithms/` (Baseline, Smart, ESP32 HTTP Client מול Mock/חומרה)

### 2. Test Levels & Tools
- **Unit Tests:** בדיקת פונקציות בודדות (נוסחאות פיזיקה, ולידציה).
- **Integration Tests:** סימולטור + אלגוריתם, וכן סימולטור + שרת HTTP מדמה ESP32.
- **System Tests:** הרצה מלאה מקובץ `config.json` -> `requests.csv` -> `output.csv` והשוואת אלגוריתמים.
- **כלי בדיקה:** `pytest` (מופרד לקובץ טסטים ייעודי לכל מודול בתיקייה `tests/`).

### 3. Entry & Exit Criteria
- **Entry:** קוד המודול תואם ל-`EDD` ול-`CONTRACT.md`.
- **Exit:** 100% מהבדיקות ב-`pytest` עוברות, ללא שגיאות ולידציה וללא אזהרות קריטיות.

---

## חלק ב': Software Test Description (STD)

| ID | כותרת | מאמת | תנאי קדם | צעדים וקלט | תוצאה צפויה |
|---|---|---|---|---|---|
| **TC-01** | קונפיגורציה תקינה (`example.config.json`) | REQ-01 | קובץ JSON קיים | טעינה והרצת `validate_config` | הצלחה והחזרת `SimulationConfig` |
| **TC-02** | דחיית מפתח אסור בקונפיגורציה | REQ-01 | JSON עם מפתח נוסף | הרצת `validate_config` | זריקת `ValidationError` |
| **TC-03** | אכיפת כללי סעיף 13 (תת-קבוצת קומות, מזהים כפולים) | REQ-02 | JSON עם `initial_floor` לא חוקי | הרצת `validate_config` | זריקת `ValidationError` |
| **TC-04** | דטרמיניסטיות של מחולל הבקשות | REQ-03, NFR-01 | `config.json` עם `seed=42` | הרצת `generate()` פעמיים | שתי הרשימות זהות לחלוטין, ממוינות, `src != dst` |
| **TC-05** | פיזיקת נסיעה — פרופיל משולש וטרפזי | REQ-06 | פרמטרי מעלית ידועים | חישוב `travel_time_s` למרחק קצר (1) וארוך (20) | התאמה מלאה לנוסחאות האנליטיות |
| **TC-06** | הגעה במעלית מלאה -> בקשה חוזרת | REQ-07 | מעלית עם `max_persons=1`, 2 נוסעים יחד | הרצת סימולציה ל-2 בקשות זהות | נוסע ראשון נכנס; שני נשאר ומקבל `request_id` חדש |
| **TC-07** | פורמט `output.csv` ומדדי זמן | REQ-08 | סיום סימולציה תקינה | קריאת `output.csv` | כותרת מדויקת, 3 אירועים לכל בקשה (`ASSIGN`, `PICKUP`, `DROPOFF`) |
| **TC-08** | אלגוריתם חכם עדיף על Baseline | REQ-09 | תרחיש עומס קבוע (`seed=42`) | השוואת `avg_total_s` בין Baseline ל-Smart | `Smart.avg_total_s < Baseline.avg_total_s` |
| **TC-09** | תקשורת HTTP עם ESP32 (Mock / חומרה) | REQ-12, NFR-03 | שרת HTTP מאזין | שליחת `POST /config` ו-`POST /allocate` | חזרת `200 OK` עם `elevator_id` תקין |
| **TC-10** | אבטחת תקשורת (HTTPS + API Token) | NFR-06 | שרת HTTPS עם Token מוגדר | בקשה עם Token תקין vs בקשה ללא Token | בקשה תקינה -> `200 OK`; ללא Token -> `401 Unauthorized` |
| **TC-11** | פקודות שליטה בסימולטור (`reset`, `step`, `stop`, `get_states`) | REQ-11 | סימולטור מאותחל עם בקשות | הרצת `step()`, `get_states()`, `stop()`, `reset()` | התקדמות תקינה צעד-אחר-צעד, עצירה ואיפוס מלא ל-`t=0` |

---

## חלק ג': Traceability Matrix (מטריצת עקיבות)

| SOW Deliverable | Requirement (SRS) | Use Case | Design (SDD / EDD) | Test Case (STD) | Status |
|---|---|---|---|---|---|
| D-2 (Models & Validation) | REQ-01, REQ-02 | UC-01, UC-02 | SDD §4, EDD §1 (`src/models`) | TC-01, TC-02, TC-03 (`tests/test_models.py`) | Passed |
| D-3 (Generator) | REQ-03, REQ-04, NFR-01 | UC-01 | SDD §2, EDD §1 (`src/generator`) | TC-04 (`tests/test_generator.py`) | Passed |
| D-4 (Simulator) | REQ-05..08, REQ-11, NFR-02 | UC-02 | SDD §2, EDD §2, §4 | TC-05, TC-06, TC-07, TC-11 (`tests/test_physics.py`, `tests/test_simulator.py`) | Passed |
| D-5 (Algorithms) | REQ-09, NFR-04 | UC-02, UC-05 | SDD §3, EDD §3 | TC-08 (`tests/test_algorithms.py`, `tests/test_smart.py`) | Passed |
| D-6 (Web GUI) | REQ-10 | UC-04 | SDD §2, §5 | `tests/test_gui.py` + UI check | Passed |
| D-7 (ESP32 Firmware) | REQ-12, NFR-03, NFR-06 | UC-03 | SDD §5, API Docs §2 | TC-09, TC-10 (`tests/test_esp32.py` + ESP32-S3-Zero) | Passed (Mock + Hardware) |
