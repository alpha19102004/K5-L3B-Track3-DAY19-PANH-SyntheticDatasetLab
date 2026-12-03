"""Commands: prepare, run, audit, demo. No network or external dependencies."""

import argparse
import json
from pathlib import Path
import sys

from delivery_lab.io import write_jsonl
from delivery_lab.tasks import generate_tasks, prompt_for

ROOT = Path(__file__).resolve().parent


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["prepare", "run", "audit", "demo"])
    parser.add_argument("--output", type=Path, default=ROOT / "data",
                        help="Output folder for prepare/run; audit always checks the bundled data folder")
    args = parser.parse_args()
    if args.command == "prepare":
        tasks = generate_tasks()
        write_jsonl(args.output / "tasks.jsonl", [task.to_dict() for task in tasks])
        write_jsonl(args.output / "prompts.jsonl", [
            {"task_id": task.id, "prompt": prompt_for(task)} for task in tasks])
        print("Prepared 12 tasks and their prompts (seed=19).")
    elif args.command == "run":
        from delivery_lab.pipeline import run
        print(json.dumps(run(ROOT / "data", args.output), ensure_ascii=True, indent=2))
    elif args.command == "audit":
        from delivery_lab.pipeline import audit
        print(json.dumps(audit(ROOT / "data"), ensure_ascii=True, indent=2))
    else:
        from delivery_lab.environment import DeliveryEnv
        from delivery_lab.verifier import optimal_solution
        task = generate_tasks()[0]
        print(prompt_for(task))
        env = DeliveryEnv(task)
        print("reset:", env.observe())
        for action in optimal_solution(task)["actions"]:
            print(action, env.step(action))


if __name__ == "__main__":
    main()
