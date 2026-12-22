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

To measure the simulation, run
`make benchmark BENCHMARK=game_of_life BENCHMARK_ARGS="--size 100 --epochs 10"`
from the repository root on macOS or Linux. The [benchmark guide](https://github.com/michalszc/agent-harmony-python/tree/master/benchmarks)
explains the timing columns and how to verify the final board.
