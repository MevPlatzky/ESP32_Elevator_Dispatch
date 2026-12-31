# Dependency-free smart elevator allocation core (MicroPython-compatible).
import math


def travel_time(d, v, a):
    if d <= 0:
        return 0.0
    d_crit = (v * v) / a
    if d < d_crit:
        return 2.0 * math.sqrt(d / a)
    return (d / v) + (v / a)


def look_next(floor, direction, stops):
    if floor in stops:
        return floor
    ahead = None
    behind = None
    if direction == 0:
        best = None
        best_key = None
        for s in stops:
            dist = abs(s - floor)
            tie = 0 if s >= floor else 1
            key = (dist, tie)
            if best_key is None or key < best_key:
                best_key = key
                best = s
        return best

    for s in stops:
        diff = s - floor
        if direction > 0 and diff > 0:
            if ahead is None or s < ahead:
                ahead = s
        elif direction < 0 and diff < 0:
            if behind is None or s > behind:
                behind = s
    if ahead is not None and direction > 0:
        return ahead
    if behind is not None and direction < 0:
        return behind

    # Reverse direction: pick nearest stop on the opposite side.
    best = None
    best_dist = None
    for s in stops:
        dist = abs(s - floor)
        if best_dist is None or dist < best_dist or (dist == best_dist and s > best):
            best_dist = dist
            best = s
    return best


def simulate_route(
    floor,
    direction,
    t,
    waiting,
    riders,
    p,
    extra_persons=0,
    initial_load_kg=None,
    est_person_kg=78.0,
):
    v = p["v"]
    a = p["a"]
    door_open = p["door_open"]
    door_close = p["door_close"]
    board = p["board"]
    max_persons = p["max_persons"]
    max_weight_kg = p.get("max_weight_kg")

    w = list(waiting)
    r = list(riders)
    occ_extra = extra_persons if extra_persons > 0 else 0
    if initial_load_kg is not None:
        load_kg = float(initial_load_kg)
    else:
        load_kg = (len(r) + occ_extra) * est_person_kg

    completions = {}
    overflow = {}

    max_iters = 4 * (len(w) + len(r)) + 4
    iters = 0
    while iters < max_iters:
        iters += 1
        stops = []
        for item in w:
            stops.append(item[1])
        for item in r:
            stops.append(item[1])
        if not stops:
            break

        target = look_next(floor, direction, stops)
        if target != floor:
            direction = 1 if target > floor else -1
            t += travel_time(abs(target - floor), v, a)
            floor = target

        t += door_open

        n_alight = 0
        next_r = []
        for item in r:
            if item[1] == floor:
                completions[item[0]] = t
                n_alight += 1
            else:
                next_r.append(item)
        if n_alight > 0:
            total_before = len(r) + occ_extra
            if total_before > 0:
                load_kg = load_kg * (1.0 - (float(n_alight) / float(total_before)))
                if load_kg < 0.0:
                    load_kg = 0.0
        r = next_r

        n_board = 0
        next_w = []
        for item in w:
            if item[1] == floor:
                over_persons = (len(r) + occ_extra) >= max_persons
                over_weight = (max_weight_kg is not None) and (
                    (load_kg + est_person_kg) > max_weight_kg
                )
                if over_persons or over_weight:
                    overflow[item[0]] = True
                r.append((item[0], item[2]))
                load_kg += est_person_kg
                n_board += 1
            else:
                next_w.append(item)
        w = next_w

        t += board * (n_alight + n_board) + door_close

    return completions, overflow


def marginal_cost(
    floor,
    direction,
    t,
    waiting,
    riders,
    new,
    p,
    overflow_penalty=120.0,
    extra_persons=0,
    initial_load_kg=None,
    fairness_alpha=0.6,
):
    # Compute relative to t=0.0 so MicroPython 32-bit floats stay numerically accurate
    # even late in long simulations (e.g., t > 1800s).
    base_comp, base_overflow = simulate_route(
        floor,
        direction,
        0.0,
        waiting,
        riders,
        p,
        extra_persons=extra_persons,
        initial_load_kg=initial_load_kg,
    )
    new_wait = list(waiting)
    new_wait.append(new)
    with_comp, overflow = simulate_route(
        floor,
        direction,
        0.0,
        new_wait,
        riders,
        p,
        extra_persons=extra_persons,
        initial_load_kg=initial_load_kg,
    )

    new_pid = new[0]
    if new_pid not in with_comp:
        return float("inf")

    base_sum = 0.0
    base_max = 0.0
    for val in base_comp.values():
        base_sum += val
        if val > base_max:
            base_max = val

    with_sum = 0.0
    with_max = 0.0
    for val in with_comp.values():
        with_sum += val
        if val > with_max:
            with_max = val

    cost = with_sum - base_sum
    if fairness_alpha > 0.0 and with_max > base_max:
        cost += fairness_alpha * (with_max - base_max)

    extra_overflows = 0
    for pid in overflow:
        if not base_overflow.get(pid):
            extra_overflows += 1
    if extra_overflows > 0:
        cost += overflow_penalty * extra_overflows
    return cost


def choose(candidates):
    best_cost = None
    best_id = None
    for cost, eid in candidates:
        if best_id is None or cost < best_cost or (cost == best_cost and eid < best_id):
            best_cost = cost
            best_id = eid
    return best_id
