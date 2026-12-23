# Engineering Design Document (EDD) — Smart Elevator Allocation System

מסמך זה מפרט את המימוש הפנימי של כל רכיב, המודל הפיזיקלי, האלגוריתמים, דיאגרמות הרצף ומצבי המעלית, ומקרי הקצה.

---

## 1. Module & Class Design (תכנון מחלקות מפורט)

### `src/models/`
- `entities.py`: `@dataclass` לכל ישויות החוזה (`SimulationConfig`, `Building`, `BuildingMetadata`, `ElevatorSpec`, `BoardingTimeSpec`, `ElevatorState`, `Request`, `Response`, `OutputEvent`).
- `validator.py`:
  - `validate_config(data: dict) -> SimulationConfig`: מאמת JSON Schema + כללי סעיף 13 (`CONTRACT.md`).
  - `validate_requests(requests: list[Request], config: SimulationConfig) -> None`
  - `validate_response(response: Response, request: Request, config: SimulationConfig) -> None`

### `src/generator/`
- `request_generator.py`:
  - `RequestGenerator(config: SimulationConfig)`
  - `generate(num_requests: int, duration_s: float, pattern: str = "auto") -> list[Request]`
  - `save_requests_csv(requests: list[Request], path: Path) -> None`
  - מתאים את התפלגות הנסיעות ל-`building_type` (למשל `office` = עומס כניסה מהלובי לקומות, `residential` = מעורב).

### `src/simulator/`
- `physics.py`:
  - `travel_time_s(distance_floors: int, max_speed: float, accel: float) -> float`: חישוב זמן נסיעה מדויק.
  - `sample_boarding_time_s(spec: BoardingTimeSpec, rng: random.Random) -> float`: הגרלה נורמלית חסומה ב-`min`.
- `elevator_sim.py`:
  - `SimulatedElevator(spec: ElevatorSpec, rng: random.Random)`: מנהל מצב פיזיקלי, תור עצירות, נוסעים במעלית, משקל, והפקת `ElevatorState`.
- `engine.py`:
  - `Simulator(config: SimulationConfig, allocator: Allocator)`
  - מתודות שליטה במחזור חיים: `reset()`, `start(requests)`, `stop()`, `step()`, `get_states() -> list[ElevatorState]`
  - תמיכה ב**זמן וירטואלי** (`speed_multiplier`: `1.0`, `5.0`, `10.0`, `100.0`, `1000.0`, או `0` = הרצה מיידית ללא המתנה).
  - `run(requests: list[Request]) -> SimulationResult`: מזין **בקשה אחת בכל פעם בזמן אמת (Online)** לאלגוריתם, מריץ את לולאת האירועים ומפיק `output.csv` + מדדים (`avg_wait_s`, `avg_travel_s`, `avg_total_s`).

### `src/algorithms/`
- `base.py`: מחלקה אבסטרקטית `Allocator(ABC)` עם `initialize(config)` ו-`allocate(request, states)`.
- `baseline.py`: `BaselineAllocator` (למשל Nearest / Round-Robin חוקי — משמש כקו בסיס להשוואה).
- `smart.py`: `SmartCostAllocator` — בוחר מעלית הממזערת את תוספת הזמן הכוללת לכל הנוסעים הקיימים + הנוסע החדש.
- `esp32_client.py`: `ESP32HttpAllocator` — שולח `POST /config`, `POST /allocate` עם `Request` + `states` ומחזיר `Response`.

---

## 2. Physics Model (המודל הפיזיקלי)

### תנועה בין קומות (`d = |floor_b - floor_a|` קומות, $d > 0$)
בהינתן מהירות מרבית $v_{\max}$ (קומות/שנייה) ותאוצה/האטה $a$ (קומות/שנייה²):
1. המרחק הדרוש להאצה מ-0 ל-$v_{\max}$ והאטה חזרה ל-0 הוא:
   $$d_{\text{crit}} = \frac{v_{\max}^2}{a}$$
2. **פרופיל משולש ($d < d_{\text{crit}}$):** המעלית לא מגיעה למהירות מרבית; היא מאיצה עד אמצע הדרך ומאטה:
   $$t_{\text{travel}} = 2 \sqrt{\frac{d}{a}}$$
3. **פרופיל טרפזי ($d \ge d_{\text{crit}}$):** האצה ל-$v_{\max}$, שיוט במהירות קבועה, והאטה:
   $$t_{\text{travel}} = \frac{2 v_{\max}}{a} + \frac{d - d_{\text{crit}}}{v_{\max}} = \frac{d}{v_{\max}} + \frac{v_{\max}}{a}$$

### עצירה בקומה
בכל עצירה בקומה:
1. פתיחת דלתות: `door_open_s` (ברגע שהדלתות פתוחות — נרשם אירוע `PICKUP` או `DROPOFF`).
2. ירידת נוסעים שיעדם הוא הקומה הזו + עליית נוסעים הממתינים בקומה זו (כל נוסע אורך `max(min, N(mean, std))` שניות).
3. סגירת דלתות: `door_close_s`.

