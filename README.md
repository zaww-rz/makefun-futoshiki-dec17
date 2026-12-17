# Futoshiki Blitz — Fastest Inequality Grid Solver

[![make.fun](https://make.fun/badge/u-bryanphan-futoshiki-blitz-fastest-inequality-grid-e089a989.svg)](https://make.fun/bounty/u-bryanphan-futoshiki-blitz-fastest-inequality-grid-e089a989)
[![rank](https://make.fun/badge/u-bryanphan-futoshiki-blitz-fastest-inequality-grid-e089a989/zaww-rz/makefun-futoshiki-dec17/rank.svg)](https://make.fun/bounty/u-bryanphan-futoshiki-blitz-fastest-inequality-grid-e089a989)
[![reward](https://make.fun/badge/u-bryanphan-futoshiki-blitz-fastest-inequality-grid-e089a989/zaww-rz/makefun-futoshiki-dec17/reward.svg)](https://make.fun/bounty/u-bryanphan-futoshiki-blitz-fastest-inequality-grid-e089a989)

Entry for the make.fun bounty
[Futoshiki Blitz: Fastest Inequality Grid Solver](https://make.fun/bounty/u-bryanphan-futoshiki-blitz-fastest-inequality-grid-e089a989):
solve batches of Futoshiki puzzles (N = 4..8, up to 32 puzzles per file)
as fast as possible in pure Python 3.13 stdlib.

## Method

Each cell keeps its possible values as a bitmask. A work queue drives
propagation to a fixed point:

- a cell reduced to one value removes that value from its row and
  column peers;
- every inequality `a < b` trims `b` to values above `min(a)` and `a`
  to values below `max(b)`, so bounds travel along inequality chains
  through still-empty cells (the deduction plain backtracking lacks);
- hidden singles are assigned in rows/columns: a value occurring in
  exactly one cell of a unit must go there, detected with two bitmask
  accumulators (`once` / `twice`) per unit, rescanning only units
  touched since the last sweep.

Search branches on the open cell with the fewest remaining values
(MRV), breaking ties by inequality degree, tries values in
least-constraining order, and copies the small domain list per branch. Input is parsed in one `map(int, data.split())` pass
and output joined once.

## Run

The grader mounts one test at `/input/<id>.in` (or
`$MAKEFUN_INPUT_DIR`) and reads `/output/<id>.out` (or
`$MAKEFUN_OUTPUT_DIR`):

```sh
python3 -P -s main.py
```

With no input file present it falls back to stdin/stdout for local
checks:

```sh
python3 -P -s main.py < sample.in
```

## Tests

```sh
python3 -m pytest test_main.py
```

Covers the brief's example, all sizes 4..8, K = 0, full givens,
a 32-puzzle batch, file I/O through the env-var directories, and a
seeded fuzz against an independent brute-force solution counter.
