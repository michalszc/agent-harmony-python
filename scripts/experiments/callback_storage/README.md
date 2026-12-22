# Callback storage experiments

The original pool comparison used inline optional slots. The historical
revision `cae4be7` may be unavailable after a squash merge.
The installed package keeps the optional slots. Each patch changes the
pool implementation. The raw patch targets that earlier revision. The empty
patch targets the current pool. The raw variant manages entry lifetimes in a
union. The empty variant constructs every slot and moves the references
out on release. Both use the existing live bitmap for traversal.

On macOS ARM64 with CPython 3.12.11, both candidates reduced slots from
64 to 56 bytes and blocks from 16,424 to 14,376 bytes. Both passed the
59 scheduler tests including the new bitmap boundaries. The empty version
also passed the ASan and UBSan run. Its median registration RSS increase
for 250,000 three-hook agents fell from 89.7 to 84.6 MiB. RSS includes
allocator size classes and spare capacity.

The seven-run scheduler suite showed slower mixed-interval execution with
both variants. In nine fresh randomized pairs of 100,000 agents at intervals
1 through 4, the empty version took 44.09 ms versus 39.78 ms with optional
slots. Moving the repeat flag to the front of the entry also failed to
recover performance. The 5% regression limit ruled out adoption.

## Bound method prototypes

Run these commands from the repository root in the existing development
environment. The builder copies the native sources and headers into a
temporary directory. Each mode gets a separate CMake build directory and
installs only under `build/callback-storage`. Do not distribute these
extensions. Rebuild before measuring a different Python version.

```sh
.venv/bin/python scripts/experiments/callback_storage/build.py
.venv/bin/python scripts/experiments/callback_storage/benchmark.py
.venv/bin/python scripts/experiments/callback_storage/benchmark.py --size 250000 --cases two three
.venv/bin/python scripts/experiments/callback_storage/benchmark.py --size 250000 --cases two three --trace --trials 1
```

The runner verifies the extension location, checks the scheduler suites
and shuffles fresh worker processes across seven rounds. CSV goes to
standard output and test results to standard error. Use the trace run only
for retained Python allocations. Tracing distorts both time and RSS.

* `control` uses production capture, including optional hook lookup.
* `decompose` obtains a bound method normally and then stores its underlying
  function if it matches an ordinary class function with the target as receiver.
* `direct` searches the class hierarchy for ordinary functions on slotted
  targets before binding. Both variants retain owning references and use
  per-hook flags to decide whether to pass the target to vectorcall.
* `combined` adds the experimental always-constructed pool to `direct`.

The last three variants break the documented callable lifetime. Even on
a slotted class without custom descriptors, a user can get a weak reference
to the captured method through the schedule's GC referents. The runner
marks that specific test as a strict expected failure **only** for those
experimental extensions. A pass there requires reviewing the experiment.
No production test is skipped or marked. Other failures stop the run.

## Results with separate slot storage

The compatible layout keeps 256 optional slots and separates their array
from the list node and bitmap. On this host the array fits a 16 KiB
allocation. The benefit varies by allocator. In nine randomized pairs
against the inline-slot baseline, mixed-interval execution took 38.73 ms versus 39.95 ms
at baseline. The three compact callable experiments below use the updated
layout as their control.

Seven-run medians on CPython 3.12.11, 250,000 slotted agents. RSS is the
increase in process high-water mark from immediately before registration
to immediately after. The benchmark counts Python phase calls, so compare
times within this table only.

| Capture | Two hooks, ms | Two hooks, MiB | Three hooks, ms | Three hooks, MiB |
| --- | ---: | ---: | ---: | ---: |
| Control | 32.15 | 69.22 | 29.27 | 84.55 |
| Decompose | 43.86 | 38.50 | 58.39 | 38.56 |
| Direct | 51.41 | 38.55 | 43.59 | 38.59 |
| Combined | 50.91 | 38.53 | 43.23 | 38.44 |

The isolated representations save memory, but their eligibility checks
increase registration time. All three failed the plain-method lifetime
contract. The production implementation retains the callable itself.
