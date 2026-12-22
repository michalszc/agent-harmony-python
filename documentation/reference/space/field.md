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

With the extension installed, run `python scripts/benchmark_field.py` and
`python scripts/benchmark_field_memory.py` on macOS or Linux. Compare sparse
and dense populations separately. Measure construction, placement and the
first reverse lookup independently so deferred work remains visible.
The [field benchmarks](https://github.com/michalszc/agent-harmony-python/tree/master/scripts/experiments/field)
describe the workloads and historical results.
