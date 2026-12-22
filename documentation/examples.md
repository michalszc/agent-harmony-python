# Examples

| Example | What it demonstrates | Links |
| --- | --- | --- |
| **Game of Life** | A toroidal `Field`, per-cell agents, and synchronous updates with `Schedule` | [![View on GitHub](https://img.shields.io/badge/View_on-GitHub-181717?logo=github)](https://github.com/michalszc/agent-harmony-python/tree/master/examples/game_of_life) |

## Game of Life performance

The model schedules each cell independently. Once per epoch, it builds a mask
from the current live flags and calls `Field.neighbor_counts` for the whole
board. Each cell has a fixed position, so it can cache its row-major index
and read a flat view of the same count buffer without copying the data.
All cells finish computing their next state before any cell publishes it.

On a 500 × 500 board over 100 epochs, execution fell from 3.18 to 2.42 seconds
on CPython 3.12.11 and macOS arm64. Peak process memory increased from 189 to
199 MiB. The [benchmark guide](https://github.com/michalszc/agent-harmony-python/tree/master/scripts/experiments/game_of_life)
explains how to compare the Python example with the original C++ model.
