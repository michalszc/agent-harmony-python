# Agent-Harmony Python

Write agent rules in Python and use the [Agent-Harmony C++20 engine](https://github.com/Tosiekdev/Agent-Harmony)
for spatial queries and event ordering. Version 0.1.0 includes two main types.

- [Field](reference/space/field.md) tracks agents on a grid, counts neighbors
  and applies batches of moves atomically.
- [Schedule](reference/schedule/index.md) runs one-time and repeating events.
  Use separate step and advance phases when agents need to decide together
  before publishing their changes.

Start with [installation](getting-started/installation.md) and the
[quick start](getting-started/quickstart.md). The [API reference](reference/index.md)
covers `Field` and `Schedule`. See [examples](examples.md) for the Game of Life model.
