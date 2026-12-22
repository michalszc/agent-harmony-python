"""Measure registration and execution separately. Run from the repository root."""

import gc
import hashlib
import sys
from importlib import import_module
from pathlib import Path
from statistics import median
from time import perf_counter_ns

from agent_harmony import BaseScheduleTarget, Schedule

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
example = import_module("examples.game_of_life.main")


class State:
    def __init__(self, end: int) -> None:
        self.end = end
        self.schedule = Schedule(self)
        self.spawned = 0

    def should_end(self, epoch: int) -> bool:
        return epoch >= self.end


class Empty:
    __slots__ = ()

    def step(self, model: State) -> None:
        pass


class Two(Empty):
    __slots__ = ()

    def advance(self, model: State) -> None:
        pass


class Full(BaseScheduleTarget[State]):
    __slots__ = ()

    def step(self, model: State) -> None:
        pass


class Retiring:
    __slots__ = ()

    def step(self, model: State) -> None:
        model.schedule.schedule_once(Empty(), model.schedule.epoch + 1)
        model.spawned += 1

    def is_active(self) -> bool:
        return False


def measure(case: str, size: int) -> tuple[float, float, str]:
    if case == "life":
        path = ROOT / f"examples/game_of_life/initial_states/{size}.txt"
        life = example.Life(path.read_text(encoding="ascii").splitlines(), 10)
        gc.collect()
        start = perf_counter_ns()
        schedule = example.schedule_life(life)
        registered = perf_counter_ns()
        schedule.execute()
        finished = perf_counter_ns()
        result = hashlib.sha256("".join(life.rows()).encode()).hexdigest()
    else:
        state = State(size if case == "sparse" else 10)
        queue = state.schedule
        factory = Full if case == "full" else Retiring if case == "churn" else Empty
        if case == "two":
            agents: list[Empty | Full | Retiring] = [Two() for _ in range(size)]
        elif case == "heterogeneous":
            agents = [Empty() if i % 2 else Full() for i in range(size)]
        elif case == "duplicate":
            agents = [Full()] * size
        else:
            agents = [factory() for _ in range(size)]
        gc.collect()
        start = perf_counter_ns()
        if case == "sparse":
            for tick, agent in enumerate(agents, 1):
                queue.schedule_once(agent, tick)
        elif case == "mixed":
            for i, agent in enumerate(agents):
                queue.schedule_repeating(agent, 1, interval=i % 4 + 1)
        else:
            queue.schedule_repeating_many(agents, 1)
        registered = perf_counter_ns()
        queue.execute()
        finished = perf_counter_ns()
        result = f"{queue.epoch}/{state.spawned}"
        if queue.epoch != state.end or state.spawned != (
            size if case == "churn" else 0
        ):
            raise RuntimeError(f"Unexpected result for {case}: {result}")
    return (registered - start) / 1e6, (finished - registered) / 1e6, result


def main() -> None:
    print("case,size,registration_ms,execution_ms,epoch_or_digest")
    for case, sizes in [
        ("empty", (1000, 10000, 100000, 250000)),
        ("two", (1000, 10000, 100000, 250000)),
        ("duplicate", (100000,)),
        ("heterogeneous", (100000,)),
        ("full", (1000, 10000, 100000, 250000)),
        ("mixed", (100000,)),
        ("churn", (100000,)),
        ("sparse", (100000,)),
        ("life", (100, 500)),
    ]:
        for size in sizes:
            samples = [measure(case, size) for _ in range(7)]
            registration, execution, results = zip(*samples, strict=True)
            if len(set(results)) != 1:
                raise RuntimeError(f"Inconsistent results for {case} {size}")
            print(
                f"{case},{size},{median(registration):.3f},{median(execution):.3f},{results[0]}",
                flush=True,
            )


if __name__ == "__main__":
    main()
