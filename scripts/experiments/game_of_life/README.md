# Game of Life comparison

Use a development checkout with Python 3.12+, the installed extension, a
C++20 compiler and Git on macOS or Linux. Run from the repository root.
A full Git history is needed for the original and index-only Python examples
(`8a647d7` and `d1e400f`) and both engine versions in the submodule. The Python
variants all use the same installed extension.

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
