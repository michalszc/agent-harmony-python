"""Measure field operations in fresh processes, excluding population creation."""

import argparse
import csv
import gc
import json
import subprocess
import sys
from array import array
from statistics import median
from time import perf_counter_ns as clock

from agent_harmony import Field

CASES = (
    [(1000, n) for n in (0, 100, 1000, 10000)]
    + [(500, n) for n in (25000, 125000, 250000)]
    + [(100, 10000)]
)
TIMES = ("construct_ms", "place_ms", "cold_ms", "warm_ns", "turnover_ms")
MEMORY = ("empty_mib", "placed_mib", "indexed_mib", "peak_mib")


def peak() -> float:
    if sys.platform == "win32":
        return 0.0
    import resource

    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / (
        1048576 if sys.platform == "darwin" else 1024
    )


def measure(mode: str, size: int, n: int) -> dict[str, float]:
    agents = [object() for _ in range(n)]
    points = [(i % size, i // size) for i in range(n)]
    coords = None
    if mode == "batch" and n:
        data = array("Q", (v for p in points for v in p))
        coords = memoryview(data).cast("B").cast("Q", (n, 2))
    gc.collect()
    start = clock()
    field: Field[object] = Field(size, size)
    constructed = clock()
    empty = peak()
    begin = clock()
    if coords is None:
        for a, p in zip(agents, points, strict=True):
            field.place(a, p)
    else:
        field.apply_batch(place=agents, place_at=coords)
    placed = clock()
    before = peak()
    cold_start = clock()
    first = field.agent_by_id(1)
    cold = clock()
    indexed = peak()
    assert first is (agents[0] if agents else None)
    lookup = range(1, min(n, 10000) + 1)
    repeats = max(1, 10000 // max(n, 1))
    warm_start = clock()
    for _ in range(repeats if n else 0):
        for key in lookup:
            field.agent_by_id(key)
    warm = clock()
    total = 0
    for i, (a, p) in enumerate(zip(agents, points, strict=True), 1):
        assert field.get(p) is a and field.agent_by_id(i) is a
        assert field.id_of(a) == i
        total += i
    assert total == n * (n + 1) // 2
    churn = clock()
    for _ in range(2):
        for a, p in zip(agents, points, strict=True):
            field.remove(a)
            field.place(a, p)
    done = clock()
    for i, a in enumerate(agents, 1):
        assert field.agent_by_id(2 * n + i) is a
    return dict(
        population=n,
        id_sum=total,
        construct_ms=(constructed - start) / 1e6,
        place_ms=(placed - begin) / 1e6,
        cold_ms=(cold - cold_start) / 1e6,
        warm_ns=(warm - warm_start) / (len(lookup) * repeats) if n else 0,
        turnover_ms=(done - churn) / 1e6,
        empty_mib=empty,
        placed_mib=before,
        indexed_mib=indexed,
        peak_mib=peak(),
    )


def main(metrics: tuple[str, ...] = TIMES) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--worker", nargs=3, help=argparse.SUPPRESS)
    parser.add_argument("--trials", type=int, default=7)
    parser.add_argument(
        "--raw", action="store_true", help="emit each trial instead of medians"
    )
    args = parser.parse_args()
    if args.worker:
        mode, size, n = args.worker
        print(json.dumps(measure(mode, int(size), int(n))))
        return
    if args.trials < 1:
        parser.error("trials must be positive")
    if args.raw and metrics == TIMES:
        metrics += MEMORY
    writer = csv.writer(sys.stdout)
    writer.writerow(["mode", "size", "population", *metrics])
    for size, n in CASES:
        for mode in ("scalar", "batch"):
            cmd = [sys.executable, __file__, "--worker", mode, str(size), str(n)]
            samples = []
            for _ in range(args.trials):
                row = json.loads(subprocess.check_output(cmd))
                samples.append([row[k] for k in metrics])
            for values in (
                samples
                if args.raw
                else [[median(col) for col in zip(*samples, strict=True)]]
            ):
                writer.writerow([mode, size, n, *values])
            sys.stdout.flush()


if __name__ == "__main__":
    main()
