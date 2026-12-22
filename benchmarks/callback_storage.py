"""Fresh-process callback storage measurements. Use --trace separately for allocations."""

import argparse
import csv
import gc
import json
import subprocess
import sys
import tracemalloc
import weakref
from collections.abc import Callable
from statistics import median
from time import perf_counter_ns as clock

from agent_harmony import Schedule


class State:
    steps = 0
    advances = 0

    def should_end(self, epoch: int) -> bool:
        return epoch >= 10


def record(state: State) -> None:
    state.steps += 1


class One:
    __slots__ = ("__weakref__",)

    def step(self, state: State) -> None:
        record(state)


class Two(One):
    __slots__ = ()

    def advance(self, state: State) -> None:
        state.advances += 1


class Three(Two):
    __slots__ = ()

    def is_active(self) -> bool:
        return True


class Inherited(Three):
    __slots__ = ()


class Retire(Three):
    __slots__ = ()

    def is_active(self) -> bool:
        return False


class Descriptor:
    @property
    def step(self) -> Callable[[State], None]:
        return self.run

    def run(self, state: State) -> None:
        record(state)


class Static:
    step = staticmethod(record)


class Class:
    @classmethod
    def step(cls, state: State) -> None:
        record(state)


class Instance:
    def __init__(self) -> None:
        self.step = record


type Agent = One | Descriptor | Static | Class | Instance
FACTORIES: dict[str, Callable[[], Agent]] = {
    "one": One,
    "two": Two,
    "three": Three,
    "inherited": Inherited,
    "retire": Retire,
    "once": One,
    "descriptor": Descriptor,
    "static": Static,
    "class": Class,
    "instance": Instance,
    "duplicate": Three,
    "mixed": One,
}


def peak() -> float:
    if sys.platform == "win32":
        return 0
    import resource

    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / (
        1048576 if sys.platform == "darwin" else 1024
    )


def measure(case: str, n: int, trace: bool) -> dict[str, float]:
    factory = FACTORIES[case]
    state = State()
    queue: Schedule[State] = Schedule(state)
    start = clock()
    agents: list[Agent]
    if case == "duplicate":
        agents = [factory()] * n
    elif case == "mixed":
        agents = [Three() if i % 2 else One() for i in range(n)]
    else:
        agents = [factory() for _ in range(n)]
    built = clock()
    ref = weakref.ref(agents[0])
    gc.collect()
    before = peak()
    if trace:
        tracemalloc.start()
    begin = clock()
    if case == "once":
        for agent in agents:
            queue.schedule_once(agent, 1)
        del agent
    else:
        queue.schedule_repeating_many(agents, 1)
    registered = clock()
    rss = peak()
    retained = tracemalloc.get_traced_memory()[0] if trace else 0
    if trace:
        tracemalloc.stop()
    del agents
    assert ref() is not None
    run = clock()
    if case in {"once", "retire"}:
        queue.step()
    else:
        queue.execute()
    finished = clock()
    epoch = queue.epoch
    assert epoch == (1 if case in {"once", "retire"} else 10)
    assert state.steps == epoch * n
    advancing = (
        n
        if case in {"two", "three", "duplicate", "inherited", "retire"}
        else n // 2
        if case == "mixed"
        else 0
    )
    assert state.advances == epoch * advancing
    if case in {"once", "retire"}:
        assert ref() is None
    close = clock()
    del queue
    closed = clock()
    gc.collect()
    assert ref() is None
    # Separate Python-level controls, outside scheduler timing and RSS samples.
    probes = [factory() for _ in range(min(n, 10000))]
    t = clock()
    methods = [a.step for a in probes]
    step = clock()
    optional = [getattr(a, "advance", None) for a in probes]
    end = clock()
    assert len(methods) == len(optional)
    return dict(
        events=n,
        epoch=epoch,
        released=ref() is None,
        construct_ms=(built - start) / 1e6,
        registration_ms=(registered - begin) / 1e6,
        execution_ms=(finished - run) / 1e6,
        close_ms=(closed - close) / 1e6,
        register_delta_mib=rss - before,
        peak_registered_mib=rss,
        traced_bytes=retained,
        step_probe_ns=(step - t) / len(probes),
        advance_probe_ns=(end - step) / len(probes),
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--size", type=int, default=10000)
    parser.add_argument("--trials", type=int, default=7)
    parser.add_argument("--trace", action="store_true")
    parser.add_argument("--worker", choices=FACTORIES, help=argparse.SUPPRESS)
    parser.add_argument(
        "--cases", nargs="+", choices=FACTORIES, default=list(FACTORIES)
    )
    args = parser.parse_args()
    if min(args.size, args.trials) < 1:
        parser.error("size and trials must be positive")
    if args.worker:
        print(json.dumps(measure(args.worker, args.size, args.trace)))
        return
    writer = csv.writer(sys.stdout)
    for i, case in enumerate(args.cases):
        cmd = [sys.executable, __file__, "--worker", case, "--size", str(args.size)]
        if args.trace:
            cmd.append("--trace")
        samples = [json.loads(subprocess.check_output(cmd)) for _ in range(args.trials)]
        if not i:
            writer.writerow(["case", *samples[0]])
        writer.writerow([case, *(median(r[k] for r in samples) for k in samples[0])])
        sys.stdout.flush()


if __name__ == "__main__":
    main()
