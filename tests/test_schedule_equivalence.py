"""Black-box ordering and ownership checks shared by all scheduler builds."""

import gc
import random
import sys
import weakref
from collections.abc import Callable
from functools import update_wrapper
from types import FrameType

import pytest

from agent_harmony import Schedule


class State:
    def __init__(self) -> None:
        self.trace: list[str] = []
        self.queue = Schedule(self)

    def should_end(self, epoch: int) -> bool:
        return epoch >= 10


@pytest.mark.parametrize("seed", [1, 2026, 73])
def test_order_against_stable_reference(seed: int) -> None:
    rng = random.Random(seed)
    state = State()
    pending: list[tuple[int, int, int, int]] = []

    class Target:
        def __init__(self, number: int) -> None:
            self.number = number

        def step(self, model: State) -> None:
            model.trace.append(f"s{self.number}")

        def advance(self, model: State) -> None:
            model.trace.append(f"a{self.number}")

        def is_active(self) -> bool:
            state.trace.append(f"r{self.number}")
            return self.number % 3 != 0

    expected: list[str] = []
    for i in range(8300):
        t, order, interval = rng.randint(1, 5), rng.randrange(4), rng.randrange(4)
        pending.append((t, order, i, interval))
        if interval:
            state.queue.schedule_repeating(Target(i), t, order=order, interval=interval)
        else:
            state.queue.schedule_once(Target(i), t, order=order)
    for epoch in range(1, 11):
        due = sorted((x for x in pending if x[0] == epoch), key=lambda x: x[1])
        for prefix in ("s", "a"):
            expected.extend(f"{prefix}{i}" for _, _, i, _ in due)
        for _, order, i, interval in due:
            if interval:
                expected.append(f"r{i}")
                if i % 3:
                    pending.append((epoch + interval, order, i, interval))
        state.queue.step()
        assert state.queue.epoch == epoch
        assert state.trace == expected


def test_descriptor_retains_bound_method_and_foreign_self() -> None:
    state = State()

    class Receiver:
        def run(self, model: State) -> None:
            assert self is receiver
            model.trace.append("called")

    receiver = Receiver()

    class Agent:
        @property
        def step(self) -> Callable[[State], None]:
            method = receiver.run
            self.ref = weakref.ref(method)
            return method

    agent = Agent()
    state.queue.schedule_once(agent, 1)
    gc.collect()
    assert agent.ref() is not None
    state.queue.step()
    gc.collect()
    assert state.trace == ["called"]
    assert agent.ref() is None


def test_mixed_callable_types_and_tracing() -> None:
    state = State()

    def record(model: State) -> None:
        model.trace.append("static")

    class Static:
        step = staticmethod(record)

    class Class:
        @classmethod
        def step(cls, model: State) -> None:
            model.trace.append(cls.__name__)

    class Decorated:
        def step(self, model: State) -> None:
            record(model)

    update_wrapper(Decorated.step, record)
    seen: list[str] = []

    def profile(frame: FrameType, event: str, arg: object) -> None:
        if frame.f_code is record.__code__ and event in ("call", "return"):
            seen.append(event)

    state.queue.schedule_once(Static(), 1)
    state.queue.schedule_once(Class(), 1)
    state.queue.schedule_once(Decorated(), 1)
    previous = sys.getprofile()
    try:
        sys.setprofile(profile)
        state.queue.step()
    finally:
        sys.setprofile(previous)
    assert seen == ["call", "return"] * 2
    assert state.trace == ["static", "Class", "static"]


