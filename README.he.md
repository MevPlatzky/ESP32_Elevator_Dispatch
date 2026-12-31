# מערכת הקצאת מעליות חכמה — Smart Elevator Allocation System (Ex3)

🌐 **[Read in English](README.md)** | **עברית**

![Python](https://img.shields.io/badge/Python-3.13%2B-3776AB?logo=python&logoColor=white)
![MicroPython](https://img.shields.io/badge/ESP32--S3--Zero-MicroPython%20v1.25-00979D?logo=espressif&logoColor=white)
![Tests](https://img.shields.io/badge/pytest-67%20passed-10b981)
![Contract](https://img.shields.io/badge/CONTRACT.md-100%25%20Compliant-8b5cf6)

מערכת הנדסית מקצה לקצה לתכנון, סימולציה והקצאה חכמה של מעליות בשיטת **Destination Dispatch** בזמן אמת (Online), שנבנתה במסגרת **מטלה 3 (Ex3)** בקורס *מבוא להנדסת תוכנה (OOP / OOD)* ב**אוניברסיטת אריאל**.

המערכת ממזערת את זמן הנסיעה הכולל של הנוסעים (`DROPOFF − ASSIGN`) בבניינים רבי-קומות מגוונים, ומשלבת:
- **שכבת נתונים מאומתת מול החוזה** ומחולל בקשות דטרמיניסטי מבוסס `seed`
- **סימולטור פיזיקלי מונחה-אירועים** (תאוצה/האטה קבועה, דלתות, זמן כניסה נורמלי חסום, ומגבלות נוסעים ומשקל)
- **אלגוריתם הקצאה חכם מבוסס עלות שולית** (`smart_core.py`) התואם ל-MicroPython ורץ באופן זהה על המחשב ועל מיקרו-בקר פיזי **Waveshare ESP32-S3-Zero** מעל WiFi (`HTTP + JSON`)
- **ממשק Web GUI אינטראקטיבי** הכולל מרוץ 3 מגדלי זכוכית, דמויות נוסעים חיות, תאורת רחוב משתנה לפי שעת היום והעומס, בחירת כמות מעליות (`1–12`) והרצה חיה מול ה-ESP32

---

## הדגמה חיה (Live Demo)

![Smart Elevator Dispatch System — Web GUI Demo](docs/assets/gui_demo.gif)

### יכולות ממשק ה-Web GUI (`python -m src.gui`)
- **מרוץ 3 מגדלי זכוכית (Elevator Race):** השוואה חיה של `Nearest` (כתום), `Round Robin` (טורקיז) ו-`Smart DD` (סגול) זה לצד זה — או הרצה חיה מול ה-**ESP32-S3-Zero** הפיזי (ירוק) מעל WiFi.
- **רקע רחוב עירוני דינמי:** שמיים ותאורה שמשתנים לפי שעת היום (`Morning Rush`, `Midday`, `Evening Rush`, `Night`) עם פנסי רחוב, מכוניות, אוטובוסים והולכי רגל שצפיפותם מגיבה בזמן אמת לרמת העומס.
- **תמיכה גנרית בבניינים:** כולל 4 קונפיגורציות בניינים מוכנות (`Office Tower`, `Ariel Express Tower`, `Sunset Residence`, `Ariel Medical Center`), טעינה אוטומטית של כל `*.config.json` בתיקיית `configs/`, ואפשרות שינוי ידני של כמות המעליות (`1–12`) בהגדרות.
- **שליטה מלאה בניגון:** מהירויות זמן וירטואלי (`1x`, `5x`, `10x`, `100x`, `1000x`, `Instant`), סרגל ציר זמן (Scrubber), יומן אירועים (`ASSIGN / PICKUP / DROPOFF`), חיווי זמינות ל-ESP32 (`/health`) וייצוא `output.csv` בלחיצה אחת.

---

## ארכיטקטורת המערכת

```mermaid
flowchart LR
    Cfg["config.json\n(CONTRACT.md Schema + §13)"] --> Gen["Request Generator\n(Deterministic seed)"]
    Cfg --> Sim["Discrete-Event Physics Simulator\n(src/simulator)"]
    Gen -->|requests.csv| Sim

    Sim <-->|Allocator Interface\nOnline Request + ElevatorState| Local["Local Allocators\n(nearest · round_robin · smart)"]
    Sim <-->|HTTP + JSON over WiFi\nPOST /config, POST /allocate| ESP["Waveshare ESP32-S3-Zero\n(MicroPython + smart_core.py)"]

    Sim -->|output.csv + Metrics| GUI["Local Web GUI\n(http://127.0.0.1:8000)"]
```

---

## תוצאות Benchmark ואימות חומרה

### 1. השוואת אלגוריתמים (`configs/tower.config.json`)
ממוצע של **20 תרחישים דטרמיניסטיים** לכל עומס (4 דפוסי תנועה: `up_peak`, `down_peak`, `mixed`, `uniform` × 5 ערכי `seed`). ככל שזמן הנסיעה הכולל (`DROPOFF − ASSIGN`) נמוך יותר — התוצאה טובה יותר.

| עומס | `nearest` | `round_robin` | `smart` | Re-requests (`smart`) | שיפור מול הבסיס הטוב |
|---|---:|---:|---:|---:|---:|
| **300 בקשות / 30 דקות** | 81.5s | 71.2s | **53.8s** | 0 | **−24.5%** |
| **600 בקשות / 30 דקות** | 216.7s | 213.5s | **92.5s** | 0 | **−57.0%** |

```mermaid
xychart-beta
    title "Average Total Trip Time (seconds) — Lower is Better"
    x-axis ["300 reqs (Normal)", "600 reqs (Heavy)"]
    y-axis "Avg Total Time (s)" 0 --> 240
    bar "Nearest" [81.5, 216.7]
    bar "Round Robin" [71.2, 213.5]
    bar "Smart DD" [53.8, 92.5]
```

### 2. אימות חומרה פיזית — Waveshare ESP32-S3-Zero (WiFi)
אומת מקצה לקצה על לוח פיזי **ESP32-S3-Zero** (MicroPython `v1.25.0`, 4MB Flash, 2MB PSRAM, 240MHz) המריץ את `esp32/firmware/main.py` + `smart_core.py` במצב SoftAP (`http://192.168.4.1`) מול `configs/example.config.json` ו-`data/example_requests.csv` (**111 קריאות `/allocate` בזמן אמת** כולל re-requests):

| מדד | תוצאה שנמדדה על ESP32-S3-Zero | דרישת מערכת (`SRS`) | סטטוס |
|---|---|---|---|
| זמן תגובה ממוצע (RTT) | **38.1 ms** | `< 100 ms` (NFR-03) | עובר |
| אחוזון 95 (p95 RTT) | **53.1 ms** | `< 100 ms` | עובר |
| זמן תגובה מרבי (max RTT) | **57.6 ms** | `< 500 ms` (Timeout) | עובר |
| זמן ריצה כולל (111 קריאות) | **4.31 שניות** | — | עובר |
| `output_esp32.csv` מול `output_smart.csv` | **התאמה 100% בייט-לבייט** | דטרמיניסטיות (NFR-01) | עובר |

#### תקציר ממשק ה-ESP32 HTTP+JSON ([docs/05_API.md](docs/05_API.md))
- `GET /health` ← `{"status": "ok", "elevators_loaded": 2}`
- `POST /config` ← שולח את ה-`SimulationConfig` המלא פעם אחת בתחילת הריצה (`200 OK` / `400 Bad Request`)
- `POST /allocate` ← שולח `{"request": {...}, "states": [...]}` בזמן אמת; מחזיר `{"request_id": "R1", "elevator_id": "E1"}` (`200` / `400` / `401` / `409` / `422`)
- תמיכה אופציונלית באימות `Authorization: Bearer <API_TOKEN>` (`401 Unauthorized` בהיעדר מפתח תקין)

---

## התקנה והרצה מהירה (Quick Start)

### 1. התקנת תלויות והרצת כל הבדיקות (`pytest`)
```powershell
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
pytest
```

### 2. הפעלת ה-Web GUI בדפדפן
```powershell
python -m src.gui
# נפתח אוטומטית בכתובת http://127.0.0.1:8000
```

### 3. הפעלת כלי ה-CLI (מחולל, סימולטור, Benchmark)
```powershell
# יצירת requests.csv דטרמיניסטי מכל קובץ SimulationConfig
python -m src.generator --config configs/example.config.json --num 100 --duration 600 --pattern up_peak --out data/requests.csv

# הרצת סימולציה Headless עם SmartCostAllocator
python -m src.simulator --config configs/example.config.json --requests data/example_requests.csv --algo smart --out data/output_smart.csv

# הרצת Benchmark מלא (4 דפוסי תנועה x 5 seeds)
python -m src.benchmark --config configs/tower.config.json --num 300 --out data/benchmark.csv
```

### 4. הרצה מול ה-ESP32-S3-Zero הפיזי דרך WiFi
מדריך צריבה והפעלה מפורט זמין ב-[esp32/firmware/README.md](esp32/firmware/README.md).
```powershell
# חבר את ה-WiFi של המחשב ל-ESP32-Elevator (כתובת SoftAP: 192.168.4.1), והרץ:
python -m src.simulator --config configs/example.config.json --requests data/example_requests.csv --algo esp32 --esp32-url http://192.168.4.1 --out data/output_esp32.csv
```

---

## מטריצת עמידה בדרישות המטלה (Ex3 — כל 12 הסעיפים)

| # | דרישה במטלה | מימוש ותיעוד בפרויקט | סטטוס |
|---|---|---|---|
| 1 | הקמת Repository | מבנה מודולרי, `.gitignore`, `pytest.ini`, `requirements.txt` | הושלם |
| 2 | הגדרת בעיית האופטימיזציה | ניסוח מתמטי פורמלי ב-[docs/04_EDD.md](docs/04_EDD.md) §3 | הושלם |
| 3 | תכנון High-Level (PC + ESP32) | [docs/03_SDD.md](docs/03_SDD.md) ו-[docs/05_API.md](docs/05_API.md) | הושלם |
| 4 | תכנון Low-Level (מחלקות ומתודות) | [docs/04_EDD.md](docs/04_EDD.md) ומודולי `src/` | הושלם |
| 5 | תכנון ומימוש שיטת ההקצאה | `SmartCostAllocator` + ליבת MicroPython `smart_core.py` (+ `nearest`, `round_robin`) | הושלם |
| 6 | פרמטרי סימולציה בפורמט JSON | [CONTRACT.md](CONTRACT.md), JSON Schema וכל 8 כללי §13 ב-`src/models/` | הושלם |
| 7 | רשימת בקשות מבוססת זמן ומחולל אוטומטי | `RequestGenerator` דטרמיניסטי ב-`src/generator/` | הושלם |
| 8 | סימולטור בניין מלא + GUI | מנוע פיזיקלי (`src/simulator/`) + ממשק Web GUI של 3 מגדלים (`src/gui/`) | הושלם |
| 9 | אסטרטגיית בדיקות | [docs/06_STP_STD.md](docs/06_STP_STD.md) + 67 בדיקות `pytest` אוטומטיות (`tests/`) | הושלם |
| 10 | פורמט פלט הסימולטור (`output.csv`) | `ASSIGN / PICKUP / DROPOFF` לפי החוזה + איחוד re-requests | הושלם |
| 11 | מימוש על מיקרו-בקר ESP32 מעל WiFi | `esp32/firmware/` + `ESP32HttpAllocator` מאומת על ESP32-S3-Zero | הושלם |
| 12 | סיכום המטלה והתוצאות | [docs/07_REPORT.md](docs/07_REPORT.md) + מדדי Benchmark וחומרה | הושלם |

---

## מבנה הפרויקט

```text
ESP32_Elevator_Dispatch/
├── README.md                         # מדריך הפרויקט באנגלית
├── README.he.md                      # מדריך הפרויקט בעברית
├── CONTRACT.md                       # החוזה הכיתתי המשותף (JSON Schema + CSV + §13)
├── pytest.ini                        # הגדרות הרצת pytest (pythonpath = .)
├── requirements.txt                  # תלויות Python (jsonschema, requests, pytest)
├── configs/                          # JSON Schema + 4 בניינים (office, express, residential, hospital)
├── data/                             # בקשות לדוגמה, פלטי סימולציה ותוצאות benchmark
├── docs/                             # תיעוד הנדסי מלא (SOW, SRS, SDD, EDD, API, STP/STD, REPORT, TODO)
│   └── assets/gui_demo.gif           # הדגמת GIF של ממשק ה-Web GUI
├── esp32/firmware/                   # קושחת MicroPython ל-ESP32-S3-Zero (HTTP+JSON, SoftAP/STA, RGB LED)
├── src/
│   ├── models/                       # ישויות נתונים, ולידציית Schema + §13, וקריאת/כתיבת CSV
│   ├── generator/                    # מחולל בקשות דטרמיניסטי מבוסס seed
│   ├── simulator/                    # מנוע סימולציה פיזיקלי, מכונת מצבים ומדדים
│   ├── algorithms/                   # Allocator ABC, nearest, round_robin, smart + smart_core, ESP32HttpAllocator
│   ├── gui/                          # שרת HTTP מקומי + Web GUI של 3 מגדלים וסצנת רחוב חיה
│   └── benchmark.py                  # כלי השוואת אלגוריתמים רב-תרחישי
└── tests/                            # 67 בדיקות יחידה ואינטגרציה (מודלים, פיזיקה, סימולטור, ESP32, GUI)
```

---

## מסמכי ההנדסה של הפרויקט

- [CONTRACT.md](CONTRACT.md) — חוזה ה-JSON Schema, `requests.csv`, `output.csv` ו-8 כללי §13
- [docs/01_SOW.md](docs/01_SOW.md) — היקף עבודה, תוצרים ואבני דרך
- [docs/02_SRS.md](docs/02_SRS.md) — דרישות מערכת, Use Cases ודיאגרמות פעילות
- [docs/03_SDD.md](docs/03_SDD.md) — ארכיטקטורת מערכת, רכיבים ופריסה
- [docs/04_EDD.md](docs/04_EDD.md) — תכנון מפורט, ניסוח מתמטי פורמלי, פיזיקה ואלגוריתמים
- [docs/05_API.md](docs/05_API.md) — ממשק Python (`Allocator`) וממשק HTTP+JSON ל-ESP32
- [docs/06_STP_STD.md](docs/06_STP_STD.md) — תוכנית בדיקות, תרחישים ומטריצת עקיבות
- [docs/07_REPORT.md](docs/07_REPORT.md) — דוח מסכם, ניתוח Benchmark ואימות חומרת ESP32-S3-Zero
- [docs/TODO.md](docs/TODO.md) — רשימת מעקב השלמת כל 12 סעיפי המטלה
- [esp32/firmware/README.md](esp32/firmware/README.md) — מדריך צריבה והפעלה ל-Waveshare ESP32-S3-Zero
