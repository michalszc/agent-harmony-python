import gc
import weakref
from collections.abc import Callable
from dataclasses import dataclass, field

import pytest

import agent_harmony


@dataclass
class Model:
    end: int
    trace: list[str] = field(default_factory=list)
    schedule: agent_harmony.Schedule["Model"] | None = None

    def should_end(self, epoch: int) -> bool:
        return epoch >= self.end

    def before_step(self) -> None:
        self.trace.append("before")

    def after_step(self) -> None:
        self.trace.append("after")


@dataclass
class Target:
    name: str
    active: bool = True

    def step(self, model: Model) -> None:
        model.trace.append(self.name)

    def advance(self, model: Model) -> None:
        model.trace.append(f"advance {self.name}")

    def is_active(self) -> bool:
        return self.active


def test_native_schedule_orders_phases_and_repeats() -> None:
    model = Model(3)
    schedule = agent_harmony.Schedule(model)
    schedule.schedule_once(Target("late"), 1, order=2)
    schedule.schedule_repeating(Target("repeat"), 1, interval=2)
    schedule.schedule_once(Target("tie"), 1)
    schedule.execute()

    assert schedule.epoch == 3
    assert model.trace == [
        "before",
        "repeat",
        "tie",
        "late",
        "advance repeat",
        "advance tie",
        "advance late",
        "after",
        "before",
        "repeat",
        "advance repeat",
        "after",
    ]


def test_same_epoch_insertion_is_deferred_and_targets_are_released() -> None:
    model = Model(1)
    schedule = agent_harmony.Schedule(model)
    model.schedule = schedule
    late = Target("later")

    class Insert:
        def step(self, model: Model) -> None:
            assert model.schedule is not None
            model.schedule.schedule_once(late, model.schedule.epoch)

    insert = Insert()
    reference = weakref.ref(insert)
    schedule.schedule_once(insert, 0)
    del insert
    assert reference() is not None
    schedule.step()
    assert model.trace == ["before", "after"]
    assert reference() is None
    schedule.step()
    assert model.trace == [
        "before",
        "after",
        "before",
        "later",
        "advance later",
        "after",
    ]

    inactive = Target("inactive", active=False)
    inactive_ref = weakref.ref(inactive)
    schedule.schedule_repeating(inactive, 0)
    del inactive
    schedule.step()
    assert inactive_ref() is None

    model_ref = weakref.ref(model)
    del model, schedule
    gc.collect()
    assert model_ref() is None


def test_invalid_times_and_callback_failure() -> None:
    model = Model(2)
    schedule = agent_harmony.Schedule(model)
    model.schedule = schedule
    schedule.step()
    with pytest.raises(ValueError):
        schedule.schedule_once(Target("past"), 0)
    with pytest.raises(ValueError):
        schedule.schedule_repeating(Target("invalid"), 1, interval=0)

    class Recursive:
        def step(self, model: Model) -> None:
            assert model.schedule is not None
            model.trace.append("changed")
            model.schedule.step()

    schedule.schedule_once(Recursive(), 1)
    with pytest.raises(RuntimeError, match="already running"):
        schedule.execute()
    assert schedule.epoch == 1 and model.trace[-1] == "changed"
    with pytest.raises(RuntimeError, match="closed"):
        schedule.step()


def test_schedule_captures_callbacks_when_registered() -> None:
    model = Model(2)
    schedule = agent_harmony.Schedule(model)
    lookups: list[str] = []

    class Agent:
        name = "original"

        @property
        def step(self) -> Callable[[Model], None]:
            lookups.append("step")
            name = self.name

            def record(state: Model) -> None:
                state.trace.append(name)

            return record

    class DynamicAgent:
        def __getattr__(self, key: str) -> Callable[[Model], None]:
            lookups.append(key)
            if key == "step":
                return self.record
            raise AttributeError(key)

        def record(self, state: Model) -> None:
            state.trace.append("dynamic")

    agent = Agent()
    schedule.schedule_repeating(agent, 1)
    schedule.schedule_repeating(DynamicAgent(), 1)
    agent.name = "changed"
    schedule.execute()

    assert lookups == ["step", "step", "advance", "is_active"]
    assert model.trace == ["before", "original", "dynamic", "after"] * 2


def test_schedule_propagates_errors_resolving_optional_callbacks() -> None:
    class Agent:
        def step(self, state: Model) -> None:
            state.trace.append("unexpected step")

        @property
        def is_active(self) -> Callable[[], bool]:
            raise LookupError("optional hook lookup failed")

    model = Model(1)
    schedule = agent_harmony.Schedule(model)
    with pytest.raises(LookupError, match="optional hook lookup failed"):
        schedule.schedule_repeating(Agent(), 1)

    schedule.schedule_repeating(Target("registered"), 1)
    schedule.execute()
    assert model.trace == ["before", "registered", "advance registered", "after"]


def test_one_batch_target_can_update_a_field_each_epoch() -> None:
    model = Model(3)
    schedule = agent_harmony.Schedule(model)
    grid: agent_harmony.Field[Target] = agent_harmony.Field(4, 1)
    agent = Target("grid")
    grid.place(agent, (0, 0))

    class Batch:
        def step(self, model: Model) -> None:
            position = grid.position(agent)
            assert position is not None
            grid.move(agent, (position[0] + 1, 0))

    schedule.schedule_repeating(Batch(), 1)
    schedule.execute()
    assert grid.position(agent) == (3, 0)


def test_schedule_bases_keep_required_methods_abstract() -> None:
    with pytest.raises(TypeError, match="should_end"):
        agent_harmony.BaseScheduleModel()  # type: ignore[abstract]
    with pytest.raises(TypeError, match="step"):
        agent_harmony.BaseScheduleTarget[Model]()  # type: ignore[abstract]


def test_schedule_base_defaults_allow_repetition() -> None:
    class State(agent_harmony.BaseScheduleModel):
        count = 0

        def should_end(self, epoch: int) -> bool:
            return epoch >= 2

    class Agent(agent_harmony.BaseScheduleTarget[State]):
        def step(self, model: State) -> None:
            model.count += 1

    state = State()
    agent = Agent()
    assert agent.is_active() is True

    schedule = agent_harmony.Schedule(state)
    schedule.schedule_repeating(agent, 1)
    schedule.execute()
    assert state.count == 2


def test_schedule_base_hooks_can_be_overridden() -> None:
    trace: list[str] = []

    class State(agent_harmony.BaseScheduleModel):
        def should_end(self, epoch: int) -> bool:
            return epoch >= 2

        def before_step(self) -> None:
            trace.append("before")

        def after_step(self) -> None:
            trace.append("after")

    class Agent(agent_harmony.BaseScheduleTarget[State]):
        def step(self, model: State) -> None:
            trace.append("step")

        def advance(self, model: State) -> None:
            trace.append("advance")

        def is_active(self) -> bool:
            trace.append("active")
            return False

    schedule = agent_harmony.Schedule(State())
    schedule.schedule_repeating(Agent(), 1)
    schedule.execute()
    assert trace == ["before", "step", "advance", "active", "after", "before", "after"]
