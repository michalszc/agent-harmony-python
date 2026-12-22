# Examples

Start with the [walker](../README.md#quick-start) to move a single agent.
The [typed walkthrough](../documentation/getting-started/quickstart.md)
uses the optional scheduler base classes.

[Game of Life](game_of_life/) schedules one agent per cell on a wrapping
grid. It shows how to share a masked neighbor count across all agents and
apply their decisions in a separate phase. After installing the package,
run one epoch from the repository root.

```bash
python examples/game_of_life/main.py 1 examples/game_of_life/initial_states/10.txt 10
```
