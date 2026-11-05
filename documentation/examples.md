# Examples

## Game of Life

Install the example dependency into the repository's virtual environment.

```bash
make PYTHON=.venv/bin/python install-tools GROUP=examples
```

Run the example with the number of epochs, an input file, and the square
board size.

```bash
.venv/bin/python examples/game_of_life.py 100 board.txt 256
```

The input contains one row of `0` and `1` characters per line. The program
writes the final board in the same format. It uses a toroidal field and
schedules one board update per epoch. The Python rule reads native neighbor
counts, computes births and deaths with NumPy, and applies them in one batch.

### Benchmark

Run the benchmark with a clone of
[ABM-frameworks-comparison](https://github.com/Tosiekdev/ABM-frameworks-comparison)
that contains revision `70830a60dc1cd6235ec0bbf7394f2e1216f3860e`.

```bash
.venv/bin/python examples/benchmark_game_of_life.py --reference /path/to/ABM-frameworks-comparison
```

The runner builds the pinned headless C++ model with C++20 and `-O3 -DNDEBUG`
against the same Agent-Harmony headers as the Python extension. It checks the
final board on every run. The timed section includes scheduling and updates
and excludes setup, file I/O, and final board formatting.

On an Apple M4 Pro with Python 3.12.11 and Apple Clang 21.0.0, the five-run
medians for 100 generations on a seeded 256 × 256 torus were:

| Implementation | Median |
| --- | ---: |
| Python `Field` + `Schedule` | 0.357 s |
| C++ per-cell agents + scheduler | 0.918 s |
| Standard-library Python | 0.886 s |

The Python binding example took 0.389 times the C++ reference's elapsed time.
It schedules one event per generation and stores live cells, while the C++
reference schedules an agent for every cell. The timings include those design
differences.

## Installation checks

- [Python example](https://github.com/michalszc/agent-harmony-python/blob/master/examples/basic_usage.py)
  prints the installed package version. Run it with `make examples-check`.
- [Basic usage notebook](https://github.com/michalszc/agent-harmony-python/blob/master/examples/basic_usage.ipynb)
  shows the same metadata check. Run `make notebooks-check` to validate its
  saved outputs and structure.
