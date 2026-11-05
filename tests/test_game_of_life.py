import subprocess
import sys
from importlib import import_module
from pathlib import Path

import pytest

EXAMPLE = Path(__file__).resolve().parents[1] / "examples/game_of_life.py"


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
def test_headless_game_of_life(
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


def test_every_cell_is_scheduled_independently(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.syspath_prepend(str(EXAMPLE.parent))
    life = import_module("game_of_life")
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
