# API reference

Import `Field`, `Schedule`, `ScheduleModel`, `ScheduleTarget`, and `__version__`
from `agent_harmony`.

## Field

`Field(width, height, *, toroidal=False)` stores one Python agent per cell.
It retains each placed agent and returns the same object from lookups. Agents
are compared by identity. Coordinates are nonnegative `(x, y)` pairs. Bounded
cell access outside the grid raises `IndexError`. Toroidal fields wrap coordinates.

| Method | Behavior |
| --- | --- |
| `place(agent, point)` | Place an agent in an empty cell. Duplicate agents or occupied cells raise `ValueError`. |
| `move(agent, point)` | Move a registered agent. A missing agent raises `KeyError` and an occupied destination raises `ValueError`. |
| `remove(agent)` | Remove a registered agent. A missing agent raises `KeyError`. |
| `get(point)` / `position(agent)` | Return the agent at a cell or the agent's position, with `None` for an empty cell or an absent agent. |
| `neighborhood(point, *, radius=1, moore=True, include_center=False)` | Return neighboring coordinates in row-major order. Use `moore=False` for Manhattan distance. |
| `neighbors(point, ...)` | Return agents in the same neighborhood, skipping empty cells. |

`width`, `height`, and `toroidal` are read-only. Each placed agent has a numeric
handle available through `id_of(agent)`. Use `agent_by_id(handle)` to resolve it.
Both return `None` for a missing registration. Moving preserves a handle, and
removal retires it.

`cell_ids()` and `neighbor_counts(*, radius=1, moore=True, include_center=False)`
return read-only snapshots shaped `(height, width)`. They expose native-endian
`uint64` values and stay valid after later grid changes. Handle `0` marks an
empty cell. Neighbor counts include queries centered on empty cells. Wrapped
cells are counted once.

`apply_batch(*, place=(), place_at=None, move=None, remove=None)` accepts a
sequence of agents and one coordinate row `(x, y)` per placement. Moves use
rows `(handle, x, y)`, and removals use a one-dimensional buffer of handles.
All buffers must be C-contiguous, native-endian `uint64`. Destinations vacated
by the same batch are available for placement or movement. Conflicting or
invalid batches leave the field unchanged.

## Schedule

`Schedule(model)` keeps time and orders events by epoch, then by ascending
`order`, then by insertion. The public protocols describe the required
methods. Classes can inherit from the protocols or satisfy them by defining
the same methods.

| Protocol | Required | Optional |
| --- | --- | --- |
| `ScheduleModel` | `should_end(epoch) -> bool` | `before_step()`, `after_step()` |
| `ScheduleTarget[ModelT]` | `step(model) -> None` | `advance(model)`, `is_active() -> bool` |

- `schedule_once(target, time, *, order=0)` queues one event.
- `schedule_repeating(target, time, *, order=0, interval=1)` repeats at a positive
  interval. A target can stop repetition by returning false from `is_active()`.
- `step()` selects one batch and updates the read-only `epoch`.
- `execute()` steps until the model's stop predicate returns true.

Each batch runs the before hook, all target steps, the available advances, repeat
decisions, and the after hook. New events run in a later batch even if they
use the current epoch. An empty queue advances the epoch by one per step.
A callback exception closes the schedule and propagates with completed model
changes intact. Recursive execution of the same schedule raises `RuntimeError`.

Schedule a target per agent for independently timed actions, as in
[Game of Life](../examples.md#game-of-life). A target can also update a group
or a whole grid in one event.
