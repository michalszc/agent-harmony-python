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

Each schedule allocates events in blocks of 256 stable slots as needed. Empty
blocks are released. A single surviving event can keep its block allocated.
A bitmap tracks live slots for garbage collection and reuse. Retirement waits
until the engine finishes the batch. The binding detaches references before
releasing them so that a finalizer can register another event safely.

## Measuring performance

From the repository root, run `python scripts/benchmark_schedule.py` with the
native package installed. Rebuild after changing the upstream revision. The
script prints median registration and execution times in milliseconds over
seven runs. It excludes target construction, board initialization and output
hashing. Compare the final epoch and number of spawned events, or the final
board hash for Game of Life, before comparing times.

### Earlier engine comparison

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
127 ms with both the original and optimized builds in that comparison.

### Callback and storage comparison

Run `python scripts/benchmark_schedule_memory.py --size 100000` on macOS
or Linux to measure each lifecycle stage in fresh processes. The repeat
case runs ten ticks with three callbacks. The retire case runs one tick
with all targets becoming inactive. Destruction excludes the externally
owned target list. Peak RSS includes the interpreter, native queues and
Python objects. Its increase during registration is a high-water mark
difference, not an allocation count.

These local medians use seven shuffled rounds with fresh processes on
macOS arm64, CPython 3.12.11, nanobind 3.1.0 and upstream 25c8661. The
baseline is Python revision 146d6d2. Times are milliseconds for 100,000
repeating targets with three callbacks.

| Variant | Register | Execute | Destroy | Peak RSS (MiB) |
| --- | ---: | ---: | ---: | ---: |
| Baseline | 23.21 | 89.07 | 13.35 | 66.47 |
| Method dispatch only | 23.25 | 82.44 | 13.38 | 66.56 |
| Block storage only | 12.21 | 89.31 | 2.49 | 64.64 |
| Both changes | 12.22 | 82.22 | 2.47 | 66.11 |
| Experimental cached phases | 12.12 | 81.57 | 3.12 | 68.94 |

Registration and destruction benefited most from storage changes. Peak
process memory changed little. For the 500 × 500 Game of Life board over ten
ticks, fresh-process registration dropped from 123.6 to 72.9 ms and execution
from 336.8 to 330.1 ms. The regular benchmark reuses the process across
workloads and measured 392.4 to 338.9 ms for execution. Compare results
within the same setup. Initialization, registration and execution are timed
separately and final boards matched.

The private phase executor under `scripts/experiments/schedule_phase_executor`
runs only in a separate experimental build. It adds an observable Python
frame. Caching callback tuples helped some medium-sized stable batches but
slowed others, including large and changing populations. Production keeps
the native phase loops.

## API

::: agent_harmony.schedule.schedule.Schedule

::: agent_harmony.schedule.protocols.ScheduleModel

::: agent_harmony.schedule.protocols.ScheduleTarget

::: agent_harmony.schedule.base.BaseScheduleModel

::: agent_harmony.schedule.base.BaseScheduleTarget
