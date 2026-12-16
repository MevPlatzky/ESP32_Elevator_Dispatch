# Software Requirements Specification (SRS) — Smart Elevator Allocation System

## 1. Introduction (מבוא)
מסמך זה מגדיר את הדרישות הפונקציונליות והלא-פונקציונליות של מערכת הקצאת המעליות החכמה, בהתאם לחוזה המשותף [CONTRACT.md](../CONTRACT.md) ולמסמך המטלה.

### הגדרות ומונחים
- **Destination Dispatch:** שיטה שבה הנוסע מזין את קומת היעד מראש לפני הכניסה למעלית.
- **Total Time:** `DROPOFF_time - ASSIGN_time` (זמן המתנה + זמן נסיעה).
- **Seed:** מספר שלם המאתחל את מחולל המספרים האקראיים לשחזור מלא של הרצות.

---

## 2. Overall Description (תיאור כללי)
המערכת מורכבת מחמישה חלקים עיקריים:
1. **Validation & Models** — טעינה ואימות של קונפיגורציית הבניין והבקשות.
2. **Request Generator** — הפקת קובץ `requests.csv` מבוסס זמן ו-`seed`.
3. **Physics Simulator** — סימולציית זמן בדידה/מונחית-אירועים המחשבת תנועה, עצירות וקיבולת.
4. **Allocator (Local / ESP32)** — רכיב החלטה בזמן אמת המחזיר `elevator_id` לכל בקשה.
5. **Web GUI** — ממשק דפדפן מקומי לצפייה בסימולציה ובמדדים.

### אילוצי סביבה
- שפת פיתוח עיקרית (סימולטור, מחולל, בדיקות): Python 3.13+.
- שפת פיתוח לחומרה (ESP32): MicroPython (או C++/Arduino לפי הצורך).
- ממשק משתמש: דפדפן מודרני (HTML/CSS/JS מקומי).
- חומרה חיצונית: ESP32 המתקשר עם המחשב (WiFi / BLE / USB-C).

---

## 3. Specific Requirements (דרישות מפורטות)

### 3.1 Functional Requirements (דרישות פונקציונליות)

| ID | דרישה | עדיפות |
|---|---|---|
| **REQ-01** | המערכת תטען קובץ `SimulationConfig` בפורמט JSON ותוודא התאמה מלאה ל-JSON Schema שב-`CONTRACT.md` (ללא מפתחות נוספים). | Must |
| **REQ-02** | המערכת תאמת את כל 8 הכללים הלוגיים של סעיף 13 ב-`CONTRACT.md` (ייחודיות מזהי מעליות, תת-קבוצת קומות, `initial_floor`, `max >= min`, `min <= mean`, `src != dst`, `lobby_floor`, תקינות `Response`). | Must |
| **REQ-03** | מחולל הבקשות יקבל `SimulationConfig` ומספר בקשות/משך זמן, וייצר `requests.csv` ממוין לפי `time_s` (ובזמן שווה לפי `request_id`) עם שורת הכותרת `request_id,time_s,src,dst`. | Must |
| **REQ-04** | כל בקשה שמייצר המחולל תקיים `src != dst` ותבטיח שקיימת לפחות מעלית אחת המשרתת גם את `src` וגם את `dst`. | Must |
| **REQ-05** | הסימולטור יקרא `SimulationConfig` ו-`requests.csv`, ויעביר לאלגוריתם **בקשה אחת בלבד בכל פעם** בזמן הגעתה (`time_s`) בצירוף מצב המעליות הנוכחי, ללא גישה לבקשות עתידיות (ביצוע Online מחמיר), ויקבל `Response` עם `elevator_id` תקין. | Must |
| **REQ-06** | הסימולטור יחשב את תנועת המעלית לפי המודל הפיזיקלי: תאוצה קבועה, מהירות מרבית והאטה קבועה, כולל פתיחת דלתות, זמן כניסה/יציאה נורמלי (חסום ב-`min`) וסגירת דלתות. | Must |
| **REQ-07** | הסימולטור יאכוף מגבלות קיבולת (`max_persons` ו-`max_weight_kg`); אם מעלית מגיעה מלאה, הנוסע יישאר בקומתו וישלח בקשה חדשה עם `request_id` חדש. | Must |
| **REQ-08** | הסימולטור יפיק קובץ `output.csv` עם הכותרת `request_id,time_s,src,dst,elevator_id,event,floor` ושלוש שורות לכל בקשה שהושלמה (`ASSIGN`, `PICKUP`, `DROPOFF`). | Must |
| **REQ-09** | המערכת תספק לפחות שני אלגוריתמי הקצאה מקומיים: אלגוריתם בסיסי (Baseline) ואלגוריתם חכם הממזער זמן כולל, וכן מתאם רשת השולח בקשות ל-ESP32. | Must |
| **REQ-10** | הסימולטור יתמוך בהרצה מלאה ללא ממשק גרפי (Headless CLI), וכן בממשק Web GUI אופציונלי במבט צד פשוט (מעליות ממוספרות משמאל לימין) עם שליטה במהירות זמן וירטואלי (`1x, 5x, 10x, 100x, 1000x` / מיידי) והצגת מדדי ביצועים. | Must |
| **REQ-11** | ממשק השליטה של הסימולטור יתמוך בפקודות מחזור חיים: אתחול/איפוס (`init`/`reset`), התחלה (`start`), עצירה (`stop`) ותשאול מצב דינמי (`get_state`). | Must |
| **REQ-12** | קושחת החומרה הנפרדת (ESP32, לאחר ההדרכה בכיתה) תאזין לבקשות דרך WiFi / BLE / USB-C, תעדכן מצב ותחזיר `Response` תקין בזמן אמת תחת מגבלות זיכרון החומרה. | Must |

