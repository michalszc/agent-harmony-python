# Game of Life

Each cell is an agent in a toroidal `Field`. Before each epoch, the model builds
a mask of live cells and asks the field to count live neighbors across the board.
The `Schedule` calls every agent's `step()` to compute its next state from those
counts, then calls every `advance()` to publish the new state.

## Install from this checkout

This example uses the `mask` option of `Field.neighbor_counts()`. With Python
3.12 or newer, run these commands from the repository root.

```bash
python -m venv .venv
git submodule update --init external/agent-harmony
.venv/bin/python -m pip install .
```

## Run

Run one epoch on the bundled 10 × 10 board from the repository root.

```bash
.venv/bin/python examples/game_of_life/main.py 1 examples/game_of_life/initial_states/10.txt 10
```

The arguments are the number of epochs, the initial state file, and the
board size. The file must have one row per line and one `0` or `1` per cell,
where `1` means alive. The program prints the final board in the same format.

## Initial states

The [initial states](initial_states/) include `10.txt`, `50.txt`, `100.txt`,
`250.txt`, and `500.txt`. The filename gives the board's width and height.
The boards come from the [upstream scenarios](https://github.com/Tosiekdev/ABM-frameworks-comparison/tree/70830a60dc1cd6235ec0bbf7394f2e1216f3860e/game_of_life/test_scenarios)
and retain their [MIT license](initial_states/LICENSE).

## How each cell reads its neighbor count

The field stores a cell at `(x, y)`, and the count snapshot uses `[y, x]`.
Because cells never move, the model computes `y * width + x` once when it
places each cell. For example, position `(3, 2)` on a board of width 10
has index 23. A moving agent would need to update its index on every move.

At the start of each epoch the model builds a temporary list of live flags
in row-major order. Converting that list to bytes produces a one-byte mask
entry per cell. The native field counts neighbors for the whole grid once.
The model casts the two-dimensional snapshot through a byte view to a flat
view of unsigned 64-bit counts. Both views share the same buffer.
Each cell reads its count at the cached index and writes only `next_alive`
during `step`. Waiting until `advance` to update `alive` keeps every cell
on the same generation.

## Measuring the example

On macOS or Linux, run the benchmark from the repository root.

```sh
.venv/bin/python scripts/benchmark_game_of_life.py --size 500 --epochs 10
```

The script reports medians from seven fresh processes. Setup includes reading
the board, creating the cells and filling the field. The script replays field
placement and epoch preparation separately after timing the simulation.
These diagnostics overlap with work already included in setup and execution.

The Python comparison uses frozen example sources with the installed
extension. Changes to the extension can affect every variant. Rebuilding the
native controls requires the external repositories in the comparison guide.

In a historical run on macOS arm64 with CPython 3.12.11, cached indexing and the list comprehension
reduced execution for this case from 328 to 252 ms. Peak process memory rose
from 185 to 194 MiB. The extra space includes a cached integer per cell and
the temporary list. Keeping a second, flat list of cell references did not
improve execution in the mask comparison, so the example keeps just the
original rows. See the [native comparison](../../scripts/experiments/game_of_life/README.md)
for the full methodology and results.
