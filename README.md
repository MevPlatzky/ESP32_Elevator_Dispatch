# Smart Elevator Allocation System (Ex3)

מערכת מקצה לקצה לתכנון, סימולציה והקצאה חכמה של מעליות בשיטת **Destination Dispatch**, הכוללת סימולטור פיזיקלי בפייתון, ממשק דפדפן (Web GUI), והרצת אלגוריתם ההקצאה על מיקרו-בקר **ESP32** דרך WiFi.

---

## Quick Start (התקנה והרצה)

> הדרישות והפקודות יעודכנו עם התקדמות שלבי הפיתוח.

```bash
# 1. יצירת סביבה וירטואלית והתקנת תלויות
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt

# 2. הרצת בדיקות
pytest
```

---

## Project Structure (מבנה הפרויקט)

```text
ESP32_Elevator_Dispatch/
├── README.md                  # מדריך הפרויקט
├── CONTRACT.md                # חוזה ה-JSON וה-CSV המשותף
├── pytest.ini                 # הגדרות הרצת pytest
├── docs/                      # מסמכי הנדסת תוכנה (00_ASSIGNMENT, SOW, SRS, SDD, EDD, API, STP/STD, TODO)
├── configs/                   # קובצי קונפיגורציה לדוגמה (config.json)
├── data/                      # פלטי סימולציה ובקשות (requests.csv, output.csv)
├── src/
│   ├── models/                # ישויות נתונים וולידציה מול CONTRACT.md
│   ├── generator/             # מחולל בקשות דטרמיניסטי (seed)
│   ├── simulator/             # מנוע סימולציה פיזיקלי וחישוב מדדים
│   ├── algorithms/            # ממשק Allocator, אלגוריתמים מקומיים ולקוח ESP32
│   └── gui/                   # ממשק Web GUI מקומי בדפדפן
├── esp32/firmware/            # קושחה ל-ESP32 (שרת HTTP + JSON מעל WiFi)
└── tests/                     # בדיקות אוטומטיות (pytest)
```

---

## Engineering Documentation (מסמכי תכנון)

כלל מסמכי האפיון, הארכיטקטורה והבדיקות נמצאים בתיקיית `docs/`:
- [00_ASSIGNMENT.md](docs/00_ASSIGNMENT.md) — מסמך המטלה המקורי (Ex3) ו-12 סעיפי ה-ToDo
- [01_SOW.md](docs/01_SOW.md) — היקף עבודה, תוצרים ואבני דרך
- [02_SRS.md](docs/02_SRS.md) — דרישות מערכת, Use Cases ודיאגרמות פעילות
- [03_SDD.md](docs/03_SDD.md) — ארכיטקטורת מערכת, רכיבים ופריסה
- [04_EDD.md](docs/04_EDD.md) — תכנון מפורט, נוסחאות פיזיקה, אלגוריתם ודיאגרמות רצף
- [05_API.md](docs/05_API.md) — ממשק Python וממשק HTTP+JSON ל-ESP32
- [06_STP_STD.md](docs/06_STP_STD.md) — תוכנית בדיקות, תרחישים ומטריצת עקיבות
- [TODO.md](docs/TODO.md) — מצב הפרויקט מול המטלה ורשימת משימות
