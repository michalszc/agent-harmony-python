# Field

Import `Field` from `agent_harmony.space.field`, `agent_harmony.space`, or
`agent_harmony`.

::: agent_harmony.space.field.Field

## Initialization and memory

The native grid allocates one slot per coordinate when you create a field.
Even an empty field therefore uses memory proportional to its area. The
identity map grows with the population. Scalar placement reserves room for
the full grid only after the field is at least one quarter occupied and
contains at least 1,024 agents. A placement batch can reserve directly for
the resulting population. Removing agents does not automatically shrink
these tables.

Every placement assigns a handle. You can use `id_of()` and `cell_ids()`
without creating the reverse lookup table. The first `agent_by_id()` call
or batch that moves or removes agents builds that table from the live
population. This takes O(n) time and additional O(n) memory for n agents.
Subsequent reverse lookups take constant time on average. Scalar operations
and placement-only batches keep an existing table synchronized.

If first-lookup latency matters, call `agent_by_id()` with a known handle
during setup. Simulations using only positions, neighbors or masks can
leave the table unallocated.

## Measuring initialization

From the repository root, run `make benchmark BENCHMARK=field` for
timings and `make benchmark BENCHMARK=field_memory` on macOS or Linux
for peak memory. Compare sparse and dense populations separately. Measure
construction, placement and the first reverse lookup independently so
deferred work remains visible. See the [benchmark guide](https://github.com/michalszc/agent-harmony-python/tree/master/benchmarks)
for the workload definitions.
