import gc
import weakref
from array import array
from collections.abc import Iterator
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


@pytest.mark.parametrize(
    ("toroidal", "center", "radius", "moore", "include_center", "expected"),
    [
        (False, (3, 0), 1, True, False, ((3, 1),)),
        (False, (4, 0), 1, True, False, ((3, 0), (3, 1))),
        (True, (7, 3), 1, True, False, ((0, 0), (3, 1), (2, 2), (3, 2))),
        (True, (7, 3), 1, False, True, ((0, 0), (3, 0), (3, 1), (3, 2))),
        (True, (7, 3), 99, True, False, ((0, 0), (1, 1), (3, 1), (2, 2), (3, 2))),
        (True, (7, 3), 0, True, False, ()),
    ],
)
def test_neighbors_return_original_occupants_in_row_major_order(
    toroidal: bool,
    center: tuple[int, int],
    radius: int,
    moore: bool,
    include_center: bool,
    expected: tuple[tuple[int, int], ...],
) -> None:
    field: agent_harmony.Field[Agent] = agent_harmony.Field(4, 3, toroidal=toroidal)
    occupied = ((3, 2), (3, 1), (1, 1), (2, 2), (3, 0), (0, 0))
    agents = {point: Agent(1) for point in occupied}
    for point, agent in agents.items():
        field.place(agent, point)

    neighbors = field.neighbors(
        center, radius=radius, moore=moore, include_center=include_center
    )

    assert len(neighbors) == len(expected)
    for agent, point in zip(neighbors, expected, strict=True):
        assert agent is agents[point]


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


@pytest.mark.parametrize("indexed", [False, True])
def test_field_releases_agents_on_removal_and_cycle_collection(indexed: bool) -> None:
    field: agent_harmony.Field[Agent] = agent_harmony.Field(2, 2)
    agent = Agent(1, field)
    reference = weakref.ref(agent)
    field.place(agent, (0, 0))
    if indexed:
        assert field.agent_by_id(1) is agent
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


def test_bulk_snapshots_agree_with_scalar_queries() -> None:
    field: agent_harmony.Field[Agent] = agent_harmony.Field(2, 1, toroidal=True)
    first, second = Agent(1), Agent(1)
    field.place(first, (0, 0))
    field.place(second, (1, 0))

    ids = field.cell_ids()
    assert ids.readonly and ids.shape == (1, 2)
    handle = ids[0, 0]
    assert field.id_of(first) == handle
    assert field.agent_by_id(handle) is first
    counts = field.neighbor_counts(radius=99)
    assert counts.readonly and counts.shape == ids.shape
    assert counts[0, 0] == counts[0, 1] == 1
    assert counts[0, 0] == len(field.neighbors((0, 0), radius=99))
    field.remove(first)
    assert field.id_of(first) is None and field.agent_by_id(handle) is None
    field.place(first, (0, 0))
    assert field.id_of(first) != handle
    del field
    assert ids[0, 0] == handle


def test_neighbor_counts_mask_selects_only_occupied_positions() -> None:
    field: agent_harmony.Field[Agent] = agent_harmony.Field(4, 2, toroidal=True)
    selected = Agent(1)
    field.place(selected, (3, 0))
    field.place(Agent(2), (0, 0))
    mask = memoryview(bytes((0, 1, 0, 2, 0, 0, 0, 0))).cast("B", (2, 4))

    unmasked = field.neighbor_counts(radius=99)
    assert field.neighbor_counts(radius=99, mask=None).tolist() == unmasked.tolist()
    assert unmasked[0, 1] == 2

    counts = field.neighbor_counts(mask=mask, moore=False)
    assert counts.readonly and counts.shape == (2, 4)
    assert counts[0, 0] == 1
    assert counts[0, 3] == 0
    with_center = field.neighbor_counts(radius=99, mask=mask, include_center=True)
    assert all(with_center[y, x] == 1 for y in range(2) for x in range(4))

    field.move(selected, (2, 1))
    assert field.neighbor_counts(radius=99, mask=mask)[0, 0] == 0
    assert counts[0, 0] == 1


