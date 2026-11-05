# Game of Life

Each cell is an agent in a toroidal `Field`. The `Schedule` calls every agent's
`step()` to compute its next state from its neighbors, then calls every
`advance()` to publish the new state.

## Install from PyPI

Use Python 3.12 or newer. Open a terminal in an empty directory and install
Agent-Harmony 0.1.0 or later from PyPI.

```bash
pip install "agent-harmony>=0.1.0"
```

## Run

Open [main.py](main.py) and [10.txt](initial_states/10.txt) on GitHub. Save the
raw contents of both files to your current directory using those filenames.
Run one epoch on the 10 × 10 board.

```bash
.venv/bin/python main.py 1 10.txt 10
```

The arguments are the number of epochs, the initial state file, and the
board size. The file must have one row per line and one `0` or `1` per cell,
where `1` means alive. The program prints the final board in the same format.

## Initial states

The [initial states](initial_states/) include `10.txt`, `50.txt`, `100.txt`,
`250.txt`, and `500.txt`. The filename gives the board's width and height.
The boards come from the [upstream scenarios](https://github.com/Tosiekdev/ABM-frameworks-comparison/tree/70830a60dc1cd6235ec0bbf7394f2e1216f3860e/game_of_life/test_scenarios)
and retain their [MIT license](initial_states/LICENSE).
