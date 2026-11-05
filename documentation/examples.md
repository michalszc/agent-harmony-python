# Examples

## Game of Life

Run the example with the number of epochs, an input file, and the square
board size.

```bash
.venv/bin/python examples/game_of_life.py 100 board.txt 256
```

The input contains one row of `0` and `1` characters per line. The program
writes the final board in the same format. Every cell in the toroidal field
has an agent with an `alive` flag, and each agent has its own repeating event.
In `step`, each agent reads its neighbors and computes its next state. Once
all steps finish, the scheduler calls each agent's `advance` to publish the
new state.
