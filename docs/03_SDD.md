# System Design Document (SDD) — Smart Elevator Allocation System

## 1. Context (הקשר המערכת)
המערכת מקבלת הגדרות בניין ומעליות (`config.json`), מייצרת או קוראת בקשות נוסעים (`requests.csv`), מריצה סימולציה פיזיקלית בשיתוף אלגוריתם הקצאה (מקומי או על גבי ESP32), ומפיקה פלט אירועים (`output.csv`) המוצג ב-Web GUI.

---

## 2. Decomposition (פירוק לרכיבים)
```mermaid
flowchart LR
    Gen["Request Generator\n(src/generator)"] -->|requests.csv| Sim["Physics Simulator\n(src/simulator)"]
    Cfg["Config & Validator\n(src/models)"] --> Gen
    Cfg --> Sim

    Sim <-->|Allocator Interface\nRequest / Response / State| Alg["Local Allocators\n(src/algorithms)"]
    Sim <-->|HTTP + JSON over WiFi| ESP["ESP32 Firmware\n(esp32/firmware)"]

    Sim -->|output.csv| GUI["Web GUI Server & UI\n(src/gui)"]
    Cfg --> GUI
```

| רכיב | תיקייה | אחריות |
|---|---|---|
| **Models & Validation** | `src/models/` | ייצוג ישויות (`Building`, `Elevator`, `Request`, `Response`, `ElevatorState`) ואימות מול `CONTRACT.md` |
| **Generator** | `src/generator/` | מחולל בקשות דטרמיניסטי (`seed`) בהתאם למבנה הבניין |
| **Simulator** | `src/simulator/` | מנוע פיזיקה (תנועה, דלתות, קיבולת), ניהול אירועים, יצירת `output.csv` וחישוב מדדים |
| **Algorithms** | `src/algorithms/` | ממשק `Allocator` מופשט, מימוש Baseline, מימוש חכם, ומתאם `ESP32HttpAllocator` |
| **Web GUI** | `src/gui/` | שרת HTTP מקומי + דף HTML/JS אינטראקטיבי להצגת מעליות ומדדים |
| **ESP32 Firmware** | `esp32/firmware/` | שרת HTTP על ESP32 המריץ את אלגוריתם ההקצאה בזמן אמת |

---

## 3. Interfaces (ממשקים מרכזיים)
1. **ממשק פנימי (Python OOP):** מחלקת הבסיס `Allocator` מגדירה:
   - `initialize(config: SimulationConfig) -> None`
   - `allocate(request: Request, states: list[ElevatorState]) -> Response`
2. **ממשק חיצוני (ESP32 WiFi HTTP):** העברת JSON זהה לחוזה `CONTRACT.md` (פירוט מלא ב-`docs/05_API.md`).
3. **ממשק קבצים:** `config.json`, `requests.csv`, `output.csv` לפי `CONTRACT.md`.

---

## 4. Data & Entities (ישויות מידע עיקריות)
```mermaid
classDiagram
    class SimulationConfig {
        +int seed
        +Building building
    }
    class Building {
        +str name
        +Floors floors
        +BuildingMetadata metadata
        +list~ElevatorSpec~ elevators
    }
    class ElevatorSpec {
        +str id
        +Floors floors
        +int initial_floor
        +float max_weight_kg
        +int max_persons
        +float door_open_s
        +float door_close_s
        +float max_speed_floors_per_s
        +float acceleration_floors_per_s2
        +BoardingTimeSpec boarding_time_s
    }
    class Request {
        +str request_id
        +float time_s
        +int src
        +int dst
    }
    class Response {
        +str request_id
        +str elevator_id
    }
    class ElevatorState {
        +str elevator_id
        +float time_s
        +int floor
        +list~int~ queue
        +int persons
        +float load_kg
    }

    SimulationConfig *-- Building
    Building *-- ElevatorSpec
```

---

## 5. Deployment (פריסה)
```mermaid
flowchart TB
    subgraph PC ["Host PC (Python 3.13)"]
        SIM["Simulator + Generator"]
        WEB["Local Web GUI (http://localhost:8000)"]
        SIM --> WEB
    end

    subgraph MCU ["ESP32 (WiFi LAN)"]
        FW["Allocation HTTP/HTTPS Server (:80 / :443)"]
    end

    SIM <-->|"HTTP/HTTPS + JSON (WiFi)"| FW
```

---

## 6. Architecture Rationale (החלטות תכנון וחלופות)
- **הפרדת ממשק `Allocator` (Strategy Pattern) והרצת Online:** מאפשרת להריץ את אותו סימולטור בדיוק מול אלגוריתם מקומי, מול ESP32 אמיתי (WiFi / BLE / USB-C לפי ההדרכה בכיתה), או מול Mock בטסטים — בלי לשנות שורה בסימולטור, ותוך אכיפת ביצוע Online מחמיר (האלגוריתם מקבל רק את הבקשה הנוכחית ומצב המעליות העדכני, ללא גישה לבקשות עתידיות).
- **הרצה מנותקת ממשק (Headless-first) + זמן וירטואלי:** הסימולטור עצמאי לגמרי ורץ גם מהטרמינל במהירויות וירטואליות מואצות (`1x` עד `1000x` או מיידי).
- **Web GUI מקומי אופציונלי:** מבט צד דו-ממדי פשוט (מעליות ממוספרות משמאל לימין, ללא 3D) שמתחבר לנתוני הסימולטור.