### 3.2 Non-Functional Requirements (דרישות לא-פונקציונליות)

| ID | דרישה | מדד אימות |
|---|---|---|
| **NFR-01** | **דטרמיניסטיות ואקראיות מבודדת:** כל משתנה אקראי (כניסת נוסעים, חסימת דלתות אופציונלית) יוגרל בסימולטור/מחולל בלבד לפי `seed`; האלגוריתם עצמו דטרמיניסטי. הרצה חוזרת עם אותו `config.json` תפיק תוצאה זהה ב-100%. | השוואת קבצים בינארית (byte-for-byte) בשתי הרצות עוקבות. |
| **NFR-02** | **ביצועי סימולציה:** הרצת סימולציה מקומית של 1,000 בקשות על בניין בן 20 קומות ו-4 מעליות תסתיים תוך פחות מ-2 שניות. | מדידת זמן ריצה בטסט אוטומטי. |
| **NFR-03** | **זמן תגובה של ESP32:** בקשת הקצאה בודדת ברשת WiFi מקומית תוחזר תוך פחות מ-100ms (ללא Timeout). | מדידת RTT בבדיקת אינטגרציה. |
| **NFR-04** | **מודולריות:** החלפת האלגוריתם (מקומי <-> ESP32) תתבצע ללא שינוי קוד במנוע הסימולציה. | ממשק `Allocator` מופרד ובדיקות עם Mock. |
| **NFR-05** | **בדיקתיות (Testability):** כיסוי בדיקות אוטומטיות לכל המודולים המרכזיים באמצעות `pytest`. | כל הטסטים עוברים עם 0 כישלונות. |
| **NFR-06** | **אבטחת תקשורת (Security):** בפיתוח תרוץ התקשורת ב-HTTP ברשת מקומית מבודדת; לקראת ההגשה תתווסף תמיכה בהצפנת TLS (HTTPS) ואימות באמצעות API Key / Token כדי לדמות מערכת מבצעית. | תעבורת הרשת מוצפנת ובקשה ללא Token נדחית ב-`401`. |

---

## 4. Appendices — Use Cases & Diagrams

### UML Use Case Diagram
```mermaid
flowchart LR
    User(["User / Researcher"])
    Sim(["Simulator Engine"])
    ESP(["ESP32 Microcontroller"])

    subgraph System ["Smart Elevator System"]
        UC1(["UC-01: Generate Requests"])
        UC2(["UC-02: Run Local Simulation"])
        UC3(["UC-03: Allocate via ESP32"])
        UC4(["UC-04: Visualize in Web GUI"])
        UC5(["UC-05: Compare Algorithms"])
    end

    User --> UC1
    User --> UC2
    User --> UC4
    User --> UC5
    UC2 -.->|uses| UC3
    Sim --> UC3
    UC3 --> ESP
```

### Use Cases

