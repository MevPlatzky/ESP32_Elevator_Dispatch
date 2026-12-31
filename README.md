# Smart Elevator Allocation System (Ex3)

🌐 **English** | **[לקריאה בעברית (Hebrew)](README.he.md)**

![Python](https://img.shields.io/badge/Python-3.13%2B-3776AB?logo=python&logoColor=white)
![MicroPython](https://img.shields.io/badge/ESP32--S3--Zero-MicroPython%20v1.25-00979D?logo=espressif&logoColor=white)
![Tests](https://img.shields.io/badge/pytest-67%20passed-10b981)
![Contract](https://img.shields.io/badge/CONTRACT.md-100%25%20Compliant-8b5cf6)

An end-to-end **real-time (online) Destination Dispatch** smart elevator allocation system built for **Assignment 3 (Ex3)** in *Introduction to Software Engineering (OOP / OOD)* at **Ariel University**.

The system minimizes total passenger trip time (`DROPOFF − ASSIGN`) across arbitrary multi-story buildings by combining:
- A **contract-validated** data layer & deterministic seed-based request generator
- A **discrete-event physics simulator** (constant acceleration/deceleration, doors, stochastic boarding, person & weight capacity limits)
- A **MicroPython-compatible marginal-cost allocator** (`smart_core.py`) running identically on both PC and a physical **Waveshare ESP32-S3-Zero** over WiFi (`HTTP + JSON`)
- An interactive **Web GUI** featuring a 3-tower glass elevator race, live pedestrian visuals, time-of-day city lighting, custom elevator counts (`1–12`), and live ESP32 hardware integration

---

## Live Demo

![Smart Elevator Dispatch System — Web GUI Demo](docs/assets/gui_demo.gif)

### Interactive Web GUI Highlights (`python -m src.gui`)
- **3-Tower Elevator Race:** Compare `Nearest` (Amber), `Round Robin` (Cyan), and `Smart DD` (Violet) side-by-side — or race your physical **ESP32-S3-Zero** (Emerald) over WiFi.
- **Living City Backdrop:** Time-of-day sky & lighting (`Morning Rush`, `Midday`, `Evening Rush`, `Night`) with streetlamps, cars, buses, and walking pedestrians scaling dynamically with traffic load.
- **Generic Building Support:** Ships with 4 contract-compliant buildings (`Office Tower`, `Ariel Express Tower`, `Sunset Residence`, `Ariel Medical Center`), supports dropping any `*.config.json` into `configs/`, and allows overriding elevator count (`1–12`) in Custom Settings.
- **Full Playback Controls:** Virtual time multipliers (`1x`, `5x`, `10x`, `100x`, `1000x`, `Instant`), interactive timeline scrubber, live event log (`ASSIGN / PICKUP / DROPOFF`), ESP32 `/health` indicator, and one-click `output.csv` export.

---

## System Architecture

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

## Benchmark & Hardware Results

### 1. Algorithm Comparison (`configs/tower.config.json`)
Averaged across **20 deterministic scenarios** per load (4 traffic patterns: `up_peak`, `down_peak`, `mixed`, `uniform` × 5 seeds). Lower average total time (`DROPOFF − ASSIGN`) is better.

| Workload | `nearest` | `round_robin` | `smart` | Re-requests (`smart`) | Improvement vs Best Baseline |
|---|---:|---:|---:|---:|---:|
| **300 requests / 30 min** | 81.5s | 71.2s | **53.8s** | 0 | **−24.5%** |
| **600 requests / 30 min** | 216.7s | 213.5s | **92.5s** | 0 | **−57.0%** |

```mermaid
xychart-beta
    title "Average Total Trip Time (seconds) — Lower is Better"
    x-axis ["300 reqs (Normal)", "600 reqs (Heavy)"]
    y-axis "Avg Total Time (s)" 0 --> 240
    bar "Nearest" [81.5, 216.7]
    bar "Round Robin" [71.2, 213.5]
    bar "Smart DD" [53.8, 92.5]
```

### 2. Physical Hardware Verification — Waveshare ESP32-S3-Zero (WiFi)
Verified end-to-end on a physical **ESP32-S3-Zero** (MicroPython `v1.25.0`, 4MB Flash, 2MB PSRAM, 240MHz) running `esp32/firmware/main.py` + `smart_core.py` in SoftAP mode (`http://192.168.4.1`) against `configs/example.config.json` and `data/example_requests.csv` (**111 real-time `/allocate` HTTP+JSON calls** including re-requests):

| Metric | Measured on ESP32-S3-Zero | Requirement (`SRS`) | Status |
|---|---|---|---|
| Average RTT latency | **38.1 ms** | `< 100 ms` (NFR-03) | Pass |
| 95th percentile RTT (p95) | **53.1 ms** | `< 100 ms` | Pass |
| Maximum RTT | **57.6 ms** | `< 500 ms` (Timeout) | Pass |
| Total wall time (111 calls) | **4.31 s** | — | Pass |
| `output_esp32.csv` vs `output_smart.csv` | **100% byte-for-byte identical** | Determinism (NFR-01) | Pass |

#### ESP32 HTTP+JSON API Quick Reference ([docs/05_API.md](docs/05_API.md))
- `GET /health` → `{"status": "ok", "elevators_loaded": 2}`
- `POST /config` → Sends full `SimulationConfig` once at simulation start (`200 OK` / `400 Bad Request`)
- `POST /allocate` → Sends `{"request": {...}, "states": [...]}` in real time; returns `{"request_id": "R1", "elevator_id": "E1"}` (`200` / `400` / `401` / `409` / `422`)
- Optional `Authorization: Bearer <API_TOKEN>` authentication (`401 Unauthorized` when invalid)

---

## Quick Start

### 1. Install & Run Full Test Suite (`pytest`)
```powershell
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
pytest
```

### 2. Launch the Web GUI
```powershell
python -m src.gui
# Opens automatically at http://127.0.0.1:8000
```

### 3. Headless CLI (Generator, Simulator, Benchmark)
```powershell
# Generate deterministic requests.csv from any SimulationConfig JSON
python -m src.generator --config configs/example.config.json --num 100 --duration 600 --pattern up_peak --out data/requests.csv

# Run headless simulation with SmartCostAllocator
python -m src.simulator --config configs/example.config.json --requests data/example_requests.csv --algo smart --out data/output_smart.csv

# Run full multi-seed, multi-pattern benchmark
python -m src.benchmark --config configs/tower.config.json --num 300 --out data/benchmark.csv
```

### 4. Run Against Physical ESP32-S3-Zero over WiFi
See the step-by-step MicroPython flashing & deployment guide in [esp32/firmware/README.md](esp32/firmware/README.md).
```powershell
# Connect PC WiFi to ESP32-Elevator (SoftAP IP: 192.168.4.1), then run:
python -m src.simulator --config configs/example.config.json --requests data/example_requests.csv --algo esp32 --esp32-url http://192.168.4.1 --out data/output_esp32.csv
```

---

## Assignment Compliance Matrix (Ex3 — All 12 ToDo Items)

| # | Ex3 Requirement | Implementation & Evidence | Status |
|---|---|---|---|
| 1 | Construct a repository | Modular structure, `.gitignore`, `pytest.ini`, `requirements.txt` | Done |
| 2 | Define the optimization problem | Formal mathematical model in [docs/04_EDD.md](docs/04_EDD.md) §3 | Done |
| 3 | High-level design (PC + ESP32) | [docs/03_SDD.md](docs/03_SDD.md) & [docs/05_API.md](docs/05_API.md) | Done |
| 4 | Low-level design (classes & methods) | [docs/04_EDD.md](docs/04_EDD.md) & `src/` modules | Done |
| 5 | Design the allocation method | `SmartCostAllocator` + MicroPython `smart_core.py` (`nearest`, `round_robin` baselines) | Done |
| 6 | Simulation parameters in JSON | [CONTRACT.md](CONTRACT.md), JSON Schema & all 8 §13 rules in `src/models/` | Done |
| 7 | Time-based requests & auto-generator | Deterministic `RequestGenerator` in `src/generator/` | Done |
| 8 | Complete Building Simulation + GUI | Physics `Simulator` (`src/simulator/`) + 3-Tower Web GUI (`src/gui/`) | Done |
| 9 | Define a testing strategy | [docs/06_STP_STD.md](docs/06_STP_STD.md) + 67 automated `pytest` tests (`tests/`) | Done |
| 10 | Simulator `output.csv` format | Contract-compliant `ASSIGN / PICKUP / DROPOFF` + re-request metrics | Done |
| 11 | ESP32 microcontroller over WiFi | `esp32/firmware/` + `ESP32HttpAllocator` verified on ESP32-S3-Zero | Done |
| 12 | Conclude & summarize results | [docs/07_REPORT.md](docs/07_REPORT.md) + Benchmark & Hardware metrics | Done |

---

## Project Structure

```text
ESP32_Elevator_Dispatch/
├── README.md                         # Project overview, demo, benchmarks & quick start
├── CONTRACT.md                       # Shared class JSON & CSV contract (Schema + §13 rules)
├── pytest.ini                        # Pytest configuration (pythonpath = .)
├── requirements.txt                  # Python dependencies (jsonschema, requests, pytest)
├── configs/                          # JSON Schema + 4 building configs (office, express, residential, hospital)
├── data/                             # Sample requests, simulation outputs & benchmark CSVs
├── docs/                             # Engineering docs (SOW, SRS, SDD, EDD, API, STP/STD, REPORT, TODO)
│   └── assets/gui_demo.gif           # Web GUI animated showcase
├── esp32/firmware/                   # MicroPython firmware for ESP32-S3-Zero (HTTP+JSON, SoftAP/STA, RGB LED)
├── src/
│   ├── models/                       # Dataclasses, JSON Schema + §13 validator, CSV I/O
│   ├── generator/                    # Seed-deterministic traffic request generator
│   ├── simulator/                    # Discrete-event physics engine, elevator state machine & metrics
│   ├── algorithms/                   # Allocator ABC, nearest, round_robin, smart + smart_core, ESP32HttpAllocator
│   ├── gui/                          # Local HTTP server + 3-Tower Canvas & living city Web GUI
│   └── benchmark.py                  # Multi-seed, multi-pattern benchmark harness
└── tests/                            # 67 automated unit & integration tests (models, physics, sim, smart, ESP32, GUI)
```

---

## Engineering Documentation

- [CONTRACT.md](CONTRACT.md) — Shared JSON Schema, `requests.csv`, `output.csv`, and §13 validation rules
- [docs/01_SOW.md](docs/01_SOW.md) — Statement of Work, deliverables & acceptance criteria
- [docs/02_SRS.md](docs/02_SRS.md) — Software Requirements Specification, Use Cases & activity diagrams
- [docs/03_SDD.md](docs/03_SDD.md) — System Design Document & deployment architecture
- [docs/04_EDD.md](docs/04_EDD.md) — Engineering Design Document (formal optimization model, kinematics, algorithms)
- [docs/05_API.md](docs/05_API.md) — Python `Allocator` interface & ESP32 HTTP+JSON API specification
- [docs/06_STP_STD.md](docs/06_STP_STD.md) — Software Test Plan, Test Descriptions & Traceability Matrix
- [docs/07_REPORT.md](docs/07_REPORT.md) — Final Report, benchmark analysis & ESP32-S3-Zero hardware verification
- [docs/TODO.md](docs/TODO.md) — Project checklist across all 12 Ex3 tasks
- [esp32/firmware/README.md](esp32/firmware/README.md) — Waveshare ESP32-S3-Zero MicroPython flashing & WiFi guide
