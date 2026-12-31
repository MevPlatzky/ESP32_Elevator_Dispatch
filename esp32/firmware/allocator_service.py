# MicroPython- and CPython-compatible stateful HTTP allocator service.
# Runs identically on ESP32-S3-Zero (MicroPython) and in PC mock-server tests.
try:
    import smart_core
except ImportError:
    from src.algorithms import smart_core


def _parse_floors(raw):
    if isinstance(raw, dict):
        if "min" not in raw or "max" not in raw:
            return None
        lo = int(raw["min"])
        hi = int(raw["max"])
        if hi < lo:
            return None
        return set(range(lo, hi + 1))
    if isinstance(raw, list) and len(raw) > 0:
        return set(int(f) for f in raw)
    return None


class ElevatorAllocatorService:
    """Stateful SmartCostAllocator wrapper implementing docs/05_API.md endpoints."""

    def __init__(self, overflow_penalty=120.0):
        self.overflow_penalty = float(overflow_penalty)
        self.configured = False
        self.elevator_ids = []
        self.floors = {}
        self.params = {}
        self.assigned = {}

    def handle_health(self):
        return 200, {
            "status": "ok",
            "elevators_loaded": len(self.elevator_ids),
        }

    def handle_config(self, payload):
        if not isinstance(payload, dict):
            return 400, {"error": "Config payload must be a JSON object."}
        building = payload.get("building")
        if not isinstance(building, dict):
            return 400, {"error": "Missing or invalid 'building' object."}
        raw_elevators = building.get("elevators")
        if not isinstance(raw_elevators, list) or len(raw_elevators) == 0:
            return 400, {"error": "Missing or empty 'building.elevators' list."}

        new_ids = []
        new_floors = {}
        new_params = {}
        new_assigned = {}

        try:
            for elev in raw_elevators:
                eid = str(elev["id"])
                fl = _parse_floors(elev["floors"])
                if not eid or fl is None:
                    return 400, {"error": "Invalid elevator id or floors."}
                bt = elev["boarding_time_s"]
                new_ids.append(eid)
                new_floors[eid] = fl
                new_params[eid] = {
                    "v": float(elev["max_speed_floors_per_s"]),
                    "a": float(elev["acceleration_floors_per_s2"]),
                    "door_open": float(elev["door_open_s"]),
                    "door_close": float(elev["door_close_s"]),
                    "board": float(bt["mean"]),
                    "max_persons": int(elev["max_persons"]),
                    "max_weight_kg": float(elev["max_weight_kg"]),
                }
                new_assigned[eid] = []
        except (KeyError, TypeError, ValueError) as exc:
            return 400, {"error": "Invalid elevator config: %s" % exc}

        self.elevator_ids = new_ids
        self.floors = new_floors
        self.params = new_params
        self.assigned = new_assigned
        self.configured = True
        return 200, {
            "status": "configured",
            "elevator_count": len(self.elevator_ids),
        }

    def _sync(self, states):
        for st in states:
            eid = st.get("elevator_id")
            entries = self.assigned.get(eid)
            if entries is None:
                continue
            q_list = st.get("queue", [])
            if not q_list:
                self.assigned[eid] = []
                continue
            q = set(q_list)
            persons = st.get("persons")
            has_riders = (persons is None) or (persons > 0)
            updated = []
            for entry in entries:
                src = entry[1]
                dst = entry[2]
                status = entry[3]
                if status == "waiting":
                    if src not in q:
                        if dst in q and has_riders:
                            entry[3] = "riding"
                            updated.append(entry)
                    else:
                        updated.append(entry)
                else:
                    if dst in q and has_riders:
                        updated.append(entry)
            self.assigned[eid] = updated

    def handle_allocate(self, payload):
        if not self.configured:
            return 409, {"error": "Allocator not configured. Call POST /config first."}
        if not isinstance(payload, dict):
            return 400, {"error": "Allocate payload must be a JSON object."}

        req = payload.get("request")
        states = payload.get("states")
        if not isinstance(req, dict) or not isinstance(states, list):
            return 400, {"error": "Payload must contain 'request' object and 'states' list."}

        try:
            req_id = str(req["request_id"])
            time_s = float(req["time_s"])
            src = int(req["src"])
            dst = int(req["dst"])
        except (KeyError, TypeError, ValueError) as exc:
            return 400, {"error": "Invalid request fields: %s" % exc}

        if not req_id or src == dst:
            return 400, {"error": "Invalid request: empty request_id or src == dst."}

        eligible = []
        for eid in self.elevator_ids:
            fl = self.floors[eid]
            if src in fl and dst in fl:
                eligible.append(eid)
        if not eligible:
            return 422, {"error": "No elevator serves both src and dst."}

        self._sync(states)
        state_by_id = {}
        for st in states:
            eid = st.get("elevator_id")
            if eid is not None:
                state_by_id[eid] = st

        new_trip = (req_id, src, dst)
        candidates = []
        for eid in eligible:
            st = state_by_id.get(eid)
            if st is None:
                return 400, {"error": "Missing ElevatorState for eligible elevator '%s'." % eid}
            floor = int(st["floor"])
            queue = st.get("queue", [])
            if not queue:
                direction = 0
            elif queue[0] > floor:
                direction = 1
            elif queue[0] < floor:
                direction = -1
            else:
                direction = 0

            entries = self.assigned[eid]
            waiting = []
            riders = []
            for e in entries:
                if e[3] == "waiting":
                    waiting.append((e[0], e[1], e[2]))
                else:
                    riders.append((e[0], e[2]))

            persons = st.get("persons")
            extra_persons = (persons - len(riders)) if (persons is not None and persons > len(riders)) else 0
            cost = smart_core.marginal_cost(
                floor,
                direction,
                time_s,
                waiting,
                riders,
                new_trip,
                self.params[eid],
                overflow_penalty=self.overflow_penalty,
                extra_persons=extra_persons,
                initial_load_kg=st.get("load_kg"),
            )
            candidates.append((cost, eid))

        chosen_id = smart_core.choose(candidates)
        self.assigned[chosen_id].append([req_id, src, dst, "waiting"])
        return 200, {
            "request_id": req_id,
            "elevator_id": chosen_id,
        }
