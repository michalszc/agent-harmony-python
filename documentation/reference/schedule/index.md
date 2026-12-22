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

## Event storage and callback dispatch

The binding keeps the original Python callable alive. For a bound Python
function, it passes the captured receiver directly to the function. Other
callables use the general CPython call path. The receiver can differ from
the scheduled target, for example when a descriptor supplies another
object's method.

Each registration keeps its own references to the original callbacks.
Events share blocks of slots. Empty blocks are released after a batch,
and a single surviving event can keep its block allocated. If a target
has many registrations, account for their lifetimes when measuring memory.

## Measuring performance

Run `make benchmark` from the repository root to measure registration
and execution separately. Use `make benchmark BENCHMARK=callback_storage`
to compare callback shapes and `make benchmark BENCHMARK=schedule_memory`
on macOS or Linux to measure the cost of retaining and retiring events.
See the [benchmark guide](https://github.com/michalszc/agent-harmony-python/tree/master/benchmarks) for workload sizes and metrics.

## API

::: agent_harmony.schedule.schedule.Schedule

::: agent_harmony.schedule.protocols.ScheduleModel

::: agent_harmony.schedule.protocols.ScheduleTarget

::: agent_harmony.schedule.base.BaseScheduleModel

::: agent_harmony.schedule.base.BaseScheduleTarget
