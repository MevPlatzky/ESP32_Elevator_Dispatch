# API Documentation — Smart Elevator Allocation System

מסמך זה מתאר את הממשק הפנימי בפייתון ואת ממשק ה-HTTP+JSON של שרת ההקצאה על ה-ESP32.

---

## 1. Python Internal Interfaces

### `Allocator` (`src/algorithms/base.py`)
```python
class Allocator(ABC):
    @abstractmethod
    def initialize(self, config: SimulationConfig) -> None:
        """Called once before requests start, with building & elevator specs."""

    @abstractmethod
    def allocate(self, request: Request, states: list[ElevatorState]) -> Response:
        """Selects an eligible elevator for the incoming request in real time (Online)."""
```

### `Simulator` Control & Virtual Time (`src/simulator/engine.py`)
```python
class Simulator:
    def reset(self) -> None: ...
    def start(self, requests: list[Request], speed_multiplier: float = 0.0) -> None: ...
    def stop(self) -> None: ...
    def step(self) -> bool: ...
    def get_states(self) -> list[ElevatorState]: ...
    def run(self, requests: list[Request], speed_multiplier: float = 0.0) -> SimulationResult: ...
```
- `speed_multiplier = 0.0`: הרצה מיידית (ללא המתנה, אידיאלי לטסטים ול-Benchmark).
- `speed_multiplier > 0`: זמן וירטואלי מואץ (`1.0`, `5.0`, `10.0`, `100.0`, `1000.0`).

---

## 2. ESP32 HTTP / HTTPS + JSON API (WiFi)

- **Base URL:** `http://<ESP32_IP>:80` (בפיתוח ברשת מקומית) / `https://<ESP32_IP>:443` (יעד להצפנת TLS לקראת הגשה)
- **Content-Type:** `application/json`
- **Authentication:** בשלב הפיתוח — רשת מקומית ללא אימות; בשלב האבטחה — כותרת `Authorization: Bearer <API_TOKEN>` (תגובה `401 Unauthorized` בהיעדר מפתח תקין). ה-`API_TOKEN` נשמר מקומית (למשל בקובץ `.env` המוסתר ב-`.gitignore`) ועובר ברשת רק בתוך ערוץ ה-TLS המוצפן של HTTPS.

### `GET /health`
בדיקת זמינות של ה-ESP32 לפני תחילת הסימולציה.
- **Response `200 OK`:**
```json
{ "status": "ok", "elevators_loaded": 2 }
```

### `POST /config`
נשלח פעם אחת בתחילת הריצה עם ה-`SimulationConfig` המלא (לפי `CONTRACT.md`).
- **Request Body:** אובייקט `SimulationConfig`.
- **Response `200 OK`:**
```json
{ "status": "configured", "elevator_count": 2 }
```
- **Error `400 Bad Request`:** JSON לא תקין או חסרים שדות חובה.

### `POST /allocate`
נשלח בזמן אמת עבור כל `Request`, יחד עם מצב המעליות העדכני (`states`).
- **Request Body:**
```json
{
  "request": {
    "request_id": "R1",
    "time_s": 3.10,
    "src": 0,
    "dst": 7
  },
  "states": [
    {
      "elevator_id": "E1",
      "time_s": 3.10,
      "floor": 0,
      "queue": [],
      "persons": 0,
      "load_kg": 0.0
    }
  ]
}
```
- **Response `200 OK` (`Response` לפי `CONTRACT.md`):**
```json
{
  "request_id": "R1",
  "elevator_id": "E1"
}
```
- **Errors:**
  - `400 Bad Request`: חסרים שדות או ש-`src == dst`.
  - `409 Conflict`: המערכת טרם אותחלה עם `POST /config`.
  - `422 Unprocessable Entity`: אין אף מעלית המשרתת את `src` ו-`dst`.

---

## 3. Limits & Timeouts
- **Timeout בצד הסימולטור:** 500ms לבקשה (עם עד 2 ניסיונות חוזרים).
- **מגבלת זיכרון ב-ESP32:** מתוכנן לתמוך בבניין עד 64 קומות ועד 16 מעליות בזיכרון סטטי/קומפקטי.
