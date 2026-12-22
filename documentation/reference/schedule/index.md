# Schedule

Import the scheduler, protocols, and base classes from `agent_harmony.schedule`
or `agent_harmony`. A model or target can implement the minimum protocol
directly or inherit a base class with default hooks. See [Examples](../../examples.md)
for a simulation with one target per cell.

## Repeating populations

Use `schedule_repeating_many` when targets share a start time, priority and
interval. Each registration keeps its own place in the queue and makes its own
repeat decision, even when the same object appears twice. The schedule captures
methods at registration. Replacing a method later does not change an existing
registration.

The native engine can sort large queues with many shared times into a backlog.
It merges newly queued events with that backlog by time, priority and insertion
order. Selection finishes before the first hook runs. Events added by a callback
wait for a later batch, even when scheduled for the current epoch.

Python still runs once per target for each supplied callback. For agents that
only need `step`, implementing the minimum protocol avoids calling the default
`advance` and `is_active` methods on every tick.

## Measuring performance

From the repository root, run `python scripts/benchmark_schedule.py` with the
native package installed. Rebuild after changing the upstream revision. The
script prints median registration and execution times in milliseconds over
seven runs. It excludes target construction, board initialization and output
hashing. Compare the final epoch and number of spawned events, or the final
board hash for Game of Life, before comparing times.

The following local measurements used CPython 3.12.11 and nanobind 3.1.0 on
macOS arm64. Each column shows execution time in milliseconds. The first two
columns use the same Python bindings with different upstream revisions. The
last adds direct CPython callback dispatch and speed optimization for the
scheduler translation unit.

| Workload | Original 6aacddb | Backlog 25c8661 | Optimized bindings |
| --- | ---: | ---: | ---: |
| 100,000 step-only agents, 10 ticks | 84.1 | 41.1 | 37.8 |
| 100,000 agents with both default hooks, 10 ticks | 210.2 | 171.6 | 164.1 |
| 100,000 agents with intervals 1–4, through tick 10 | 74.3 | 58.3 | 57.6 |
| 100,000 one-time events on separate ticks | 30.3 | 32.5 | 30.9 |
| Game of Life, 500 × 500 cells, 10 ticks | 520.0 | 392.2 | 389.8 |

Dense schedules benefited most. Sparse queues still use the heap, and the
small difference in sparse timings varied across runs. Registration cost
remains separate. For example, registering the 500 × 500 board took about
127 ms with both the original and final builds.

## API

::: agent_harmony.schedule.schedule.Schedule

::: agent_harmony.schedule.protocols.ScheduleModel

::: agent_harmony.schedule.protocols.ScheduleTarget

::: agent_harmony.schedule.base.BaseScheduleModel

::: agent_harmony.schedule.base.BaseScheduleTarget
