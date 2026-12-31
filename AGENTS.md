---
description: "Permanent instructions for the Antigravity agent for Ex3 (Smart Elevator Allocation System)"
---

# Agent Instructions — Smart Elevator Allocation System (Ex3)

## 1. Language & Communication
- **Always communicate with the user in Hebrew** in every response, explanation, plan, and progress update.
- Keep technical terms, file names, class names, commands, and JSON/CSV fields in English as they appear in the codebase and contract.
- Keep explanations clear, concise, and well-structured, and inform the user before making substantial changes.

## 2. Project Context & Sources of Truth
This project is **Assignment 3 (Ex3)** for Introduction to Software Engineering (OOP/OOD, Ariel University): an end-to-end real-time (online) **Destination Dispatch** smart elevator allocation system designed to minimize total trip time (`DROPOFF - ASSIGN`).

Before any code change or feature addition, always rely on the project documents as the single source of truth:
- `docs/00_ASSIGNMENT.md` — Original Ex3 assignment specification and 12 ToDo items.
- `CONTRACT.md` — Mandatory shared class contract (JSON Schema, `requests.csv` & `output.csv` formats, and the 8 validation rules in §13).
- `docs/01_SOW.md` — Scope of work, deliverables, and acceptance criteria.
- `docs/02_SRS.md` — Functional and non-functional requirements.
- `docs/03_SDD.md` and `docs/04_EDD.md` — Architecture, physics model, and detailed design.
- `docs/05_API.md` — Python `Allocator` interface and ESP32 HTTP+JSON API.
- `docs/06_STP_STD.md` — Test plan and test cases.

## 3. Mandatory Working Rules
1. **Strict `CONTRACT.md` Compliance:** Never add keys outside the schema (`additionalProperties: false`), and enforce all 8 rules in §13 along with exact CSV formats.
2. **Full Determinism:** Every random draw must depend solely on `seed` so identical runs produce 100% identical outputs.
3. **ESP32 (MicroPython) Compatibility:** Keep `src/algorithms/smart_core.py` free of external dependencies and heavy libraries so the exact same core runs on both PC and ESP32 under memory constraints.
4. **Automated Testing:** After every code change, run `pytest` (using the project's `.venv` when available) and verify 100% pass rate; add unit/integration tests for every new component.
5. **Git Safety:** Never run `git commit`, `git push`, or rewrite Git history without explicit user approval. Do not overwrite working code without a clear reason and explanation.
6. **Security & Secrets:** Never store WiFi credentials or `API_TOKEN` in Git-tracked files — use `.env` or a local config file excluded via `.gitignore`.

## 4. Current Status & Roadmap
- **Completed (Phases 1–4):** Engineering documentation (`docs/01`–`06`), data models & contract validation (`src/models/`), deterministic request generator (`src/generator/`), discrete-event physics simulator & metrics (`src/simulator/`), baseline & smart allocators including MicroPython-compatible core & benchmark harness (`src/algorithms/`, `src/benchmark.py`), and unit tests (`tests/`).
- **Remaining:**
  1. **Web GUI (`src/gui/`)** — Local browser interface to run simulations, visualize elevator motion in real-time/accelerated mode, and display live metrics.
  2. **ESP32 (`esp32/firmware/` + `src/algorithms/` client)** — ESP32 firmware (WiFi HTTP+JSON server per `docs/05_API.md`) + Python `Allocator` client adapter connecting to it.
  3. **Integration & E2E Tests** — Tests for the GUI and ESP32 communication (including mocked server and real hardware runs).
  4. **Final Report (`docs/07_REPORT.md`)** — Assignment summary, benchmark results, and algorithm comparison.
