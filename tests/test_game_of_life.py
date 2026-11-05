import subprocess
import sys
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
    pytest.importorskip("numpy")
    seed = tmp_path / "board.txt"
    seed.write_text("\n".join(initial) + "\n", encoding="ascii")
    result = subprocess.run(
        [sys.executable, str(EXAMPLE), str(epochs), str(seed), str(len(initial))],
        check=True,
        capture_output=True,
        text=True,
    )
    assert tuple(result.stdout.splitlines()) == expected
