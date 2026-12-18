# u-anhtan7d123-fastest-python-3-13-maze-shortest-path-8cffe447

[![make.fun](https://make.fun/badge/u-anhtan7d123-fastest-python-3-13-maze-shortest-path-8cffe447.svg)](https://make.fun/bounty/u-anhtan7d123-fastest-python-3-13-maze-shortest-path-8cffe447)
![rank](https://make.fun/badge/u-anhtan7d123-fastest-python-3-13-maze-shortest-path-8cffe447/baburousaburo-a11y/u-anhtan7d123-fastest-python-3-13-maze-shortest-path-8cffe447/rank.svg)
![reward](https://make.fun/badge/u-anhtan7d123-fastest-python-3-13-maze-shortest-path-8cffe447/baburousaburo-a11y/u-anhtan7d123-fastest-python-3-13-maze-shortest-path-8cffe447/reward.svg)

Swift Maze Path Solver: batches of grid mazes (`#` walls, `.` open,
`S` start, `E` exit), one shortest-path length per maze or -1, least
CPU time wins.

How it stays fast in pure Python:

- The whole file is read at once and split into mazes in C. Each maze
  stays as raw bytes: the newline at each row's end is itself a wall
  byte, so no side padding is built — only one wall row above and
  below stops a move off the top or bottom.
- A maze with no walls answers with the Manhattan distance at once.
  A sparse maze first tries for a monotone path (moves only toward
  `E`, so its length is the Manhattan distance) with a bitset dynamic
  program over the rows between `S` and `E`: reachable columns are
  one Python integer per row, propagated sideways through open cells
  by binary lifting, all in C-level bigint operations.
- Otherwise a bidirectional breadth-first search expands the smaller
  frontier one whole level at a time over a `bytearray` grid, marking
  visited cells in place with one byte per side. The first touch of
  the other side's marks is optimal: before the level expands, the
  two visited regions are disjoint, so no path shorter than
  `depth_a + depth_b + 1` exists, and the touch itself is such a
  path. A side whose frontier empties proves there is no path, which
  makes shut-in starts and exits finish almost immediately.

Run: `python3 main.py` — reads the single `/input/<id>.in`, writes
`/output/<id>.out` (`MAKEFUN_INPUT_DIR`/`MAKEFUN_OUTPUT_DIR` override
the dirs). With no input file it reads stdin and writes stdout, for
the public sample check.
