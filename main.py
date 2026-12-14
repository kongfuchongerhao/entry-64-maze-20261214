#!/usr/bin/env python3
"""Exact shortest-path solver for a batch of grid mazes (source only).

Input (stdin, or /input/<id>.in files when stdin is empty):
    T, then T mazes. Each maze: "R C" followed by R rows of C
    characters ('.' open, '#' wall, 'S' start, 'E' exit).
Output: one line per maze, the minimum number of 4-directional
steps from S to E, or -1 when E is unreachable.

Method: hybrid breadth-first search.
  * Bit-parallel BFS first: a whole grid is one Python big integer
    (one bit per cell, row-major, first cell in the most
    significant bit), so expanding a frontier by one step is a
    handful of big-int shifts/ands done in C. Column masks stop
    left/right moves wrapping between rows. This wins when the
    shortest path is short, however large the grid.
  * If the path turns out long (a winding corridor), the per-layer
    big-int cost stops paying off, so after 256 layers with a
    narrow frontier we convert the visited set and continue with a
    plain cell-by-cell BFS on a wall-padded grid (no edge checks).
    That bounds the worst case by the number of open cells.
"""

import os
import sys

# '#' -> '1', every other byte -> '0', for int(..., 2) wall masks.
_WALL_TABLE = bytes(49 if i == 35 else 48 for i in range(256))

# Byte value -> its 8 bits as 0/1 bytes, for visited-set conversion.
_EXPAND = [bytes((b >> k) & 1 for k in range(7, -1, -1)) for b in range(256)]

# (rows, cols) -> (not_first_col, not_last_col, full_mask)
_MASK_CACHE = {}

_SWITCH_DIST = 256
_SWITCH_FRONTIER = 512


def _masks(rows, cols):
    key = (rows, cols)
    got = _MASK_CACHE.get(key)
    if got is None:
        not_first = int((b"0" + b"1" * (cols - 1)) * rows, 2)
        not_last = int((b"1" * (cols - 1) + b"0") * rows, 2)
        full = (1 << (rows * cols)) - 1
        got = (not_first, not_last, full)
        _MASK_CACHE[key] = got
    return got


def _cell_bfs(grid, rows, cols, visited_bits, frontier_bits, dist):
    """Continue BFS cell by cell from a bit-parallel frontier."""
    stride = cols + 2
    wall_row = b"#" * stride
    parts = [wall_row]
    for r in range(rows):
        parts.append(b"#" + grid[r * cols:(r + 1) * cols] + b"#")
    parts.append(wall_row)
    padded = b"".join(parts)
    target = padded.index(69)  # 'E'

    total = rows * cols
    flat = b"".join(_EXPAND[b] for b in visited_bits.to_bytes((total + 7) // 8, "big"))
    flat = flat[len(flat) - total:]
    border = b"\x01" * stride
    seen_parts = [border]
    for r in range(rows):
        seen_parts.append(b"\x01" + flat[r * cols:(r + 1) * cols] + b"\x01")
    seen_parts.append(border)
    visited = bytearray(b"".join(seen_parts))

    frontier = []
    bits = frontier_bits
    while bits:
        low = bits & -bits
        pos = total - low.bit_length()
        r, c = divmod(pos, cols)
        frontier.append((r + 1) * stride + c + 1)
        bits ^= low

    while frontier:
        dist += 1
        nxt = []
        append = nxt.append
        for u in frontier:
            v = u - 1
            if not visited[v] and padded[v] != 35:
                if v == target:
                    return dist
                visited[v] = 1
                append(v)
            v = u + 1
            if not visited[v] and padded[v] != 35:
                if v == target:
                    return dist
                visited[v] = 1
                append(v)
            v = u - stride
            if not visited[v] and padded[v] != 35:
                if v == target:
                    return dist
                visited[v] = 1
                append(v)
            v = u + stride
            if not visited[v] and padded[v] != 35:
                if v == target:
                    return dist
                visited[v] = 1
                append(v)
        frontier = nxt
    return -1


def _distance(grid, rows, cols):
    total = rows * cols
    start = grid.index(83)  # 'S'
    target = 1 << (total - 1 - grid.index(69))  # 'E'
    walls = int(grid.translate(_WALL_TABLE), 2)
    not_first, not_last, full = _masks(rows, cols)
    open_cells = full & ~walls

    frontier = 1 << (total - 1 - start)
    visited = frontier
    dist = 0
    while frontier:
        # Right = index+1 = shift down; left = shift up;
        # down = index+cols; up = index-cols (MSB-first layout).
        frontier = (
            ((frontier & not_last) >> 1)
            | ((frontier & not_first) << 1)
            | (frontier >> cols)
            | (frontier << cols)
        ) & open_cells & ~visited
        dist += 1
        if frontier & target:
            return dist
        visited |= frontier
        if dist >= _SWITCH_DIST and frontier.bit_count() <= _SWITCH_FRONTIER:
            return _cell_bfs(grid, rows, cols, visited, frontier, dist)
    return -1


def solve(data):
    """Solve one batch (bytes) and return the output lines as bytes."""
    tokens = data.split()
    if not tokens:
        return b""
    count = int(tokens[0])
    pos = 1
    out = []
    for _ in range(count):
        rows = int(tokens[pos])
        cols = int(tokens[pos + 1])
        pos += 2
        grid = b"".join(tokens[pos:pos + rows])
        pos += rows
        out.append(str(_distance(grid, rows, cols)))
    return ("\n".join(out) + "\n").encode()


def main():
    data = sys.stdin.buffer.read()
    if data.strip():
        sys.stdout.buffer.write(solve(data))
        return
    # File mode: /input/<id>.in -> /output/<id>.out
    if os.path.isdir("/input"):
        os.makedirs("/output", exist_ok=True)
        for name in sorted(os.listdir("/input")):
            if name.endswith(".in"):
                with open(os.path.join("/input", name), "rb") as fh:
                    result = solve(fh.read())
                out_name = name[:-3] + ".out"
                with open(os.path.join("/output", out_name), "wb") as fh:
                    fh.write(result)


if __name__ == "__main__":
    main()
