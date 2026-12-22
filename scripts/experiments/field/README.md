# Field initialization benchmarks

From the repository root, build the local extension and run the measurements
with a development environment on macOS or Linux.

```sh
make install INSTALL_ARGS=--no-build-isolation
.venv/bin/python scripts/benchmark_field.py
.venv/bin/python scripts/benchmark_field_memory.py
.venv/bin/python scripts/benchmark_field.py --raw --trials 15
```

Each row uses fresh processes. The default is seven trials with medians.
Raw timing output also includes memory columns. Inputs are prebuilt Python
objects, row-major points and, for batches, a contiguous coordinate buffer.
Construction measures the empty grid. Placement includes Python iteration
for scalar calls. Cold lookup requests handle 1 once. Warm lookup cycles
through up to 10,000 sequential handles. Turnover removes and replaces
each agent twice with the index active. The worker checks identity, handle
assignment and membership. Empty cases measure setup overhead only.

RSS is the cumulative process high-water mark in MiB, including interpreter,
input objects, temporary buffers and allocator overhead. Compare placed
and indexed peaks separately. The peak after turnover can be higher still.

## Example results

Apple Silicon, macOS, CPython 3.12.11, release extension. The same worker
ran against the original bindings at `ee403e7` and the optimized bindings
at `5d119c0` in randomized pairs. The sparse cases used 15 pairs each
and the dense case used seven. Times are medians in milliseconds.

| Grid | Agents | Scalar before | Scalar after | Batch before | Batch after |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1000 × 1000 | 100 | 0.023 | 0.019 | 0.028 | 0.020 |
| 1000 × 1000 | 1,000 | 0.115 | 0.095 | 0.130 | 0.091 |
| 1000 × 1000 | 10,000 | 1.024 | 0.859 | 1.233 | 0.801 |
| 500 × 500 | 250,000 | 53.76 | 42.12 | 71.67 | 40.03 |

Dense scalar placement ranged from 49.46–55.68 ms before and 35.82–45.37 ms
after. The corresponding peak through placement fell from 89.47 to 73.39 MiB.
The first reverse lookup took 10.05 ms and raised the peak to 84.94 MiB.
Warm lookups took 28.6 ns each versus 27.8 ns before. Applications that
resolve handles immediately should include the cold cost in comparisons.
At 1% occupancy the cold cost was 0.18 ms, about the entire scalar placement
saving. The sparse grid construction medians stayed within 4% of baseline.

In a separate seven-run scalar policy comparison on the full board, lazy
indexing with standard growth took 56.0 ms, reserving at 25% took 48.3 ms
and unconditional reservation took 46.3 ms. At 1% occupancy, unconditional
reservation raised placement from 1.18 to 1.66 ms and allocated buckets
for the whole grid. This experiment used a separate configurable build.
Compare policies within that experiment only. Thresholds and absolute
timings depend on the allocator and standard library.
