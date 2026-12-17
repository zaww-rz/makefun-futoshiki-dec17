# SPDX-License-Identifier: MIT
"""Tests for main.py: kit examples, edges, and a small seeded fuzz."""

import os
import random
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import main as entry  # noqa: E402

EX1_IN = """1
4 6
0 0 0 0
3 0 0 0
4 0 0 0
0 0 0 0
0 0 0 1
0 1 0 2
0 2 0 3
1 2 1 3
2 3 2 2
3 1 3 0
"""
EX1_OUT = "1 2 3 4\n3 4 1 2\n4 3 2 1\n2 1 4 3\n"


def test_brief_example():
    assert entry.solve_batch(EX1_IN.encode()).decode() == EX1_OUT


def test_no_inequalities_no_givens_chain():
    # 4x4, no givens, a full increasing chain along row 0 forces 1 2 3 4.
    sol = entry.solve_one(4, [0] * 16, [(0, 1), (1, 2), (2, 3)])
    assert sol[:4] == [1, 2, 3, 4]
    for r in range(4):
        assert sorted(sol[r * 4:(r + 1) * 4]) == [1, 2, 3, 4]
        assert sorted(sol[r::4]) == [1, 2, 3, 4]


def test_full_given_and_all_sizes():
    for n in range(4, 9):
        grid = [(r + c) % n + 1 for r in range(n) for c in range(n)]
        assert entry.solve_one(n, grid, []) == grid
        # blank the last row: columns force it back
        givens = grid[:]
        givens[(n - 1) * n:] = [0] * n
        assert entry.solve_one(n, givens, []) == grid


def test_batch_of_32():
    one = "4 0\n2 0 0 3\n0 0 2 0\n0 3 0 0\n4 0 0 0\n"
    data = ("32\n" + one * 32).encode()
    out = entry.solve_batch(data).decode().strip().split("\n")
    assert len(out) == 32 * 4
    assert out[:4] == ["2 4 1 3", "3 1 2 4", "1 3 4 2", "4 2 3 1"]


def test_file_io(tmp_path):
    in_dir = tmp_path / "input"
    out_dir = tmp_path / "output"
    in_dir.mkdir()
    (in_dir / "case1.in").write_text(EX1_IN)
    env = dict(os.environ, MAKEFUN_INPUT_DIR=str(in_dir),
               MAKEFUN_OUTPUT_DIR=str(out_dir))
    subprocess.run([sys.executable, "-P", "-s",
                    str(Path(__file__).with_name("main.py"))],
                   env=env, check=True, timeout=30)
    assert (out_dir / "case1.out").read_text() == EX1_OUT


def _count_solutions(n, givens, ineq, limit=2):
    grid = list(givens)
    found = []

    def ok(i, v):
        r, c = divmod(i, n)
        if any(grid[r * n + cc] == v or grid[cc * n + c] == v
               for cc in range(n)):
            return False
        return all(not (a == i and grid[b] and v >= grid[b]) and
                   not (b == i and grid[a] and grid[a] >= v)
                   for a, b in ineq)

    def rec():
        if len(found) >= limit:
            return
        try:
            i = grid.index(0)
        except ValueError:
            found.append(list(grid))
            return
        for v in range(1, n + 1):
            if ok(i, v):
                grid[i] = v
                rec()
                grid[i] = 0

    rec()
    return found


def test_fuzz_small():
    rng = random.Random(20261217)
    checked = 0
    while checked < 40:
        n = rng.choice([4, 5, 6])
        rows = list(range(n)); rng.shuffle(rows)
        cols = list(range(n)); rng.shuffle(cols)
        syms = list(range(1, n + 1)); rng.shuffle(syms)
        sol = [syms[(rows[r] + cols[c]) % n]
               for r in range(n) for c in range(n)]
        pairs = [(r * n + c, r * n + c + 1)
                 for r in range(n) for c in range(n - 1)] + \
                [(r * n + c, (r + 1) * n + c)
                 for r in range(n - 1) for c in range(n)]
        ineq = [(a, b) if sol[a] < sol[b] else (b, a)
                for a, b in pairs if rng.random() < 0.4]
        givens = [v if rng.random() < 0.25 else 0 for v in sol]
        sols = _count_solutions(n, givens, ineq)
        if len(sols) != 1:
            continue
        assert entry.solve_one(n, givens, ineq) == sol
        checked += 1