@pytest.mark.parametrize(
    ("width", "height"), [(1, 1), (1, 4), (4, 1), (2, 2), (3, 3), (5, 4)]
)
@pytest.mark.parametrize("toroidal", [False, True])
def test_radius_one_neighbor_counts_match_reference(
    width: int, height: int, toroidal: bool
) -> None:
    field: agent_harmony.Field[Agent] = agent_harmony.Field(
        width, height, toroidal=toroidal
    )
    occupied = {(0, 0), (width - 1, 0), (width - 1, height - 1)}
    agents = {point: Agent(1) for point in occupied}
    for point, agent in agents.items():
        field.place(agent, point)
    mask = memoryview(bytes(2 if i % 3 else 0 for i in range(width * height))).cast(
        "B", (height, width)
    )

    def neighbors(
        x: int, y: int, moore: bool, include_center: bool
    ) -> set[tuple[int, int]]:
        points = set()
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                if moore or dx == 0 or dy == 0:
                    nx, ny = x + dx, y + dy
                    if toroidal:
                        points.add((nx % width, ny % height))
                    elif 0 <= nx < width and 0 <= ny < height:
                        points.add((nx, ny))
        if not include_center:
            points.discard((x, y))
        return points

    def check_counts() -> None:
        for moore in (False, True):
            for include_center in (False, True):
                for selection in (None, mask):
                    eligible = {
                        (x, y)
                        for x, y in occupied
                        if selection is None or selection[y, x]
                    }
                    counts = field.neighbor_counts(
                        moore=moore, include_center=include_center, mask=selection
                    )
                    assert counts.readonly and counts.format == "Q"
                    assert counts.shape == (height, width)
                    assert all(
                        counts[y, x]
                        == len(eligible & neighbors(x, y, moore, include_center))
                        for y in range(height)
                        for x in range(width)
                    )

    check_counts()
    before = field.neighbor_counts(include_center=True)
    original = before.tobytes()
    destination = (0, height - 1)
    if destination not in occupied:
        field.move(agents[(0, 0)], destination)
        occupied.remove((0, 0))
        occupied.add(destination)
    removed = (width - 1, 0)
    field.remove(agents[removed])
    occupied.remove(removed)
    check_counts()
    assert before.tobytes() == original


@pytest.mark.parametrize(
    ("mask", "error", "message"),
    [
        (memoryview(bytes(8)), ValueError, "shape"),
        (memoryview(bytes(8)).cast("B", (4, 2)), ValueError, "shape"),
        (memoryview(bytes(8)).cast("b", (2, 4)), TypeError, "unsigned-byte"),
        (memoryview(bytes(16)).cast("B", (4, 4))[::2], BufferError, None),
    ],
)
def test_neighbor_counts_rejects_invalid_masks(
    mask: memoryview, error: type[Exception], message: str | None
) -> None:
    field: agent_harmony.Field[Agent] = agent_harmony.Field(4, 2)
    with pytest.raises(error, match=message):
        field.neighbor_counts(mask=mask)


def test_bulk_updates_validate_before_mutation() -> None:
    field: agent_harmony.Field[Agent] = agent_harmony.Field(3, 1, toroidal=True)
    first, second, third = Agent(1), Agent(2), Agent(3)
    field.apply_batch(place=(first, second), place_at=rows((0, 0), (1, 0)))
    first_id = field.cell_ids()[0, 0]
    second_id = field.cell_ids()[0, 1]
    field.apply_batch(move=rows((first_id, 1, 0), (second_id, 0, 0)))
    assert field.get((0, 0)) is second and field.get((1, 0)) is first

    with pytest.raises(ValueError):
        field.apply_batch(
            move=rows((first_id, 2, 0)),
            place=(third,),
            place_at=rows((5, 0)),
        )
    with pytest.raises(ValueError):
        field.apply_batch(place=(third,), place_at=rows((2, 0), (0, 0)))
    with pytest.raises(TypeError):
        field.apply_batch(remove=memoryview(b"invalid"))
    with pytest.raises(ValueError):
        field.apply_batch(remove=memoryview(array("Q", [first_id, first_id])))
    assert field.get((1, 0)) is first and field.get((2, 0)) is None

    field.apply_batch(
        remove=memoryview(array("Q", [first_id])),
        place=(third,),
        place_at=rows((1, 0)),
    )
    assert field.get((1, 0)) is third
    with pytest.raises(KeyError):
        field.apply_batch(move=rows((first_id, 2, 0)))


def rows(*values: tuple[int, ...]) -> memoryview:
    data = array("Q", (value for row in values for value in row))
    return memoryview(data).cast("B").cast("Q", (len(values), len(values[0])))


