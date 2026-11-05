import gc
import weakref
from dataclasses import dataclass

import pytest

import agent_harmony


@dataclass
class Agent:
    value: int
    field: agent_harmony.Field["Agent"] | None = None


def test_field_preserves_identity_and_wrapping() -> None:
    field: agent_harmony.Field[Agent] = agent_harmony.Field(4, 3, toroidal=True)
    first, second = Agent(1), Agent(1)
    field.place(first, (0, 1))
    field.place(second, (7, 1))

    assert (field.width, field.height, field.toroidal) == (4, 3, True)
    assert field.get((4, 1)) is first
    assert field.position(second) == (3, 1)
    assert field.neighbors((0, 1))[0] is second
    assert (3, 1) in field.neighborhood((0, 1), moore=False)
    assert field.get((1, 1)) is None


def test_invalid_mutations_preserve_membership() -> None:
    field: agent_harmony.Field[Agent] = agent_harmony.Field(4, 3)
    first, second = Agent(1), Agent(2)
    field.place(first, (0, 1))
    field.place(second, (1, 1))
    with pytest.raises(ValueError):
        field.place(first, (2, 1))
    with pytest.raises(ValueError):
        field.move(first, (1, 1))
    with pytest.raises(IndexError):
        field.move(first, (4, 1))
    with pytest.raises(IndexError):
        field.get((0, 3))
    assert field.position(first) == (0, 1)
    field.move(first, (0, 1))
    field.remove(first)
    assert field.position(first) is None
    with pytest.raises(KeyError):
        field.remove(first)
    with pytest.raises(KeyError):
        field.move(first, (2, 1))


def test_field_releases_agents_on_removal_and_cycle_collection() -> None:
    field: agent_harmony.Field[Agent] = agent_harmony.Field(2, 2)
    agent = Agent(1, field)
    reference = weakref.ref(agent)
    field.place(agent, (0, 0))
    del agent
    assert field.get((0, 0)) is reference()
    stored = field.get((0, 0))
    assert stored is not None
    field.remove(stored)
    del stored
    assert reference() is None

    cyclic = Agent(2, field)
    reference = weakref.ref(cyclic)
    field.place(cyclic, (1, 1))
    del cyclic, field
    gc.collect()
    assert reference() is None
