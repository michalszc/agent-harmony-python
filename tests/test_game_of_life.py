import random
import subprocess
import sys
from importlib import util
from pathlib import Path
from types import ModuleType

import pytest

EXAMPLE = Path(__file__).resolve().parents[1] / "examples/game_of_life/main.py"
INITIAL_STATES = EXAMPLE.parent / "initial_states"


@pytest.mark.parametrize(
    ("epochs", "initial", "expected"),
    [
        (0, ("100", "000", "000"), ("100", "000", "000")),
        (
            3,
            ("0000", "0110", "0110", "0000"),
            ("0000", "0110", "0110", "0000"),
        ),
        (
            1,
            ("00000", "00000", "01110", "00000", "00000"),
            ("00000", "00100", "00100", "00100", "00000"),
        ),
        (
            1,
            ("00000", "00000", "11001", "00000", "00000"),
            ("00000", "10000", "10000", "10000", "00000"),
        ),
    ],
)
def test_game_of_life_cli(
    tmp_path: Path, epochs: int, initial: tuple[str, ...], expected: tuple[str, ...]
) -> None:
    seed = tmp_path / "board.txt"
    seed.write_text("\n".join(initial) + "\n", encoding="ascii")
    result = subprocess.run(
        [sys.executable, str(EXAMPLE), str(epochs), str(seed), str(len(initial))],
        check=True,
        capture_output=True,
        text=True,
    )
    assert tuple(result.stdout.splitlines()) == expected


@pytest.mark.parametrize("size", [10, 50, 100, 250, 500])
def test_bundled_initial_state_matches_its_size(size: int) -> None:
    rows = (INITIAL_STATES / f"{size}.txt").read_text(encoding="ascii").splitlines()
    assert len(rows) == size
    assert all(len(row) == size and set(row) <= {"0", "1"} for row in rows)


def test_documented_example_command() -> None:
    result = subprocess.run(
        [sys.executable, str(EXAMPLE), "1", str(INITIAL_STATES / "10.txt"), "10"],
        check=True,
        capture_output=True,
        text=True,
    )
    assert result.stdout.splitlines() == [
        "1000101001",
        "1000100011",
        "0000110001",
        "0000010100",
        "0001000000",
        "0001000000",
        "0100000000",
        "0000000001",
        "0000000000",
        "0000000001",
    ]


@pytest.fixture
def life() -> ModuleType:
    spec = util.spec_from_file_location("game_of_life_example", EXAMPLE)
    assert spec is not None and spec.loader is not None
    life = util.module_from_spec(spec)
    spec.loader.exec_module(life)
    return life


def test_every_cell_is_scheduled_independently(
    monkeypatch: pytest.MonkeyPatch, life: ModuleType
) -> None:
    model = life.Life(("010", "010", "010"), epochs=2)
    cells = [model.field.get((x, y)) for y in range(3) for x in range(3)]
    assert len({id(cell) for cell in cells}) == 9

    events: list[tuple[str, object]] = []
    step, advance = life.Cell.step, life.Cell.advance

    def record_step(cell: object, model: object) -> None:
        events.append(("step", cell))
        step(cell, model)

    def record_advance(cell: object, model: object) -> None:
        events.append(("advance", cell))
        advance(cell, model)

    monkeypatch.setattr(life.Cell, "step", record_step)
    monkeypatch.setattr(life.Cell, "advance", record_advance)
    life.schedule_life(model).execute()

    assert (
        events == [(phase, cell) for phase in ("step", "advance") for cell in cells] * 2
    )
    assert all(
        model.field.get((x, y)) is cells[y * 3 + x] for y in range(3) for x in range(3)
    )


def reference_step(rows: tuple[str, ...]) -> tuple[str, ...]:
    size = len(rows)

    def update(x: int, y: int) -> str:
        # Toroidal wrapping can map several offsets to the same tiny-board cell.
        neighbors = {
            ((x + dx) % size, (y + dy) % size) for dx in (-1, 0, 1) for dy in (-1, 0, 1)
        } - {(x, y)}
        count = sum(rows[j][i] == "1" for i, j in neighbors)
        return "1" if count == 3 or (count == 2 and rows[y][x] == "1") else "0"

    return tuple("".join(update(x, y) for x in range(size)) for y in range(size))


def random_board(size: int) -> tuple[str, ...]:
    rng = random.Random(size)
    return tuple("".join(rng.choices("01", k=size)) for _ in range(size))


@pytest.mark.parametrize(
    "rows",
    [
        *(random_board(n) for n in (3, 7, 16, 31)),
        ("1",),
        ("11", "10"),
        ("000",) * 3,
        ("1111",) * 4,
        ("0000", "0110", "0110", "0000"),
        ("00000", "00000", "11001", "00000", "00000"),
        ("01000", "00100", "11100", "00000", "00000"),
    ],
)
def test_each_epoch_matches_reference(life: ModuleType, rows: tuple[str, ...]) -> None:
    model = life.Life(rows, 12)
    schedule = life.schedule_life(model)
    for epoch in range(1, 13):
        rows = reference_step(rows)
        schedule.step()
        assert schedule.epoch == epoch
        assert model.rows() == rows


@pytest.mark.parametrize("size", [10, 50, 100, 250, 500])
def test_bundled_first_epoch(life: ModuleType, size: int) -> None:
    rows = tuple(
        (INITIAL_STATES / f"{size}.txt").read_text(encoding="ascii").splitlines()
    )
    model = life.Life(rows, 1)
    life.schedule_life(model).execute()
    assert model.rows() == reference_step(rows)


@pytest.mark.parametrize("size", [1, 2, 5, 16, 50])
def test_flat_snapshot_tracks_current_board(life: ModuleType, size: int) -> None:
    model = life.Life(random_board(size), 2)
    model.before_step()
    previous = model.flat_counts
    model.cells[0][0].alive = not model.cells[0][0].alive
    model.before_step()
    assert model.flat_counts.obj is model.neighbor_counts.obj
    assert model.flat_counts.obj is not previous.obj
    assert model.flat_counts.shape == (size * size,)
    for y, row in enumerate(model.cells):
        for x, cell in enumerate(row):
            assert cell.position == (x, y)
            assert cell.index == y * size + x
            assert model.flat_counts[cell.index] == model.neighbor_counts[y, x]
    if size > 1:
        assert model.flat_counts[1] != previous[1]


def test_mask_uses_live_cells_once_per_epoch(life: ModuleType) -> None:
    model = life.Life(random_board(7), 3)
    field = model.field
    calls: list[bytes] = []

    class RecordingField:
        width = height = 7

        def neighbor_counts(self, *, mask: memoryview) -> memoryview:
            assert mask.shape == (7, 7)
            calls.append(mask.tobytes())
            counts: memoryview = field.neighbor_counts(mask=mask)
            return counts

    model.field = RecordingField()
    schedule = life.schedule_life(model)
    for epoch in range(1, 4):
        cell = model.cells[2][4]
        assert field.get((4, 2)) is cell
        cell.alive = not cell.alive
        expected = bytes(int(value) for row in model.rows() for value in row)
        schedule.step()
        assert len(calls) == epoch
        assert calls[-1] == expected