@pytest.mark.parametrize("early_lookup", [False, True])
def test_handles_survive_delayed_lookup_and_reinsertion(early_lookup: bool) -> None:
    field: agent_harmony.Field[Agent] = agent_harmony.Field(3, 1)
    first, second = Agent(1), Agent(1)
    if early_lookup:
        assert field.agent_by_id(1) is None
    field.place(first, (0, 0))
    with pytest.raises(ValueError):
        field.place(second, (0, 0))
    field.place(second, (1, 0))
    snapshot = field.cell_ids()
    field.remove(first)
    field.move(second, (0, 0))
    field.place(first, (2, 0))
    assert [snapshot[0, x] for x in range(3)] == [1, 2, 0]
    assert field.id_of(first) == 3
    assert field.agent_by_id(1) is None
    assert field.agent_by_id(2) is second
    assert field.agent_by_id(3) is first
    field.remove(second)
    assert field.agent_by_id(2) is None
    assert field.agent_by_id(0) is None
    assert field.agent_by_id(2**64 - 1) is None


@pytest.mark.parametrize("indexed", [False, True])
def test_placement_batches_and_first_id_based_mutation(indexed: bool) -> None:
    field: agent_harmony.Field[Agent] = agent_harmony.Field(4, 1)
    first, second, third, fourth = (Agent(i) for i in range(4))
    field.place(first, (0, 0))
    if indexed:
        assert field.agent_by_id(1) is first
    field.apply_batch()
    field.apply_batch(place=[second], place_at=rows((1, 0)))
    with pytest.raises(ValueError):
        field.apply_batch(place=[third, fourth], place_at=rows((2, 0), (2, 0)))
    field.apply_batch(place=[third], place_at=rows((2, 0)))
    assert field.id_of(third) == 3
    with pytest.raises(KeyError):
        field.apply_batch(remove=memoryview(array("Q", [2, 99])))
    assert field.get((1, 0)) is second
    field.apply_batch(
        remove=memoryview(array("Q", [2])),
        move=rows((3, 1, 0)),
        place=[fourth],
        place_at=rows((2, 0)),
    )
    assert field.get((1, 0)) is third
    assert field.agent_by_id(2) is None
    assert field.agent_by_id(3) is third
    assert field.agent_by_id(4) is fourth


def test_batch_reentrant_conversion_and_finalization() -> None:
    field: agent_harmony.Field[Agent] = agent_harmony.Field(2, 1)
    first = Agent(1)
    field.place(first, (0, 0))
    observed: list[tuple[Agent | None, Agent | None]] = []
    weakref.finalize(
        first, lambda: observed.append((field.agent_by_id(1), field.get((0, 0))))
    )
    del first

    class Placements(list[Agent]):
        def __iter__(self) -> Iterator[Agent]:
            assert field.agent_by_id(1) is field.get((0, 0))
            return super().__iter__()

    second = Agent(2)
    field.apply_batch(place=Placements([second]), place_at=rows((1, 0)))
    assert field.agent_by_id(2) is second
    field.apply_batch(remove=memoryview(array("Q", [1])), move=rows((2, 0, 0)))
    gc.collect()
    assert observed == [(None, second)]


@pytest.mark.parametrize("toroidal", [False, True])
@pytest.mark.parametrize("indexed", [False, True])
def test_field_growth_and_turnover(toroidal: bool, indexed: bool) -> None:
    size = 101
    field: agent_harmony.Field[Agent] = agent_harmony.Field(
        size, size, toroidal=toroidal
    )
    agents = [Agent(i) for i in range(size * size)]
    points = [divmod(i, size) for i in range(len(agents))]
    field.place(agents[0], points[0])
    if indexed:
        assert field.agent_by_id(1) is agents[0]
    for i in range(1, 6000):
        field.place(agents[i], points[i])
    field.apply_batch(place=agents[6000:], place_at=rows(*points[6000:]))
    for i, agent in enumerate(agents):
        assert field.get(points[i]) is agent
        assert field.agent_by_id(i + 1) is agent
        assert field.position(agent) == points[i]
    for agent in agents[1:]:
        field.remove(agent)
    assert field.agent_by_id(len(agents)) is None
    assert field.agent_by_id(1) is agents[0]
    for i in range(1, len(agents)):
        field.place(agents[i], points[i])
        assert field.agent_by_id(len(agents) + i) is agents[i]
