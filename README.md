# Smart Elevator Allocation System (Ex3)

![Python](https://img.shields.io/badge/Python-3.13%2B-3776AB?logo=python&logoColor=white)
![MicroPython](https://img.shields.io/badge/ESP32--S3--Zero-MicroPython%20v1.25-00979D?logo=espressif&logoColor=white)
![Tests](https://img.shields.io/badge/pytest-66%20passed-10b981)
![Contract](https://img.shields.io/badge/CONTRACT.md-100%25%20Compliant-8b5cf6)

מערכת הנדסית מקצה לקצה לתכנון, סימולציה והקצאה חכמה של מעליות בשיטת **Destination Dispatch** בזמן אמת (Online) — למזעור הזמן הכולל של הנוסעים (`DROPOFF - ASSIGN`).  
הפרויקט פותח במסגרת **מטלה 3 (Ex3)** בקורס *מבוא להנדסת תוכנה (OOP / OOD)* באוניברסיטת אריאל, ומשלב סימולטור פיזיקלי בפייתון, ממשק Web GUI חי, והרצת אלגוריתם ההקצאה על מיקרו-בקר פיזי **Waveshare ESP32-S3-Zero** מעל WiFi.

---

## 🎬 Visual Showcase (הדגמת המערכת)

> **טיפ להגשה ב-GitHub:** ניתן להקליט GIF קצר (10 שניות עם Win+Shift+R / ScreenToGif) של מרוץ 3 המגדלים ב-Web GUI או של נורית ה-ESP32-S3-Zero המהבהבת בזמן ההקצאה, לשמור אותו כ-`docs/assets/demo.gif`, ולבטל את ההערה בשורה למטה:
> <!-- ![Smart Elevator 3-Tower Race Demo](docs/assets/demo.gif) -->

### מה כולל ממשק ה-Web GUI (`python -m src.gui`)
- **מרוץ 3 מגדלי זכוכית במקביל (Elevator Race):** השוואה חיה של `Nearest` (כתום) מול `Round Robin` (טורקיז) מול `Smart DD` (סגול) — או הרצה חיה מול ה-**ESP32-S3-Zero** הפיזי (ירוק)!
- **סצנת רחוב דינמית לפי שעת היום והעומס:** שמיים ותאורה משתנים (בוקר / צהריים / שקיעה / לילה עם כוכבים ופנסי רחוב), מכוניות, אוטובוסים והולכי רגל שצפיפותם משתנה לפי העומס (`Light` עד `Stress`).
- **תצוגת פירים ודמויות נוסעים:** נוסעים ממתינים במסדרונות הקומות ונראים בתוך תאי הזכוכית המוארים של המעליות, שליטה במהירות (`1x`, `5x`, `10x`, `100x`, `1000x`, `Instant`), סרגל ציר זמן וייצוא `output.csv`.
- **גנרי לחלוטין (4 בניינים מוכנים + תמיכה בכל `config.json`):** מגדל משרדים (`tower`), מגדל אקספרס (`example`), מגדל מגורים (`residential`) ובית חולים (`hospital`).

---

## 🏗 System Architecture (ארכיטקטורת המערכת)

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

## 📊 Key Results (תוצאות Benchmark וחומרה)

### השוואת אלגוריתמים (`configs/tower.config.json`, ממוצע של 20 הרצות: 4 דפוסי תנועה × 5 seeds)

| עומס | `nearest` (זמן כולל) | `round_robin` (זמן כולל) | `smart` (זמן כולל) | שיפור `smart` מול הבסיס הטוב |
|---|---:|---:|---:|---:|
| **300 בקשות / 30 דקות** | 81.5s | 71.2s | **53.8s** | **-24.5%** (0 re-requests) |
| **600 בקשות / 30 דקות** | 216.7s | 213.5s | **92.5s** | **-57.0%** |

### אימות חומרה על Waveshare ESP32-S3-Zero (WiFi SoftAP `192.168.4.1`)
- **111 קריאות `/allocate` בזמן אמת** הושלמו תוך **`4.31` שניות**.
- **זמן תגובה ממוצע (RTT):** **`38.1ms`** (אחוזון 95: `53.1ms`, מקסימום: `57.6ms` << דרישת `500ms`).
- **דיוק ודטרמיניסטיות:** **התאמה של 100% בייט-לבייט** בין `data/output_esp32.csv` (מהמיקרו-בקר) לבין `data/output_smart.csv` (מהמחשב).

---

## 🚀 Quick Start (התקנה והרצה)

### 1. הקמת סביבה והרצת כל הבדיקות (`pytest`)
```powershell
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
pytest
```

### 2. הפעלת ה-Web GUI בדפדפן
```powershell
python -m src.gui
# נפתח אוטומטית על http://127.0.0.1:8000
```

### 3. הפעלת כלי ה-CLI (מחולל, סימולטור, Benchmark)
```powershell
# יצירת קובץ בקשות דטרמיניסטי (seed)
python -m src.generator --config configs/example.config.json --num 100 --duration 600 --pattern up_peak --out data/requests.csv

# הרצת סימולציה Headless עם האלגוריתם החכם
python -m src.simulator --config configs/example.config.json --requests data/example_requests.csv --algo smart --out data/output_smart.csv

# הרצת Benchmark מלא (4 דפוסים x 5 seeds)
python -m src.benchmark --config configs/tower.config.json --num 300 --out data/benchmark.csv
```

### 4. הרצה מול ה-ESP32-S3-Zero הפיזי דרך WiFi
> מדריך צריבה והעלאה מלא נמצא ב-[esp32/firmware/README.md](esp32/firmware/README.md).
```powershell
# לאחר חיבור המחשב ל-WiFi של הלוח (ESP32-Elevator -> 192.168.4.1):
python -m src.simulator --config configs/example.config.json --requests data/example_requests.csv --algo esp32 --esp32-url http://192.168.4.1 --out data/output_esp32.csv
```

---

## 📁 Project Structure (מבנה הפרויקט)

```text
ESP32_Elevator_Dispatch/
├── README.md                         # מדריך הפרויקט ותקציר תוצאות
├── CONTRACT.md                       # החוזה הכיתתי המחייב (JSON Schema + CSV + §13)
├── pytest.ini                        # הגדרות הרצת pytest
├── requirements.txt                  # תלויות Python (jsonschema, requests, pytest)
├── configs/                          # קובצי סכמה ובניינים לדוגמה (office, express, residential, hospital)
├── data/                             # קובצי בקשות, פלטים ותוצאות benchmark
├── docs/                             # מסמכי הנדסת תוכנה מלאים (SOW, SRS, SDD, EDD, API, STP/STD, REPORT, TODO)
├── esp32/firmware/                   # קושחת MicroPython ל-ESP32-S3-Zero (HTTP+JSON, SoftAP/STA, LED)
├── src/
│   ├── models/                       # ישויות נתונים, ולידציית Schema + 8 כללי §13, וקריאת/כתיבת CSV
│   ├── generator/                    # מחולל בקשות דטרמיניסטי מבוסס seed
│   ├── simulator/                    # מנוע סימולציה פיזיקלי (תאוצה/מהירות/דלתות/משקל) ומדדים
│   ├── algorithms/                   # ממשק Allocator, nearest, round_robin, smart + smart_core, ו-ESP32HttpAllocator
│   ├── gui/                          # שרת Web GUI מקומי (HTTP + HTML5 Canvas + סצנת רחוב חיה)
│   └── benchmark.py                  # כלי השוואת אלגוריתמים רב-תרחישי
└── tests/                            # 66 בדיקות אוטומטיות (Unit + Integration + Mock ESP32 + GUI)
```

---

## 📚 Engineering Documentation (מסמכי הפרויקט)

- [CONTRACT.md](CONTRACT.md) — החוזה המשותף (JSON Schema, `requests.csv`, `output.csv`, ו-8 כללי §13)
- [docs/01_SOW.md](docs/01_SOW.md) — היקף עבודה, תוצרים ואבני דרך
- [docs/02_SRS.md](docs/02_SRS.md) — דרישות פונקציונליות ולא-פונקציונליות, Use Cases ודיאגרמות פעילות
- [docs/03_SDD.md](docs/03_SDD.md) — ארכיטקטורת מערכת, רכיבים ופריסה
- [docs/04_EDD.md](docs/04_EDD.md) — תכנון מפורט, ניסוח מתמטי פורמלי, נוסחאות פיזיקה ואלגוריתם
- [docs/05_API.md](docs/05_API.md) — ממשק Python (`Allocator`) וממשק HTTP+JSON ל-ESP32
- [docs/06_STP_STD.md](docs/06_STP_STD.md) — תוכנית בדיקות, תרחישים ומטריצת עקיבות
- [docs/07_REPORT.md](docs/07_REPORT.md) — **דוח מסכם**, ניתוח תוצאות Benchmark ואימות חומרת ESP32-S3-Zero
- [docs/TODO.md](docs/TODO.md) — טבלת מעקב השלמת כל 12 סעיפי המטלה
- [esp32/firmware/README.md](esp32/firmware/README.md) — מדריך צריבה והפעלה ל-Waveshare ESP32-S3-Zero
