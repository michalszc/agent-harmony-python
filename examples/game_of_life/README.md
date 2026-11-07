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
