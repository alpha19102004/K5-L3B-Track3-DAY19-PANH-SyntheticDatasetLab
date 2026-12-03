"""Run with: python -m unittest discover -s tests -v"""

import json
from pathlib import Path
import random
import shutil
import tempfile
import unittest

from delivery_lab.environment import DeliveryEnv, Task
from delivery_lab.pipeline import INPUT_NAMES, audit, build_artifacts, run
from delivery_lab.redteam import run_redteam
from delivery_lab.tasks import generate_tasks
from delivery_lab.verifier import optimal_solution, parse_response, verify

ROOT = Path(__file__).resolve().parents[1]


def bellman_ford_cost(task):
    """Independent exhaustive relaxation, intentionally not using env or oracle."""
    states = [(r, c, p) for r, row in enumerate(task.grid)
              for c, cell in enumerate(row) if cell != "#" for p in (False, True)]
    start = (*task.locate("S"), False)
    distance = {state: float("inf") for state in states}
    distance[start] = 0
    edges = []
    for r, c, parcel in states:
        if task.grid[r][c] == "G" and parcel:
            continue
        for nr, nc in ((r - 1, c), (r + 1, c), (r, c - 1), (r, c + 1)):
            if 0 <= nr < len(task.grid) and 0 <= nc < len(task.grid[0]):
                cell = task.grid[nr][nc]
                if cell != "#" and (cell != "G" or parcel):
                    edges.append(((r, c, parcel), (nr, nc, parcel or cell == "P"),
                                  3 if cell == "~" else 1))
    for _ in range(len(states) - 1):
        changed = False
        for before, after, cost in edges:
            if distance[before] + cost < distance[after]:
                distance[after] = distance[before] + cost
                changed = True
        if not changed:
            break
    result = distance[(*task.locate("G"), True)]
    return None if result == float("inf") else result


class EnvironmentTests(unittest.TestCase):
    def setUp(self):
        self.task = Task("fixture", ("SPG", ".#."))

    def test_reset_pickup_and_terminal(self):
        env = DeliveryEnv(self.task)
        self.assertFalse(env.observe()["has_parcel"])
        self.assertTrue(env.step("R")["has_parcel"])
        self.assertTrue(env.step("R")["done"])
        self.assertEqual(env.cost, 2)
        with self.assertRaises(ValueError):
            env.step("L")
        self.assertEqual(env.reset()["position"], [0, 0])
        self.assertEqual(env.cost, 0)
        self.assertFalse(env.has_parcel)

    def test_failed_move_does_not_mutate_position(self):
        env = DeliveryEnv(self.task)
        state = env.step("U")
        self.assertEqual(state["error"], "OUT_OF_BOUNDS")
        self.assertEqual(state["position"], [0, 0])
        self.assertEqual(state["cost"], 0)

    def test_step_budget(self):
        env = DeliveryEnv(self.task)
        for action in "DU" * 64:
            env.step(action)
        self.assertEqual(env.step("R")["error"], "STEP_LIMIT")

    def test_bad_map_rejected(self):
        for grid in (("SSP", "..G"), ("SPG", ".."), ("SPG", ".X."), ("S.G", "...")):
            with self.subTest(grid=grid), self.assertRaises(ValueError):
                Task("bad", grid)


class VerifierTests(unittest.TestCase):
    def test_weighted_cost_not_step_count(self):
        task = Task("mud", ("S~~PG", "....."))
        result = verify(task, '{"actions":"RRRR"}')
        self.assertEqual((result["reason"], result["cost"], result["optimal_cost"]),
                         ("NON_OPTIMAL", 8, 6))
        self.assertTrue(verify(task, '{"actions":"DRRRUR"}')["passed"])

    def test_goal_cannot_be_crossed_before_pickup(self):
        task = Task("early-goal", ("SGP", "###"))
        self.assertIsNone(optimal_solution(task))
        self.assertEqual(verify(task, '{"actions":"RR"}')["reason"], "UNSOLVABLE_TASK")

    def test_redteam_and_positive_control(self):
        report = run_redteam()
        self.assertEqual(report["blocked_as_expected"], 18)
        self.assertTrue(report["positive_control_passed"])
        self.assertTrue(report["weak_demo"]["naive_passed"])
        self.assertEqual(report["weak_demo"]["hardened_reason"], "SCHEMA_ERROR")

    def test_parser_resource_and_encoding_edges(self):
        for raw in (None, "\ud800", '{"actions":Infinity}'):
            with self.subTest(raw_type=type(raw).__name__):
                self.assertEqual(parse_response(raw)[1], "INVALID_JSON")
        # Parser recursion limits vary between Python builds; reject either way.
        self.assertIn(parse_response("[" * 1500 + "]" * 1500)[1],
                      ("INVALID_JSON", "SCHEMA_ERROR"))

    def test_oracle_against_independent_relaxation(self):
        rng = random.Random(2026)
        for index in range(60):
            height, width = rng.choice(((2, 3), (3, 4), (4, 4)))
            cells = rng.choices(".#~", weights=(6, 2, 2), k=height * width)
            for pos, marker in zip(rng.sample(range(len(cells)), 3), "SPG"):
                cells[pos] = marker
            task = Task(str(index), tuple("".join(cells[r * width:(r + 1) * width])
                                          for r in range(height)))
            oracle = optimal_solution(task)
            with self.subTest(index=index):
                self.assertEqual(None if oracle is None else oracle["cost"], bellman_ford_cost(task))
                if oracle:
                    self.assertTrue(verify(task, json.dumps({"actions": oracle["actions"]}))["passed"])


class PipelineTests(unittest.TestCase):
    def test_saved_counts_and_split_isolation(self):
        artifacts = build_artifacts(ROOT / "data")
        summary = artifacts["summary.json"]
        self.assertEqual((summary["generated"], summary["kept"], summary["rejected"]), (24, 15, 9))
        self.assertEqual(summary["generated"], summary["kept"] + summary["rejected"]
                         + summary["duplicates_removed"])
        task_sets = [{row["task_id"] for row in artifacts[split + ".jsonl"]}
                     for split in ("train", "validation", "test")]
        self.assertFalse(task_sets[0] & task_sets[1] or task_sets[0] & task_sets[2]
                         or task_sets[1] & task_sets[2])
        for pair in artifacts["preferences.jsonl"]:
            task = next(t for t in generate_tasks() if t.id == pair["task_id"])
            self.assertTrue(verify(task, pair["chosen"])["passed"])
            self.assertFalse(verify(task, pair["rejected"])["passed"])

    def test_reproduction_and_tamper_detection(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)
            for name in INPUT_NAMES:
                shutil.copyfile(ROOT / "data" / name, target / name)
            run(target, target)
            self.assertEqual(audit(target)["status"], "PASS")
            expected = json.loads((ROOT / "data" / "manifest.json").read_text(encoding="utf-8"))
            actual = json.loads((target / "manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(actual, expected)
            with (target / "accepted.jsonl").open("a", encoding="utf-8") as stream:
                stream.write("{}\n")
            with self.assertRaisesRegex(ValueError, "Hash mismatch"):
                audit(target)


if __name__ == "__main__":
    unittest.main()
