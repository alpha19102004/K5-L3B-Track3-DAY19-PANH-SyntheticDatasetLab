"""Regrade immutable model responses, export datasets and audit saved artifacts."""

from collections import Counter
import hashlib
import json
from pathlib import Path

from .environment import Task
from .io import read_jsonl, write_json, write_jsonl
from .redteam import run_redteam
from .tasks import generate_tasks, prompt_for
from .verifier import optimal_solution, verify

INPUT_NAMES = ("tasks.jsonl", "prompts.jsonl", "model_candidates.jsonl", "provenance.json")
JSONL_NAMES = ("graded.jsonl", "accepted.jsonl", "rejected.jsonl", "preferences.jsonl",
               "reference.jsonl", "train.jsonl", "validation.jsonl", "test.jsonl")
JSON_NAMES = ("summary.json", "redteam.json")


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def _sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _split(index):
    return "train" if index < 8 else "validation" if index < 10 else "test"


def build_artifacts(source):
    source = Path(source)
    task_rows = read_jsonl(source / "tasks.jsonl")
    expected = [task.to_dict() for task in generate_tasks()]
    _require(task_rows == expected, "Task file differs from seed=19 generator")
    tasks = {row["id"]: Task.from_dict(row) for row in task_rows}
    prompt_rows = read_jsonl(source / "prompts.jsonl")
    _require(prompt_rows == [{"task_id": task.id, "prompt": prompt_for(task)}
                             for task in tasks.values()], "Prompt file differs from task rules")
    candidates = read_jsonl(source / "model_candidates.jsonl")
    provenance = json.loads((source / "provenance.json").read_text(encoding="utf-8"))
    _require(len(candidates) == provenance["candidate_count"] == 24, "Candidate count changed")
    _require(len(tasks) == provenance["task_count"] == 12, "Task count changed")
    _require(provenance["task_seed"] == 19 and provenance["candidates_per_task"] == 2,
             "Unsupported generation configuration")
    ids, attempts = set(), set()
    splits = {task_id: _split(i) for i, task_id in enumerate(tasks)}
    graded, accepted, rejected, reference = [], [], [], []
    seen = set()
    for candidate in candidates:
        cid, task_id, attempt = (candidate[k] for k in ("candidate_id", "task_id", "attempt"))
        _require(isinstance(cid, str) and cid and cid not in ids, "Invalid/duplicate candidate ID")
        _require(task_id in tasks, "Unknown task ID")
        _require(type(attempt) is int and attempt in (1, 2) and (task_id, attempt) not in attempts,
                 "Invalid/duplicate attempt")
        ids.add(cid)
        attempts.add((task_id, attempt))
        result = verify(tasks[task_id], candidate["raw_response"])
        row = {**candidate, "task": tasks[task_id].to_dict(), "prompt": prompt_for(tasks[task_id]),
               "split": splits[task_id], "verification": result}
        graded.append(row)
        if result["passed"]:
            key = (task_id, json.loads(candidate["raw_response"])["actions"])
            if key not in seen:
                accepted.append(row)
                seen.add(key)
        else:
            rejected.append(row)
    _require(attempts == {(tid, n) for tid in tasks for n in (1, 2)}, "Missing attempt")

    for task in tasks.values():
        oracle = optimal_solution(task)
        _require(oracle is not None, "Unsolvable generated task")
        raw = json.dumps({"actions": oracle["actions"]}, separators=(",", ":"))
        _require(verify(task, raw)["passed"], "Reference does not replay successfully")
        reference.append({"task_id": task.id, "source": "dijkstra_reference_not_model",
                          "raw_response": raw, "optimal_cost": oracle["cost"]})

    per_task, preferences = [], []
    for task_id in tasks:
        rows = [row for row in graded if row["task_id"] == task_id]
        good = [row for row in rows if row["verification"]["passed"]]
        bad = [row for row in rows if not row["verification"]["passed"]]
        per_task.append({"task_id": task_id, "split": splits[task_id], "generated": len(rows),
                         "passed": len(good), "rejected": len(bad),
                         "optimal_cost": optimal_solution(tasks[task_id])["cost"]})
        if good and bad:
            # One transparent preference pair per mixed task, not a Cartesian expansion.
            preferences.append({"task_id": task_id, "split": splits[task_id],
                                "prompt": rows[0]["prompt"],
                                "chosen": good[0]["raw_response"],
                                "rejected": bad[0]["raw_response"],
                                "chosen_id": good[0]["candidate_id"],
                                "rejected_id": bad[0]["candidate_id"],
                                "rejected_reason": bad[0]["verification"]["reason"]})
    pass_count = sum(row["verification"]["passed"] for row in graded)
    redteam = run_redteam()
    _require(redteam["blocked_as_expected"] == redteam["attack_count"]
             and redteam["positive_control_passed"], "Red-team regression")
    summary = {
        "unit": "saved candidate response",
        "task_seed": 19, "task_count": len(tasks), "generated": len(graded),
        "passed": pass_count, "kept": len(accepted), "rejected": len(rejected),
        "duplicates_removed": pass_count - len(accepted),
        "pass_rate": pass_count / len(graded),
        "rejection_reasons": dict(sorted(Counter(row["verification"]["reason"]
                                                 for row in rejected).items())),
        "tasks_with_pass_and_fail": sum(row["passed"] > 0 and row["rejected"] > 0 for row in per_task),
        "tasks_all_pass": sum(row["rejected"] == 0 for row in per_task),
        "tasks_all_fail": sum(row["passed"] == 0 for row in per_task),
        "preference_pairs": len(preferences),
        "reference_passed": len(reference),
        "redteam_attacks": redteam["attack_count"],
        "redteam_blocked": redteam["blocked_as_expected"],
        "per_split": {split: {"tasks": sum(s == split for s in splits.values()),
                               "generated": sum(row["split"] == split for row in graded),
                               "kept": sum(row["split"] == split for row in accepted),
                               "rejected": sum(row["split"] == split for row in rejected)}
                      for split in ("train", "validation", "test")},
        "per_task": per_task,
    }
    return {"graded.jsonl": graded, "accepted.jsonl": accepted, "rejected.jsonl": rejected,
            "preferences.jsonl": preferences, "reference.jsonl": reference,
            **{split + ".jsonl": [row for row in accepted if row["split"] == split]
               for split in ("train", "validation", "test")},
            "summary.json": summary, "redteam.json": redteam}


