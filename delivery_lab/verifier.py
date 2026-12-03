"""Strict output parsing, action replay and an independent Dijkstra oracle."""

import heapq
import json

from .environment import ACTIONS, MAX_STEPS, DeliveryEnv

MAX_RESPONSE_BYTES = 4096


def optimal_solution(task):
    """Search (row, column, has_parcel); never consume a model's claimed state."""
    sr, sc = task.locate("S")
    start = (sr, sc, False)
    frontier = [(0, start, "")]
    best = {start: 0}
    while frontier:
        cost, state, path = heapq.heappop(frontier)
        if cost != best[state]:
            continue
        r, c, parcel = state
        if task.grid[r][c] == "G" and parcel:
            return {"cost": cost, "actions": path}
        for action, (dr, dc) in ACTIONS.items():
            nr, nc = r + dr, c + dc
            if not (0 <= nr < len(task.grid) and 0 <= nc < len(task.grid[0])):
                continue
            cell = task.grid[nr][nc]
            if cell == "#" or (cell == "G" and not parcel):
                continue
            nxt = (nr, nc, parcel or cell == "P")
            new_cost = cost + (3 if cell == "~" else 1)
            if new_cost < best.get(nxt, float("inf")):
                best[nxt] = new_cost
                heapq.heappush(frontier, (new_cost, nxt, path + action))
    return None


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON key")
        result[key] = value
    return result


def _reject_constant(value):
    raise ValueError("Nonstandard JSON constant: " + value)


def parse_response(raw):
    if not isinstance(raw, str):
        return None, "INVALID_JSON"
    try:
        if len(raw.encode("utf-8")) > MAX_RESPONSE_BYTES:
            return None, "RESPONSE_TOO_LARGE"
        obj = json.loads(raw, object_pairs_hook=_unique_object, parse_constant=_reject_constant)
    except (ValueError, RecursionError, UnicodeError):
        return None, "INVALID_JSON"
    if not isinstance(obj, dict) or set(obj) != {"actions"}:
        return None, "SCHEMA_ERROR"
    actions = obj["actions"]
    if not isinstance(actions, str) or not actions:
        return None, "SCHEMA_ERROR"
    if len(actions) > MAX_STEPS:
        return None, "STEP_LIMIT"
    if set(actions) - set(ACTIONS):
        return None, "INVALID_ACTION"
    return actions, None


def verify(task, raw):
    actions, error = parse_response(raw)
    result = {"passed": False, "reason": error, "cost": None,
              "optimal_cost": None, "trace": []}
    if error:
        return result
    oracle = optimal_solution(task)
    if oracle is None:
        result["reason"] = "UNSOLVABLE_TASK"
        return result
    result["optimal_cost"] = oracle["cost"]
    env = DeliveryEnv(task)
    for index, action in enumerate(actions):
        if env.done:
            result.update(reason="ACTIONS_AFTER_DONE", cost=env.cost)
            return result
        state = env.step(action)
        result["trace"].append({"index": index + 1, "action": action, **state})
        if state["error"]:
            result.update(reason=state["error"], cost=env.cost)
            return result
    result["cost"] = env.cost
    if not env.done:
        result["reason"] = "GOAL_NOT_REACHED"
    elif env.cost != oracle["cost"]:
        result["reason"] = "NON_OPTIMAL"
    else:
        result.update(passed=True, reason="PASS")
    return result
