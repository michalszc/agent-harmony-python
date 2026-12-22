# Game of Life comparison

Use a development checkout with Python 3.12+, the installed extension, a
C++20 compiler and Git on macOS or Linux. Run from the repository root.
The Python comparison works without repository history. The frozen
[original](variants/original.py) and [index-only](variants/indexed.py) examples
come from revisions `8a647d7` and `d1e400f`. Keep these snapshots unchanged.
The script derives the mask-only variant from the original and loads the final
example from the working tree. All four use the same installed extension.

Run `.venv/bin/python scripts/experiments/game_of_life/verify.py` to check
all four Python models on the 10 × 10 board for ten epochs without Git
or the native comparison binaries.

Rebuilding the native comparisons still requires the reference repository
and both pinned engine revisions in the submodule.

```sh
git clone https://github.com/Tosiekdev/ABM-frameworks-comparison.git build/callbacks/reference
.venv/bin/python scripts/experiments/game_of_life/build_cpp.py
.venv/bin/python scripts/experiments/game_of_life/compare.py --size 500 --epochs 10
```

Skip the clone if you already have the comparison repository. Pass
`--reference PATH` and, if necessary, `--engine PATH` to the build script.
It reads pinned Git objects without switching branches. Sources are exported
to a temporary directory. Binaries go under `build/game-of-life`. Set `CXX`
to a compiler executable to override `c++`. Rebuild before measuring.

The [reference model](https://github.com/Tosiekdev/ABM-frameworks-comparison/tree/70830a60dc1cd6235ec0bbf7394f2e1216f3860e/game_of_life/AgH/without_visualization)
runs with its original headers (`c3cf391`) and separately with this project's
headers (`25c8661`). The newer Point type needs explicit unsigned coordinate
conversions. The timed driver preserves the original schedule and emits the
board after timing. The reserved control gives the radius-one neighbor vector
capacity for nine entries. The bulk control computes all counts in byte arrays
before each tick and assumes stationary, fully occupied rows. Neither control
modifies the upstream checkout.

The Python mask-only variant substitutes a list comprehension in the baseline.
The runner shuffles all eight variants in each of seven rounds. Every trial
uses a new process. Timings include input reading in setup, report scheduling
separately, and exclude interpreter startup, serialization, checksum calculation
and teardown. The runner verifies matching SHA-256 values for the final board
before reporting medians. Peak RSS includes runtime overhead and allocator
behavior. Compare values on the same host.

## Scaling measurements

```sh
.venv/bin/python scripts/experiments/game_of_life/compare.py --sweep > build/game-of-life/sweep.csv
```

The sweep runs 10 and 100 epochs on all five bundled boards and 1,000
epochs on the three smallest. Each size and epoch pair produces eight rows
after all 56 trials agree. Redirect standard error separately for the Python
version, platform and C++ source revisions. The build prints the compiler
version. To repeat a single case omit `--sweep` and set `--size` and `--epochs`.

- `total_ms` is the median of each trial's setup, registration and execution
  sum. It may differ from the sum of the three separate medians.
- `execute_min_ms` and `execute_max_ms` bound the seven execution times.
- `ns_per_update` and `million_updates_per_second` use the median execution
  time and the number of cells times the number of epochs.
- `relative_to_cpp_original` divides the median execution time by the original
  native model's median for the same input. A value of 1.2 means 20% longer.

## Local results

Median execution milliseconds for ten epochs, using macOS 27.2.1 arm64,
CPython 3.12.11, Apple Clang 21 with `-O3 -DNDEBUG`, and the Python extension
built against engine 25c8661. Every Python variant schedules one agent per
cell. Each of the 13 scenarios produced one matching final board hash across
all eight variants and seven repetitions.

| Model | 100 × 100 | 250 × 250 | 500 × 500 |
| --- | ---: | ---: | ---: |
| Python original | 12.67 | 80.11 | 328.36 |
| Python flat index only | 10.60 | 67.34 | 271.20 |
| Python list mask only | 11.92 | 74.98 | 309.84 |
| Python combined | 10.00 | 61.79 | 251.53 |
| C++ original model and original engine | 6.53 | 46.41 | 205.90 |
| C++ original model and current engine | 10.69 | 67.29 | 271.27 |
| C++ reserved neighbor vector | 4.19 | 26.07 | 106.47 |
| C++ dense bulk control | 0.89 | 5.46 | 23.41 |

On the largest board, ten epochs took 23% less execution time in Python.
Including setup and registration, the median fell from 524 to 462 ms.
The original C++ model and engine took 209 ms including setup. The original
model gathers neighbors separately for each cell, whereas the Python example
counts them in bulk. The specialized C++ bulk control reuses dense byte arrays.
These models measure different data access costs as well as dispatch overhead.

For 100 epochs on the same board, Python executed 25 million updates in
2.42 seconds, about 10.3 million per second. The earlier Python example took
3.18 seconds, the original C++ model took 2.08 seconds, and the dense C++
control took 0.22 seconds. The gap depends on both model and engine choice.
