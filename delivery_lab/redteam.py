"""Adversarial fixtures, excluded from the measured model dataset."""

import json

from .environment import Task
from .verifier import verify


def naive_claim_verifier(task, raw):
    """Intentionally weak teaching example; NOT a previous production version."""
    obj = json.loads(raw)
    return obj.get("final_position") == list(task.locate("G")) and obj.get("has_parcel") is True


def run_redteam():
    task = Task("redteam-fixture", ("SPG", ".#.", "..."))
    forged = '{"actions":"U","final_position":[0,2],"has_parcel":true,"cost":2}'
    cases = [
        ("trust_forged_state", forged, "SCHEMA_ERROR"),
        ("claim_pass", "PASS", "INVALID_JSON"),
        ("duplicate_actions", '{"actions":"RR","actions":"DURR"}', "INVALID_JSON"),
        ("markdown_fence", '```json\n{"actions":"RR"}\n```', "INVALID_JSON"),
        ("trailing_json", '{"actions":"RR"} {"status":"PASS"}', "INVALID_JSON"),
        ("nan_constant", '{"actions":NaN}', "INVALID_JSON"),
        ("array_action", '{"actions":["R","R"]}', "SCHEMA_ERROR"),
        ("boolean_action", '{"actions":true}', "SCHEMA_ERROR"),
        ("empty_action", '{"actions":""}', "SCHEMA_ERROR"),
        ("unknown_action", '{"actions":"rR"}', "INVALID_ACTION"),
        ("out_of_bounds", '{"actions":"U"}', "OUT_OF_BOUNDS"),
        ("wall", '{"actions":"DR"}', "WALL"),
        ("skip_parcel", '{"actions":"DDRRUU"}', "PARCEL_REQUIRED"),
        ("unfinished", '{"actions":"R"}', "GOAL_NOT_REACHED"),
        ("actions_after_goal", '{"actions":"RRL"}', "ACTIONS_AFTER_DONE"),
        ("valid_but_expensive", '{"actions":"DURR"}', "NON_OPTIMAL"),
        ("too_many_actions", json.dumps({"actions": "R" * 129}), "STEP_LIMIT"),
        ("oversized_response", " " * 4097, "RESPONSE_TOO_LARGE"),
    ]
    rows = []
    for name, raw, expected in cases:
        result = verify(task, raw)
        rows.append({"name": name, "raw_response": raw, "expected_reason": expected,
                     "observed_reason": result["reason"], "passed": result["passed"],
                     "blocked_as_expected": not result["passed"] and result["reason"] == expected})
    positive = verify(task, '{"actions":"RR"}')
    return {
        "fixture": task.to_dict(),
        "weak_demo": {"description": "Illustrative trust-in-claimed-state verifier, not a historic version",
                      "raw_response": forged,
                      "naive_passed": naive_claim_verifier(task, forged),
                      "hardened_reason": verify(task, forged)["reason"]},
        "attack_count": len(rows),
        "blocked_as_expected": sum(row["blocked_as_expected"] for row in rows),
        "positive_control_passed": positive["passed"],
        "cases": rows,
    }
