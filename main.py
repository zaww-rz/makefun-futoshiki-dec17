# SPDX-License-Identifier: MIT
"""Futoshiki Blitz solver.

Bitmask domains per cell with queue-driven propagation:
  * a singleton value is removed from its row and column peers,
  * each inequality a < b trims b to values above min(a) and a to
    values below max(b), so bounds travel along inequality chains
    through still-empty cells,
  * hidden singles in rows/columns (values occurring in exactly one
    cell of the unit) are assigned, detected with two bitmask
    accumulators per unit; only units touched since the last sweep
    are rescanned.
Search branches on the open cell with the fewest remaining values
(MRV), breaking ties by inequality degree, and tries values in
least-constraining order (fewest peers still holding the value).
"""

import os
import sys

_STRUCT = {}


def _structure(n):
    """Peers and units for an n x n board, cached per size."""
    got = _STRUCT.get(n)
    if got is not None:
        return got
    peers = []
    for r in range(n):
        for c in range(n):
            ps = [r * n + cc for cc in range(n) if cc != c]
            ps += [rr * n + c for rr in range(n) if rr != r]
            peers.append(tuple(ps))
    units = [tuple(r * n + c for c in range(n)) for r in range(n)]
    units += [tuple(r * n + c for r in range(n)) for c in range(n)]
    row_of = [i // n for i in range(n * n)]
    col_of = [n + i % n for i in range(n * n)]  # unit index of column
    got = (peers, units, row_of, col_of)
    _STRUCT[n] = got
    return got


def solve_one(n, givens, ineq):
    """Return the solved grid as a flat list of values 1..n."""
    m = n * n
    full = (1 << n) - 1
    peers, units, row_of, col_of = _structure(n)
    greater = [[] for _ in range(m)]  # greater[a]: cells b with a < b
    less = [[] for _ in range(m)]     # less[b]: cells a with a < b
    for a, b in ineq:
        greater[a].append(b)
        less[b].append(a)
    greater = [tuple(g) for g in greater]
    less = [tuple(g) for g in less]
    degree = [len(greater[i]) + len(less[i]) for i in range(m)]

    dom = [full] * m
    for i, v in enumerate(givens):
        if v:
            dom[i] = 1 << (v - 1)

    def propagate(dom, queue):
        inq = bytearray(m)
        dirty = bytearray(2 * n)  # units needing a hidden-single sweep
        for c in queue:
            inq[c] = 1
            dirty[row_of[c]] = 1
            dirty[col_of[c]] = 1
        while True:
            while queue:
                c = queue.pop()
                inq[c] = 0
                d = dom[c]
                if not d:
                    return False
                if d & (d - 1) == 0:  # singleton: leave row/column
                    keep = ~d
                    for p in peers[c]:
                        pd = dom[p]
                        if pd & d:
                            pd &= keep
                            if not pd:
                                return False
                            dom[p] = pd
                            dirty[row_of[p]] = 1
                            dirty[col_of[p]] = 1
                            if not inq[p]:
                                inq[p] = 1
                                queue.append(p)
                lo = (d & -d).bit_length()  # smallest value left
                if lo > 1 and greater[c]:
                    keep = ~((1 << lo) - 1)  # b must exceed lo
                    for y in greater[c]:
                        yd = dom[y]
                        yd2 = yd & keep
                        if yd2 != yd:
                            if not yd2:
                                return False
                            dom[y] = yd2
                            dirty[row_of[y]] = 1
                            dirty[col_of[y]] = 1
                            if not inq[y]:
                                inq[y] = 1
                                queue.append(y)
                hi = d.bit_length()  # largest value left
                if hi < n and less[c]:
                    keep = (1 << (hi - 1)) - 1  # a must stay below hi
                    for z in less[c]:
                        zd = dom[z]
                        zd2 = zd & keep
                        if zd2 != zd:
                            if not zd2:
                                return False
                            dom[z] = zd2
                            dirty[row_of[z]] = 1
                            dirty[col_of[z]] = 1
                            if not inq[z]:
                                inq[z] = 1
                                queue.append(z)
            # Hidden singles, dirty units only: a value present in
            # exactly one cell of a row/column must go there; a value
            # absent everywhere is a contradiction. Units not touched
            # since their last sweep cannot have gained a hidden single.
            for ui in range(2 * n):
                if not dirty[ui]:
                    continue
                dirty[ui] = 0
                unit = units[ui]
                once = 0
                twice = 0
                for c in unit:
                    d = dom[c]
                    twice |= once & d
                    once |= d
                if once != full:
                    return False
                hidden = once & ~twice
                while hidden:
                    b = hidden & -hidden
                    hidden ^= b
                    for c in unit:
                        if dom[c] & b:
                            if dom[c] != b:
                                dom[c] = b
                                dirty[row_of[c]] = 1
                                dirty[col_of[c]] = 1
                                if not inq[c]:
                                    inq[c] = 1
                                    queue.append(c)
                            break
                    else:
                        return False
            if not queue:
                return True

    def search(dom):
        best = -1
        best_size = n + 1
        best_deg = -1
        for i, d in enumerate(dom):
            if d & (d - 1):
                s = d.bit_count()
                if s < best_size or (s == best_size and degree[i] > best_deg):
                    best = i
                    best_size = s
                    best_deg = degree[i]
        if best < 0:
            return dom
        # Least-constraining value first: the value fewest peers still
        # hold is likeliest to be this cell's in the unique solution.
        bits = []
        d = dom[best]
        while d:
            b = d & -d
            d ^= b
            bits.append(b)
        bp = peers[best]
        bits.sort(key=lambda b: sum(1 for p in bp if dom[p] & b))
        for b in bits:
            nd = dom[:]
            nd[best] = b
            if propagate(nd, [best]):
                got = search(nd)
                if got is not None:
                    return got
        return None

    # Seeding every cell lets inequality-chain bounds (a < b < c ...)
    # trim the ends before any value is known.
    if not propagate(dom, list(range(m))):
        raise ValueError("unsatisfiable puzzle")
    solved = search(dom)
    if solved is None:
        raise ValueError("unsatisfiable puzzle")
    return [d.bit_length() for d in solved]


def solve_batch(data):
    nums = list(map(int, data.split()))
    if not nums:
        return b""
    pos = 1
    out_lines = []
    for _ in range(nums[0]):
        n, k = nums[pos], nums[pos + 1]
        pos += 2
        m = n * n
        givens = nums[pos:pos + m]
        pos += m
        ineq = []
        for _ in range(k):
            r1, c1, r2, c2 = nums[pos:pos + 4]
            pos += 4
            ineq.append((r1 * n + c1, r2 * n + c2))
        grid = solve_one(n, givens, ineq)
        for r in range(n):
            out_lines.append(" ".join(map(str, grid[r * n:(r + 1) * n])))
    return ("\n".join(out_lines) + "\n").encode()


def main():
    in_dir = os.environ.get("MAKEFUN_INPUT_DIR", "/input")
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    name = None
    try:
        files = sorted(os.listdir(in_dir))
    except OSError:
        files = []
    for f in files:
        if os.path.isfile(os.path.join(in_dir, f)):
            name = f
            break
    if name is not None:
        with open(os.path.join(in_dir, name), "rb") as fh:
            data = fh.read()
        result = solve_batch(data)
        stem = name[:-3] if name.endswith(".in") else name
        os.makedirs(out_dir, exist_ok=True)
        with open(os.path.join(out_dir, stem + ".out"), "wb") as fh:
            fh.write(result)
    else:
        sys.stdout.buffer.write(solve_batch(sys.stdin.buffer.read()))


if __name__ == "__main__":
    main()