@pytest.mark.parametrize("phase", ["before", "step", "advance", "active", "after"])
def test_error_stops_at_failing_phase(phase: str) -> None:
    def visit(name: str) -> None:
        state.trace.append(name)
        if name == phase:
            raise ValueError(name)

    class Hooks(State):
        def before_step(self) -> None:
            visit("before")

        def after_step(self) -> None:
            visit("after")

    class Agent:
        def step(self, model: State) -> None:
            visit("step")

        def advance(self, model: State) -> None:
            visit("advance")

        def is_active(self) -> bool:
            visit("active")
            return True

    state = Hooks()
    state.queue.schedule_repeating(Agent(), 1)
    with pytest.raises(ValueError, match=phase):
        state.queue.execute()
    phases = ["before", "step", "advance", "active", "after"]
    assert state.trace == phases[: phases.index(phase) + 1]
    with pytest.raises(RuntimeError, match="closed"):
        state.queue.step()


def test_recursive_callback_propagates_recursion_error() -> None:
    class Agent:
        def step(self, state: State) -> None:
            self.step(state)

    state = State()
    state.queue.schedule_once(Agent(), 1)
    with pytest.raises(RecursionError):
        state.queue.step()
    with pytest.raises(RuntimeError, match="closed"):
        state.queue.step()


def test_bound_method_wrapping_callable_object() -> None:
    from types import MethodType

    class CallableObject:
        def __call__(self, owner: object, model: State) -> None:
            assert owner is agent
            model.trace.append("generic")

    class Agent:
        @property
        def step(self) -> Callable[[State], None]:
            return MethodType(CallableObject(), self)

    agent = Agent()
    state = State()
    state.queue.schedule_once(agent, 1)
    state.queue.step()
    assert state.trace == ["generic"]


@pytest.mark.parametrize(
    "size",
    [63, 64, 65, 255, 256, 257, 511, 512, 513, 1023, 1024, 1025, 4095, 4096, 4097],
)
def test_growth_and_rollback_at_block_boundaries(size: int) -> None:
    state = State()

    class Agent:
        def step(self, model: State) -> None:
            model.trace.append("run")

    class Reentrant:
        @property
        def step(self) -> Callable[[State], None]:
            state.queue.schedule_repeating_many([agent] * size, state.queue.epoch)
            return agent.step

    agent = Agent()
    state.queue.step()
    for _ in range(3):
        state.queue.schedule_once(Reentrant(), state.queue.epoch)
        state.queue.step()
        assert len(state.trace) == size + 1
        state.trace.clear()
        rejected = Agent()
        ref = weakref.ref(rejected)
        with pytest.raises(ValueError):
            state.queue.schedule_once(rejected, state.queue.epoch - 1)
        del rejected
        assert ref() is None
        state.queue = Schedule(state)
        state.queue.step()


def test_sparse_survivors_and_collection_across_reused_blocks() -> None:
    state = State()

    class Agent:
        def __init__(self, keep: bool) -> None:
            self.keep = keep
            self.owner = state.queue

        def step(self, model: State) -> None:
            assert self.owner is model.queue

        def is_active(self) -> bool:
            return self.keep

    survivors: list[weakref.ReferenceType[Agent]] = []
    for epoch in range(1, 9):
        agents = [Agent(i % 256 == 0) for i in range(4096)]
        survivors.extend(weakref.ref(a) for a in agents if a.keep)
        retired = [weakref.ref(a) for a in agents if not a.keep]
        state.queue.schedule_repeating_many(agents, epoch)
        del agents
        state.queue.step()
        gc.collect()
        assert all(ref() is None for ref in retired)
        assert all(ref() is not None for ref in survivors)
    state.queue = Schedule(state)
    gc.collect()
    assert all(ref() is None for ref in survivors)


def test_collection_and_registration_while_releasing_last_block() -> None:
    state = State()

    class Replacement:
        def step(self, model: State) -> None:
            model.trace.append("replacement")

    class Finalizer:
        def step(self, model: State) -> None:
            pass

        def __del__(self) -> None:
            gc.collect()
            state.queue.schedule_repeating_many(
                [Replacement()] * 513, state.queue.epoch
            )

    state.queue.schedule_once(Finalizer(), 1)
    state.queue.step()
    state.queue.step()
    assert state.trace == ["replacement"] * 513


