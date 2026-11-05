# Examples

## Game of Life

The [Game of Life README](https://github.com/michalszc/agent-harmony-python/tree/master/examples/game_of_life)
covers setup, the input format, and bundled starting boards.

From the repository root, run one generation on the 10 × 10 board.

```bash
.venv/bin/python examples/game_of_life/main.py 1 examples/game_of_life/initial_states/10.txt 10
```

The input contains one row of `0` and `1` characters per line. The program
writes the final board in the same format. Every cell in the toroidal field
has an agent with an `alive` flag, and each agent has its own repeating event.
In `step`, each agent reads its neighbors and computes its next state. Once
all steps finish, the scheduler calls each agent's `advance` to publish the
new state.
