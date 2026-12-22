# Performance measurements

Run from the repository root on macOS or Linux with the development
environment installed. The memory measurements use Unix process statistics.
Rebuild the extension after changing native sources or the engine pin.

## Measure the installed implementation

```sh
make install INSTALL_ARGS=--no-build-isolation
.venv/bin/python scripts/benchmark_schedule.py
.venv/bin/python scripts/benchmark_schedule_memory.py
.venv/bin/python scripts/benchmark_callback_storage.py
.venv/bin/python scripts/benchmark_field.py
.venv/bin/python scripts/benchmark_field_memory.py
.venv/bin/python scripts/benchmark_game_of_life.py --size 100 --epochs 10
```

Record the Python and compiler versions, build flags, platform, engine pin
and workload alongside results. Compare runs on the same idle machine.
Check callback counts or final boards before comparing timings. Keep setup,
registration and execution separate. Peak resident memory includes the
interpreter, native allocations and allocator overhead. Run allocation
tracing separately because it affects the measurements.

## Reproduce a comparison

[Game of Life](game_of_life/) runs four Python variants with the same
extension and four native variants. Its Python snapshots survive squash
merges. The native builds read specific commits in two external repositories.
The [field guide](field/) describes sparse and dense workloads and the cost
of building the reverse index.

Historical tables record measurements made during development. Short Python
commit IDs identify the source of a measurement and may disappear after a
squash merge. Run the scripts above for measurements of the current code.

## Isolated prototypes

The [phase executor](schedule_phase_executor/) and [callback storage
experiments](callback_storage/) build private extensions in separate
directories under `build/`. Their source substitutions and patches depend
on the implementation under test. Keep these binaries out of the installed
package. See each experiment for its controls and limitations.
