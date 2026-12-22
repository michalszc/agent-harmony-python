# Isolated phase executor experiment

From the repository root with the development environment installed, run

```sh
.venv/bin/python scripts/experiments/schedule_phase_executor/build.py
.venv/bin/python scripts/experiments/schedule_phase_executor/benchmark.py
```

The build copies the C++ sources and pinned headers into a temporary directory.
It substitutes only the two phase loops and adds trial state to the private
model. It fails if the expected source anchors change. The output under
`build/phase-experiment` requires this directory's executor module and is for
the benchmark subprocesses only. It never replaces the installed extension.

Each subprocess verifies the extension path and the Python caller frame.
The runner executes both scheduler suites in each mode, then reports median
execution milliseconds across seven shuffled rounds. The native control uses
the original loops inside the same experimental binary. Fresh allocates a
list per phase. Reuse refills a list of the same size. Cached checks every
callback identity in order before reusing a tuple. Retirement clears both
collections before releasing events. The C++ engine still selects the batch,
runs model hooks and interleaves activity decisions with rescheduling.

The extra Python frame is visible in profiles and exception tracebacks and
consumes recursion depth. The runner's private collections are also visible
through frame introspection. Matching event traces alone is insufficient to
enable this in production. Never install this test extension as a wheel.

## Batch size sweep

Pass `--sweep` to benchmark.py for 1, 8, 32, 128, 512, 2,048, 8,192,
32,768, 100,000 and 250,000 registrations. The CSV includes minimum, median
and maximum execution milliseconds. Compare each mode with native for the
same workload and size. Registration count equals batch size for dense
populations only. Mixed intervals change the selected set, churn replaces
targets and sparse schedules select one event per epoch. Tiny cases include
timer noise. A faster median at one size does not establish a safe threshold.

On CPython 3.12.11 (macOS arm64), cached step and advance callbacks took
4.24 ms versus 4.91 ms for native dispatch with 10,000 two-method targets
over ten ticks. At 100,000 targets the same strategy was 8% slower. At that
size it was 27% slower with three callbacks and 29% slower on one-time
events at distinct ticks. These comparisons include constructing, checking
and invalidating collections. The sweep does not support a size-only switch.
Keep this experiment separate from normal builds.
