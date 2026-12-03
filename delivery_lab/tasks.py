"""Seeded task generation and the exact instruction presented to the model."""

import random

from .environment import Task
from .verifier import optimal_solution

RULES = """Tìm đường giao hàng với tổng chi phí nhỏ nhất trên bản đồ sau.
S = xuất phát, P = gói hàng, G = đích, # = tường, . = đường, ~ = bùn.
U/D/L/R lần lượt đi lên/xuống/trái/phải một ô, không đi chéo hay ra ngoài.
Mỗi lần vào ~ tốn 3; vào mọi ô còn lại tốn 1; đứng tại S ban đầu tốn 0.
Phải vào P để lấy hàng trước khi vào G. Vào G sớm là lỗi.
Vào G sau khi lấy hàng thì kết thúc ngay, không được có hành động thừa.
Tối đa 128 hành động. Chỉ xuất đúng JSON có một khóa actions chứa chuỗi UDLR,
ví dụ {"actions":"RDDL"}. Không thêm giải thích, state, reward hay chi phí.
"""


def prompt_for(task):
    return RULES + "\nTask: " + task.id + "\n" + "\n".join(task.grid)


def generate_tasks(seed=19, count=12):
    if not 1 <= count <= 100:
        raise ValueError("count must be in [1, 100]")
    rng = random.Random(seed)
    tasks, seen = [], set()
    for index in range(count):
        height, width = ((4, 5), (5, 5), (5, 6))[index % 3]
        for _ in range(10000):
            cells = rng.choices([".", "#", "~"], weights=[67, 16, 17], k=height * width)
            for pos, marker in zip(rng.sample(range(len(cells)), 3), "SPG"):
                cells[pos] = marker
            grid = tuple("".join(cells[r * width:(r + 1) * width]) for r in range(height))
            if grid in seen:
                continue
            task = Task(f"delivery-{index + 1:03d}", grid)
            oracle = optimal_solution(task)
            if oracle is not None and 6 <= oracle["cost"] <= 35:
                tasks.append(task)
                seen.add(grid)
                break
        else:
            raise RuntimeError("Unable to sample a solvable task")
    return tasks
