# מדריך התקנה והרצה — Waveshare ESP32-S3-Zero (MicroPython)

תיקייה זו מכילה את הקושחה שרצה על ה-**ESP32-S3-Zero** ומממשת את שרת ה-HTTP+JSON של אלגוריתם ההקצאה החכם (`smart_core.py`) לפי [docs/05_API.md](../../docs/05_API.md).

---

## 1. דרישות מקדימות
- לוח **Waveshare ESP32-S3-Zero** + כבל USB-C להעברת נתונים (לא כבל טעינה בלבד).
- רשת WiFi בתדר **2.4GHz** (ה-ESP32-S3 לא תומך ב-5GHz; אפשר גם Hotspot מהטלפון על 2.4GHz).
- תוכנת **Thonny** (הכי נוחה למתחילים) או `esptool` + `mpremote` בפייתון.

---

## 2. צריבת MicroPython על ESP32-S3-Zero (חד-פעמי)

1. הורד את קובץ ה-`.bin` העדכני עבור **ESP32-S3** מאתר MicroPython הרשמי:
   `https://micropython.org/download/ESP32_GENERIC_S3/`
2. חבר את ה-ESP32-S3-Zero למחשב עם USB-C.
   - אם הלוח לא מזוהה כ-COM Port, הכנס אותו ל-**Download Mode**: החזק את כפתור **BOOT**, לחץ ושחרר **RESET**, ואז שחרר **BOOT**.
3. פתח **Thonny** -> `Tools` -> `Options` -> `Interpreter`:
   - בחר `MicroPython (ESP32)`.
   - לחץ `Install or update MicroPython (esptool)`, בחר את ה-COM Port ואת קובץ ה-`.bin` שהורדת, ולחץ `Install`.
   - בסיום, לחץ **RESET** בלוח.

---

## 3. הגדרת WiFi והעלאת הקבצים ללוח

1. צור עותק מקומי של קובץ ההגדרות (קובץ זה מוחרג מ-Git):
   ```powershell
   copy esp32\firmware\wifi_config.example.py esp32\firmware\wifi_config.py
   ```
2. ערוך את `esp32/firmware/wifi_config.py`:
   - **מצב SoftAP מומלץ להצגה בכיתה (`WIFI_MODE = "ap"`):** ה-ESP32 יוצר בעצמו רשת WiFi (`ESP32-Elevator` / `elevator123`) בכתובת קבועה **`http://192.168.4.1`** (ללא צורך בראוטר וללא חסימת Client Isolation).
   - **מצב ראוטר (`WIFI_MODE = "sta"`):** הכנס `WIFI_SSID` ו-`WIFI_PASSWORD` של רשת **2.4GHz** (ראוטר ביתי או Windows Mobile Hotspot).
3. העלה לתיקיית השורש (`/`) של ה-ESP32-S3-Zero (דרך **Thonny** או `mpremote`) את **4 הקבצים הבאים**:
   - `src/algorithms/smart_core.py` -> `/smart_core.py`
   - `esp32/firmware/allocator_service.py` -> `/allocator_service.py`
   - `esp32/firmware/wifi_config.py` -> `/wifi_config.py`
   - `esp32/firmware/main.py` -> `/main.py`

---

## 4. הפעלה ובדיקת חיבור

1. לחץ **RESET** בלוח (או הרץ את `main.py` מתוך Thonny).
2. צבע הנורית המובנית (GPIO21) על ה-ESP32-S3-Zero יראה את המצב:
   - 🔵 **כחול:** מתחבר ל-WiFi.
   - 🟢 **ירוק:** מחובר ומוכן לקבל בקשות.
   - 🟡 **צהוב:** טוען קונפיגורציה (`POST /config`).
   - 🩵 **טורקיז:** מחשב הקצאה (`POST /allocate`).
   - 🔴 **אדום:** שגיאת WiFi או שגיאה פנימית.
3. ב-Shell של Thonny תופיע שורה כמו:
   ```text
   WiFi connected! ESP32 IP: 192.168.1.42
   Smart Elevator ESP32 server listening on http://192.168.1.42:80
   ```
4. ודא שהמחשב מחובר לאותה רשת WiFi, והרץ מהמחשב:
   ```powershell
   .\.venv\Scripts\python.exe -m src.simulator --config configs/example.config.json --requests data/example_requests.csv --algo esp32 --esp32-url http://192.168.1.42 --out data/output_esp32.csv
   ```
   *(אם הגדרת `API_TOKEN` ב-`wifi_config.py`, הוסף `--esp32-token <YOUR_TOKEN>`).*
