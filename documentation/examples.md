# Examples

## Game of Life

Install the example dependency into the repository's virtual environment:

```bash
make PYTHON=.venv/bin/python install-tools GROUP=examples
```

Run the example with the number of epochs, an input file, and the square
board size:

```bash
.venv/bin/python examples/game_of_life.py 100 board.txt 256
```

The input contains one row of `0` and `1` characters per line. The program
writes the final board in the same format. It uses a toroidal field and
schedules one board update per epoch. The Python rule reads native neighbor
counts, computes births and deaths with NumPy, and applies them in one batch.

## Installation checks

- [Python example](https://github.com/michalszc/agent-harmony-python/blob/master/examples/basic_usage.py)
  prints the installed package version. Run it with `make examples-check`.
- [Basic usage notebook](https://github.com/michalszc/agent-harmony-python/blob/master/examples/basic_usage.ipynb)
  shows the same metadata check. Run `make notebooks-check` to validate its
  saved outputs and structure.
