# SPDX-License-Identifier: MIT
"""Fastest Python maze shortest-path solver for batches of grid mazes.

Strategy, tuned for least CPU time in pure Python:
  * the whole file is read at once and split into mazes in C; each maze
    stays as raw bytes, so the newline at each row's end is itself a
    wall byte and no side padding is ever built -- only one wall row
    above and below stops a move off the top or bottom;
  * a maze with no walls answers with the Manhattan distance at once,
    and a sparse maze first tries for a monotone path (moves only
    toward E, so its length is the Manhattan distance) with a bitset
    dynamic program over the rows between S and E: reachable columns
    are one Python integer per row, propagated sideways through open
    cells by binary lifting, all in C-level bigint operations;
  * otherwise a bidirectional breadth-first search expands the smaller
    frontier one whole level at a time over a bytearray grid, marking
    visited cells in place with one byte per side. The first touch of
    the other side's marks is optimal: before the level expands, the
    two visited regions are disjoint, so no path shorter than
    depth_a + depth_b + 1 exists, and the touch itself is such a path.
    A side whose frontier empties proves there is no path, which makes
    shut-in starts and exits finish almost immediately.
"""
import os
import sys

# Byte translation for the monotone check: '#' -> 0, open cells -> 1,
# everything else -> 0. int.from_bytes then gives one byte per cell,
# the cell's low bit marking it open.
OPEN_BYTE = bytes(1 if c in b".SE" else 0 for c in range(256))


def monotone(block, stride, sr, sc, er, ec):
    """True when a path from S to E moving only toward E exists."""
    dr = 1 if er > sr else -1
    dc = 1 if ec > sc else -1
    c_lo = sc if sc < ec else ec
    width = abs(ec - sc) + 1
    # Seed bit: S's column, in the one-byte-per-cell layout where the
    # leftmost column is the most significant byte.
    reach = 1 << (8 * (width - 1 - (sc - c_lo)))
    target = 1 << (8 * (width - 1 - (ec - c_lo)))
    r = sr
    while True:
        base = r * stride + c_lo
        row = block[base:base + width].translate(OPEN_BYTE)
        open_bits = int.from_bytes(row, "big")
        reach &= open_bits
        if reach:
            # Propagate sideways toward E through open cells by binary
            # lifting: run_k marks landing cells whose k cells back to
            # the seed are all open, so a jump of k never crosses a wall.
            run = open_bits
            k = 8
            if dc > 0:  # toward larger columns is toward smaller bits
                while k <= 8 * width:
                    reach |= (reach >> k) & run
                    run &= run >> k
                    k <<= 1
            else:
                while k <= 8 * width:
                    reach |= (reach << k) & run
                    run &= run << k
                    k <<= 1
            if r == er:
                return bool(reach & target)
        elif r == er:
            return False
        r += dr


def bfs(block, stride, start, exit_):
    """Bidirectional BFS; block is one maze's bytes without trailing LF."""
    grid = bytearray(b"#" * stride)
    grid += block
    grid += b"\n"
    grid += b"#" * stride
    s = start + stride
    e = exit_ + stride
    grid[s] = 1
    grid[e] = 2
    front_a = [s]
    front_b = [e]
    depth_a = 0
    depth_b = 0
    w = stride
    while front_a and front_b:
        if len(front_a) <= len(front_b):
            depth_a += 1
            new = []
            append = new.append
            for p in front_a:
                n = p + 1
                v = grid[n]
                if v == 46:  # '.'
                    grid[n] = 1
                    append(n)
                elif v == 2:
                    return depth_a + depth_b
                n = p - 1
                v = grid[n]
                if v == 46:
                    grid[n] = 1
                    append(n)
                elif v == 2:
                    return depth_a + depth_b
                n = p + w
                v = grid[n]
                if v == 46:
                    grid[n] = 1
                    append(n)
                elif v == 2:
                    return depth_a + depth_b
                n = p - w
                v = grid[n]
                if v == 46:
                    grid[n] = 1
                    append(n)
                elif v == 2:
                    return depth_a + depth_b
            front_a = new
        else:
            depth_b += 1
            new = []
            append = new.append
            for p in front_b:
                n = p + 1
                v = grid[n]
                if v == 46:
                    grid[n] = 2
                    append(n)
                elif v == 1:
                    return depth_a + depth_b
                n = p - 1
                v = grid[n]
                if v == 46:
                    grid[n] = 2
                    append(n)
                elif v == 1:
                    return depth_a + depth_b
                n = p + w
                v = grid[n]
                if v == 46:
                    grid[n] = 2
                    append(n)
                elif v == 1:
                    return depth_a + depth_b
                n = p - w
                v = grid[n]
                if v == 46:
                    grid[n] = 2
                    append(n)
                elif v == 1:
                    return depth_a + depth_b
            front_b = new
    return -1


def solve(data):
    answers = []
    append = answers.append
    for block in data.split(b"\n\n"):
        if block.endswith(b"\n"):
            block = block[:-1]
        if not block:
            continue
        nl = block.find(b"\n")
        cols = len(block) if nl < 0 else nl
        stride = cols + 1
        start = block.find(b"S")
        exit_ = block.find(b"E")
        sr, sc = divmod(start, stride)
        er, ec = divmod(exit_, stride)
        manhattan = abs(sr - er) + abs(sc - ec)
        if manhattan == 1:
            append("1")
            continue
        walls = block.count(35)  # '#'
        if walls == 0:
            append(str(manhattan))
            continue
        rows = (len(block) + 1) // stride
        # A monotone path, when one exists, is optimal and the bitset
        # check is far cheaper than searching an open grid cell by
        # cell. It only pays on larger, sparse mazes: dense mazes
        # rarely have one, and small mazes search faster than the
        # check's setup.
        if (manhattan >= 64 and walls * 10 <= rows * cols * 3
                and (abs(sr - er) + 1) * (abs(sc - ec) + 1) >= 4096
                and sr != er and sc != ec
                and monotone(block, stride, sr, sc, er, ec)):
            append(str(manhattan))
            continue
        append(str(bfs(block, stride, start, exit_)))
    return ("\n".join(answers) + "\n").encode()


def main():
    in_dir = os.environ.get("MAKEFUN_INPUT_DIR", "/input")
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    try:
        names = [name for name in os.listdir(in_dir) if name.endswith(".in")]
    except OSError:
        names = []
    if names:
        name = sorted(names)[0]
        with open(os.path.join(in_dir, name), "rb") as fh:
            answer = solve(fh.read())
        os.makedirs(out_dir, exist_ok=True)
        with open(os.path.join(out_dir, name[:-3] + ".out"), "wb") as fh:
            fh.write(answer)
    else:
        # Local sample check: piped stdin in, stdout out.
        sys.stdout.buffer.write(solve(sys.stdin.buffer.read()))


if __name__ == "__main__":
    main()
