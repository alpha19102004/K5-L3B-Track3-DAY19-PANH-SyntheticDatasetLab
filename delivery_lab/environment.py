"""Stateful grid environment. All coordinates are zero-based (row, column)."""

from dataclasses import dataclass


ACTIONS = {"U": (-1, 0), "D": (1, 0), "L": (0, -1), "R": (0, 1)}
MAX_STEPS = 128


@dataclass(frozen=True)
class Task:
    id: str
    grid: tuple[str, ...]

    def __post_init__(self):
        if not isinstance(self.id, str) or not self.id:
            raise ValueError("Task ID must be nonempty")
        if not self.grid or not all(isinstance(row, str) for row in self.grid):
            raise ValueError("Grid must contain string rows")
        if not 2 <= len(self.grid) <= 6 or not 2 <= len(self.grid[0]) <= 6:
            # At most 72 (cell, parcel) states; an optimal simple state path
            # always fits within the 128-action episode limit.
            raise ValueError("Grid dimensions must be in [2, 6]")
        if any(len(row) != len(self.grid[0]) for row in self.grid):
            raise ValueError("Grid must be rectangular")
        cells = "".join(self.grid)
        if set(cells) - set(".SPG#~"):
            raise ValueError("Unknown cell")
        if any(cells.count(marker) != 1 for marker in "SPG"):
            raise ValueError("Exactly one S, P and G required")

    def locate(self, marker):
        return next((r, row.index(marker)) for r, row in enumerate(self.grid) if marker in row)

    def to_dict(self):
        return {"id": self.id, "grid": list(self.grid)}

    @classmethod
    def from_dict(cls, value):
        return cls(value["id"], tuple(value["grid"]))


class DeliveryEnv:
    """Invalid actions end the episode without changing position or cost."""

    def __init__(self, task):
        self.reset(task)

    def reset(self, task=None):
        if task is not None:
            self.task = task
        self.position = self.task.locate("S")
        self.has_parcel = False
        self.cost = 0
        self.steps = 0
        self.done = False
        self.error = None
        return self.observe()

    def observe(self):
        return {"position": list(self.position), "has_parcel": self.has_parcel,
                "cost": self.cost, "steps": self.steps, "done": self.done,
                "error": self.error}

    def step(self, action):
        if self.done:
            raise ValueError("Episode ended; call reset()")
        error = None
        if not isinstance(action, str) or action not in ACTIONS:
            error = "INVALID_ACTION"
        elif self.steps >= MAX_STEPS:
            error = "STEP_LIMIT"
        else:
            dr, dc = ACTIONS[action]
            r, c = self.position[0] + dr, self.position[1] + dc
            if not (0 <= r < len(self.task.grid) and 0 <= c < len(self.task.grid[0])):
                error = "OUT_OF_BOUNDS"
            elif self.task.grid[r][c] == "#":
                error = "WALL"
            elif self.task.grid[r][c] == "G" and not self.has_parcel:
                error = "PARCEL_REQUIRED"
            if error is None:
                cell = self.task.grid[r][c]
                self.position = (r, c)
                self.cost += 3 if cell == "~" else 1
                self.steps += 1
                self.has_parcel |= cell == "P"
                self.done = cell == "G"
        if error:
            self.error, self.done = error, True
        return self.observe()
