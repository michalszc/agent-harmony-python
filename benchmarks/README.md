# Benchmarks

Use the [development setup](../CONTRIBUTING.md#environment-setup) and run
commands from the repository root. The full suite runs on macOS and Linux
with CPython 3.12 or newer. Memory measurements use Unix process statistics.
On Windows you can run the scheduler, callback and field timing workloads.
Ignore zero memory values on Windows.

## Run a workload

Each command writes CSV to standard output. Redirect it to a file to keep
a baseline. The Make target uses the repository's Python environment.
Running `make benchmark` selects `schedule` by default.

```sh
make benchmark
make benchmark BENCHMARK=schedule_memory BENCHMARK_ARGS="--size 100000"
make benchmark BENCHMARK=callback_storage BENCHMARK_ARGS="--cases one two three --size 10000"
make benchmark BENCHMARK=field
make benchmark BENCHMARK=field_memory
make benchmark BENCHMARK=game_of_life BENCHMARK_ARGS="--size 100 --epochs 10"
```

You can also run the corresponding Python script directly, for example
`python benchmarks/game_of_life.py --size 100 --epochs 10` in the active
environment. The scripts use the installed extension. After changing
native code or the engine pin, rebuild with
`make install INSTALL_ARGS=--no-build-isolation`.

## Read the results

| Workload | What to compare |
| --- | --- |
| `schedule` | Registration and execution for shared and mixed intervals, duplicate targets, churn, sparse events and Game of Life. Check the final epoch and spawn count or board digest first. |
| `schedule_memory` | Compare ten repeating ticks with retirement after one tick. Queue destruction excludes the separately owned target list. |
| `callback_storage` | Compare registration, execution and release for different callable types. The lookup probes run separately. Use `--trace --trials 1` for retained Python allocations in a separate run. |
| `field` | Compare scalar and batch placement at the same occupancy. Agent creation is excluded. The first reverse lookup builds the index. Warm lookup cost is per call. |
| `field_memory` | Compare peak resident memory after construction, placement and indexing. Check sparse and dense populations separately. |
| `game_of_life` | Compare board setup, registration and execution for the same size and epoch count. The placement and preparation diagnostics replay work already measured. |

Times ending in `_ms` are milliseconds and `_ns` indicates nanoseconds.
Peak resident memory in MiB includes Python, native allocations and allocator
overhead. A zero increase means the process stayed within its previous peak.
It may still have allocated memory.

## Compare revisions

1. Record the Git revision, engine pin, Python version, compiler, build flags,
   operating system and hardware. Use the same idle machine for both builds.
2. Run the same command and arguments for each revision. Keep the output
   files separate and compare matching rows. For Game of Life, use one of
   the bundled sizes (10, 50, 100, 250 or 500) and check that SHA-256 agrees.
3. Compare medians across repeated runs. Defaults use seven trials per case.
   The scheduler repeats within one interpreter. The other scripts start a
   fresh worker per trial. For field measurements, `--raw --trials 15` shows
   individual samples when a difference is close to the run-to-run variation.
4. Investigate changes that persist across runs. Check which phase changed
   and whether lower execution time came with higher setup or memory costs.

CI exercises small workloads for correctness. Full measurements are opt-in.
