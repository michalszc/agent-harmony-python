"""Process-isolated peak RSS and event lifecycle timings on macOS and Linux."""

import argparse
import gc
import json
import resource
import subprocess
import sys
from statistics import median
from time import perf_counter_ns

from agent_harmony import Schedule


class State:
    def should_end(self, epoch: int) -> bool:
        return epoch >= 10


class Target:
    __slots__ = ("active",)

    def __init__(self, active: bool) -> None:
        self.active = active

    def step(self, state: State) -> None:
        pass

    def advance(self, state: State) -> None:
        pass

    def is_active(self) -> bool:
        return self.active


def peak() -> float:
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / (
        1048576 if sys.platform == "darwin" else 1024
    )


def measure(n: int, retire: bool) -> list[float]:
    gc.collect()
    t = perf_counter_ns()
    targets = [Target(not retire) for _ in range(n)]
    a = perf_counter_ns()
    initial = peak()
    queue = Schedule(State())
    queue.schedule_repeating_many(targets, 1)
    b = perf_counter_ns()
    registered = peak()
    if retire:
        queue.step()
    else:
        queue.execute()
    c = perf_counter_ns()
    del queue
    end = perf_counter_ns()
    return [
        (a - t) / 1e6,
        (b - a) / 1e6,
        (c - b) / 1e6,
        (end - c) / 1e6,
        registered - initial,
        peak(),
    ]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--size", type=int, default=100000)
    parser.add_argument("--worker", choices=["repeat", "retire"])
    args = parser.parse_args()
    if args.worker:
        print(json.dumps(measure(args.size, args.worker == "retire")))
        return
    print(
        "case,size,construct_ms,register_ms,run_ms,destroy_ms,register_peak_delta_MiB,peak_MiB"
    )
    for mode in ("repeat", "retire"):
        cmd = [sys.executable, __file__, "--size", str(args.size), "--worker", mode]
        rows = [json.loads(subprocess.check_output(cmd)) for _ in range(7)]
        print(
            mode,
            args.size,
            *(round(median(col), 3) for col in zip(*rows, strict=True)),
            sep=",",
        )


if __name__ == "__main__":
    main()