def test_replacing_same_size_batch_and_interleaving_repeat_decisions() -> None:
    state = State()

    class Agent:
        def __init__(self, name: str) -> None:
            self.name = name

        def step(self, model: State) -> None:
            model.trace.append(self.name)

        def advance(self, model: State) -> None:
            model.trace.append("+" + self.name)

        def is_active(self) -> bool:
            if self.name == "second" and state.queue.epoch == 1:
                state.queue.schedule_once(Agent("inserted"), 2)
                return False
            return True

    state.queue.schedule_repeating_many([Agent("first"), Agent("second")], 1)
    state.queue.step()
    state.queue.step()
    assert state.trace == [
        "first",
        "second",
        "+first",
        "+second",
        "first",
        "inserted",
        "+first",
        "+inserted",
    ]


def test_mid_phase_exception_does_not_keep_unvisited_callbacks_alive() -> None:
    state = State()

    class Agent:
        def step(self, model: State) -> None:
            model.trace.append("step")

    class Fail:
        def step(self, model: State) -> None:
            raise RuntimeError("stop")

    last = Agent()
    ref = weakref.ref(last)
    state.queue.schedule_once(Agent(), 1)
    state.queue.schedule_once(Fail(), 1)
    state.queue.schedule_once(last, 1)
    del last
    with pytest.raises(RuntimeError, match="stop") as caught:
        state.queue.step()
    gc.collect()
    assert caught.value.__traceback__ is not None
    assert ref() is None
    assert state.trace == ["step"]


def test_same_receiver_descriptor_keeps_each_captured_method() -> None:
    state = State()
    refs: list[weakref.ReferenceType[Callable[[State], None]]] = []

    class Target:
        def run(self, model: State) -> None:
            model.trace.append("run")

        @property
        def step(self) -> Callable[[State], None]:
            method = self.run
            refs.append(weakref.ref(method))
            return method

    target = Target()
    state.queue.schedule_once(target, 1)
    state.queue.schedule_once(target, 2)
    gc.collect()
    assert refs[0]() is not None and refs[0]() is not refs[1]()
    state.queue.step()
    assert refs[0]() is None and refs[1]() is not None
    state.queue.step()
    assert refs[1]() is None
    assert state.trace == ["run", "run"]


def test_plain_method_is_live_until_retirement() -> None:
    from types import MethodType

    state = State()

    class Target:
        __slots__ = ()

        def step(self, model: State) -> None:
            model.trace.append("step")

    target = Target()
    state.queue.schedule_once(target, 1)
    # Even a plain method can be observed after registration through the
    # schedule's GC edges. Do not retain a strong reference in this test.
    refs = [
        weakref.ref(obj)
        for obj in gc.get_referents(state.queue)
        if isinstance(obj, MethodType) and obj.__self__ is target
    ]
    assert len(refs) == 1 and refs[0]() is not None
    state.queue.step()
    assert state.trace == ["step"] and refs[0]() is None