---

## 3. Allocation Algorithm & Trade-offs (אלגוריתם ההקצאה)
האלגוריתם החכם (`SmartCostAllocator`) מעריך עבור כל מעלית כשרה (שמשרתת את `src` ו-`dst` ולא חורגת מקיבולת):
1. משכפל את תור העצירות המשוער של המעלית.
2. מחפש את מיקומי ההכנסה הטובים ביותר ל-`src` ואחריו ל-`dst` (תוך העדפה לכיוון התנועה הנוכחי — עיקרון LOOK/SCAN + קיבוץ יעדים).
3. מחשב את **עלות הזמן הכוללת**: זמן ההגעה הצפוי של הנוסע החדש (`DROPOFF - ASSIGN`) + העיכוב שנגרם לנוסעים שכבר בתור של אותה מעלית.
4. בוחר במעלית עם העלות המינימלית.

**Trade-off:** חישוב מדויק על תור קטן הוא מהיר מאוד ($O(E \cdot Q^2)$) ומתאים גם ל-ESP32 עם זיכרון מוגבל (ללא צורך בחיפוש אקספוננציאלי).

---

## 4. State Machine & Sequence Diagrams

### State Machine — מחזור חיי מעלית
```mermaid
stateDiagram-v2
    [*] --> Idle: initial_floor
    Idle --> Moving: queue not empty
    Moving --> DoorsOpening: arrived at target floor
    DoorsOpening --> Boarding: after door_open_s
    Boarding --> DoorsClosing: all floor passengers done
    DoorsClosing --> Moving: queue not empty (after door_close_s)
    DoorsClosing --> Idle: queue empty (after door_close_s)
```

### Sequence Diagram — תהליך הקצאת בקשה בודדת
```mermaid
sequenceDiagram
    participant Sim as Simulator
    participant Alg as Allocator (Local / ESP32)
    participant Elev as SimulatedElevator

    Sim->>Elev: get_state(t)
    Elev-->>Sim: ElevatorState
    Sim->>Alg: allocate(Request, states)
    Alg-->>Sim: Response(request_id, elevator_id)
    Sim->>Sim: validate_response() & log ASSIGN
    Sim->>Elev: assign_passenger(Request)
```

---

## 5. Error Handling & Edge Cases (טיפול בשגיאות ומקרי קצה)
- **קובץ JSON לא תקין / מפתח לא מורשה:** זריקת `ValidationError` ברורה המציינת את השדה הבעייתי.
- **מעלית מלאה (`persons >= max_persons` או משקל חורג):** הנוסע לא עולה; הסימולטור יוצר בקשה חדשה (`request_id` חדש, `time_s` נוכחי) ושולח אותה מחדש לאלגוריתם.
- **בקשה של נוסע שיעדה לא זמין באף מעלית:** נתפסת בשלב הוולידציה עוד לפני הסימולציה.
- **ניתוק מ-ESP32 / Timeout:** ניסיון חוזר קצר (Retry) ולאחריו שגיאת תקשורת ברורה (ללא קריסה שקטה).

---

## 6. Simulation Assumptions (הנחות סימולציה — שלב 3)
- **מקטעי נסיעה מחויבים (Committed Segments):** עצירה שמתווספת באמצע תנועה של מעלית מתבצעת לאחר שהמעלית מגיעה ליעד המקטע הנוכחי (`move_to`).
- **קומה מדווחת (`ElevatorState.floor`):** הקומה האחרונה שהמעלית משרתת ועברה בכיוון הנסיעה הנוכחי (מבטיח תאימות חוזה גם למעליות אקספרס).
- **משקל נוסעים:** פרמטר בצד הסימולטור בלבד (`N(75, 12)` ק"ג, חסום במינימום `40` ק"ג), מוגרל מתוך `config.seed`.
- **הוגנות השוואה בין אלגוריתמים:** המשתנה `z ~ N(0, 1)` של זמן הכניסה/יציאה ומשקל הנוסע מוגרלים מראש בעת הטעינה (`load`) עבור כל נוסע, כך שכל אלגוריתם נמדד על אותם נוסעים בדיוק.
- **בקשה חוזרת כשהמעלית מלאה:** אם נוסע לא נכנס בשל מגבלת אנשים/משקל, הוא נשאר בקומה ומוזרק מחדש לתור כבקשה מקוונת חדשה עם מזהה `<original_id>-rN`.
- **תזמון עצירה:** `PICKUP` ו-`DROPOFF` נרשמים ברגע שהדלתות פתוחות לגמרי (אחרי `door_open_s`); משך ה-`BOARDING` (dwell) הוא סכום זמני היציאה והכניסה של כל הנוסעים באותה עצירה (אותו ערך משמש לכניסה וליציאה).