#### UC-01: Generate Requests
- **Actor:** User / Researcher
- **Precondition:** קובץ `config.json` תקין לפי הסכמה.
- **Main Flow:**
  1. המשתמש מריץ את המחולל עם `config.json` ופרמטרי עומס.
  2. המערכת מאמתת את הקונפיגורציה ומאתחלת `Random(seed)`.
  3. המערכת מייצרת בקשות חוקיות וממיינת לפי `time_s`.
  4. המערכת שומרת `requests.csv`.
- **Alternative Flow:**
  - `2a.` הקונפיגורציה לא תקינה: המערכת מדווחת על השגיאה המדויקת ועוצרת בלי לייצר קובץ.
- **Postcondition:** קובץ `requests.csv` תקין ודטרמיניסטי נשמר בדיסק.

#### UC-02: Run Local Simulation
- **Actor:** User / Researcher
- **Precondition:** קיימים `config.json` ו-`requests.csv` תקינים.
- **Main Flow:**
  1. המשתמש בוחר אלגוריתם ומפעיל את הסימולטור.
  2. עבור כל בקשה בזמנה, הסימולטור קורא לאלגוריתם ומקבל `Response`.
  3. הסימולטור מריץ את הפיזיקה של המעליות עד השלמת כל הבקשות.
  4. המערכת כותבת `output.csv` ומדפיסה סיכום מדדים.
- **Alternative Flow:**
  - `3a.` מעלית מגיעה מלאה לקומה: הנוסע לא נכנס, ונוצרת בקשה חדשה עם `request_id` חדש.
- **Postcondition:** `output.csv` מוכן ומדדי הזמן מחושבים.

#### UC-03: Allocate Elevator via ESP32
- **Actor:** Simulator Engine
- **Precondition:** ESP32 מחובר לרשת WiFi וקיבל את קובץ הקונפיגורציה (`POST /config`).
- **Main Flow:**
  1. הסימולטור שולח עדכוני `ElevatorState` (במידת הצורך) ואת ה-`Request` ל-ESP32.
  2. ה-ESP32 מריץ את אלגוריתם ההקצאה ומחזיר `Response` בפורמט JSON.
  3. הסימולטור מאמת שהמעלית משרתת את `src` ו-`dst` וממשיך.
- **Alternative Flow:**
  - `2a.` שגיאת תקשורת או Timeout: הסימולטור מתעד שגיאה ומתריע (או עובר ל-Fallback אם הוגדר).
- **Postcondition:** הבקשה מוקצית למעלית חוקית.

#### UC-04: Visualize Simulation in Web GUI
- **Actor:** User / Researcher
- **Precondition:** שרת ה-Web GUI מופעל ויש `config.json` + `output.csv` (או הרצה חיה).
- **Main Flow:**
  1. המשתמש פותח את הדפדפן בכתובת המקומית.
  2. הממשק טוען את נתוני הבניין והאירועים.
  3. המשתמש מפעיל ניגון (Play/Pause/Speed) וצופה במעליות זזות, דלתות נפתחות ומדדים מתעדכנים.
- **Postcondition:** המשתמש רואה ויזואליזציה מדויקת של הביצועים.

### UML Activity Diagram — Simulation Flow (UC-02)
```mermaid
flowchart TD
    Start([Start]) --> Load[Load & Validate config.json + requests.csv]
    Load --> Valid{Valid?}
    Valid -- No --> Err[Raise ValidationError & Exit] --> End([End])
    Valid -- Yes --> Init[Initialize Elevators & Clock t=0]
    Init --> NextEvt{Pending Events or Requests?}
    NextEvt -- Yes --> ReqTime{Request arrives at t?}
    ReqTime -- Yes --> Alloc[Call Allocator -> get elevator_id]
    Alloc --> LogAssign[Record ASSIGN event]
    LogAssign --> StepPhysics
    ReqTime -- No --> StepPhysics[Advance Physics: move / doors / board]
    StepPhysics --> FullCheck{Elevator full at src?}
    FullCheck -- Yes --> ReReq[Create new Request with new ID]
    ReReq --> NextEvt
    FullCheck -- No --> LogStop[Record PICKUP / DROPOFF events]
    LogStop --> NextEvt
    NextEvt -- No --> WriteOut[Write output.csv & Compute Metrics]
    WriteOut --> End
```