def test_replacement_and_deletion_between_bulk_yields(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from collections.abc import Iterator

    state = State()
    names = ["original"]

    class Parent:
        def step(self, model: State) -> None:
            model.trace.append(names[0])

    class Target(Parent):
        pass

    target = Target()

    def replacement(self: Target, model: State) -> None:
        model.trace.append("new")

    def advance(self: Target, model: State) -> None:
        model.trace.append("advance")

    def targets() -> Iterator[Target]:
        yield target
        monkeypatch.setattr(Target, "step", replacement)
        monkeypatch.setattr(Target, "advance", advance, raising=False)
        yield target
        monkeypatch.delattr(Target, "step")
        monkeypatch.setattr(
            target, "step", lambda model: model.trace.append("instance")
        )
        yield target
        monkeypatch.delattr(target, "step")
        monkeypatch.delattr(Target, "advance")

    state.queue.schedule_repeating_many(targets(), 1)
    names[0] = "closure"
    state.queue.step()
    assert state.trace == ["closure", "new", "instance", "advance", "advance"]


def test_once_skips_activity_and_optional_attribute_error() -> None:
    state = State()
    seen: list[str] = []

    class Target:
        def __getattribute__(self, name: str) -> object:
            if name in {"step", "advance", "is_active"}:
                seen.append(name)
            return object.__getattribute__(self, name)

        def step(self, model: State) -> None:
            model.trace.append("step")

        @property
        def advance(self) -> object:
            raise AttributeError("missing")

        def is_active(self) -> bool:
            return False

    target = Target()
    state.queue.schedule_once(target, 1)
    state.queue.schedule_repeating(target, 1)
    state.queue.step()
    assert seen == ["step", "advance", "step", "advance", "is_active"]
    assert state.trace == ["step", "step"]


def test_instance_callable_cycle_is_collectable() -> None:
    state = State()

    class Callback:
        def __init__(self) -> None:
            self.queue = state.queue

        def __call__(self, model: State) -> None:
            model.trace.append("saved")

    class Target:
        def __init__(self) -> None:
            self.step = Callback()

    target = Target()
    ref = weakref.ref(target.step)
    state.queue.schedule_repeating(target, 1)
    target.step = Callback()
    del target
    gc.collect()
    assert ref() is not None
    state.queue.step()
    assert state.trace == ["saved"]
    state.queue = Schedule(state)
    gc.collect()
    assert ref() is None


def test_slotted_missing_hooks_can_change_between_yields() -> None:
    from collections.abc import Iterator

    state = State()

    class Parent:
        __slots__ = ()

        def step(self, model: State) -> None:
            model.trace.append("s")

    class Target(Parent):
        __slots__ = ()

    def advance(self: Parent, model: State) -> None:
        model.trace.append("a")

    def active(self: Parent) -> bool:
        state.trace.append("r")
        return False

    def targets() -> Iterator[Target]:
        yield Target()
        yield Target()
        type.__setattr__(Parent, "advance", advance)
        type.__setattr__(Target, "is_active", active)
        yield Target()
        type.__delattr__(Parent, "advance")
        type.__delattr__(Target, "is_active")
        yield Target()

    state.queue.schedule_repeating_many(targets(), 1)
    state.queue.step()
    assert state.trace == ["s"] * 4 + ["a", "r"]
    state.trace.clear()
    state.queue.step()
    assert state.trace == ["s"] * 3


def test_slotted_descriptor_raising_attribute_error_is_not_cached() -> None:
    state = State()
    calls = []

    class Target:
        __slots__ = ()

        def step(self, model: State) -> None:
            pass

        @property
        def is_active(self) -> Callable[[], bool]:
            calls.append(1)
            if len(calls) == 1:
                raise AttributeError
            raise ValueError("lookup")

    with pytest.raises(ValueError, match="lookup"):
        state.queue.schedule_repeating_many([Target()] * 2, 1)
    assert calls == [1, 1]


def test_missing_hook_hint_does_not_skip_instance_or_custom_lookup() -> None:
    state = State()

    class Plain:
        __slots__ = ()

        def step(self, model: State) -> None:
            model.trace.append("s")

    class Instance(Plain):
        def __init__(self) -> None:
            self.advance: Callable[[State], None] = lambda model: model.trace.append(
                "instance"
            )

    class Dynamic(Plain):
        __slots__ = ()

        def __getattr__(self, name: str) -> Callable[[State], None]:
            if name == "advance":
                return lambda model: model.trace.append("dynamic")
            raise AttributeError(name)

    state.queue.schedule_repeating_many([Plain(), Instance(), Plain(), Dynamic()], 1)
    state.queue.step()
    assert state.trace == ["s"] * 4 + ["instance", "dynamic"]