def run(source, output):
    source, output = Path(source), Path(output)
    artifacts = build_artifacts(source)
    for name, rows in artifacts.items():
        if name in JSONL_NAMES:
            write_jsonl(output / name, rows)
        else:
            write_json(output / name, rows)
    manifest = {"algorithm": "SHA-256", "inputs": {name: _sha(source / name) for name in INPUT_NAMES},
                "outputs": {name: _sha(output / name) for name in artifacts},
                "purpose": "Byte integrity and reproducible grading"}
    write_json(output / "manifest.json", manifest)
    return artifacts["summary.json"]


def audit(source):
    source = Path(source)
    expected = build_artifacts(source)
    manifest = json.loads((source / "manifest.json").read_text(encoding="utf-8"))
    _require(manifest["algorithm"] == "SHA-256", "Unsupported hash algorithm")
    for kind, names in (("inputs", INPUT_NAMES), ("outputs", expected)):
        _require(set(manifest[kind]) == set(names), "Incomplete manifest: " + kind)
        for name in names:
            _require(_sha(source / name) == manifest[kind][name], "Hash mismatch: " + name)
    for name, rows in expected.items():
        actual = (read_jsonl(source / name) if name in JSONL_NAMES else
                  json.loads((source / name).read_text(encoding="utf-8")))
        _require(actual == rows, "Regrading mismatch: " + name)
    return {"status": "PASS", "inputs_checked": len(INPUT_NAMES),
            "outputs_recomputed": len(expected), "generated": expected["summary.json"]["generated"],
            "kept": expected["summary.json"]["kept"], "rejected": expected["summary.json"]["rejected"]}
