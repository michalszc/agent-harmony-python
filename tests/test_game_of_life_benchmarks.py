"""Regression coverage for running the comparison from a source snapshot."""

import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.skipif(sys.platform == "win32", reason="RSS measurements require resource")
def test_python_variants_without_git(tmp_path: Path) -> None:
    experiment = Path("scripts/experiments/game_of_life")
    shutil.copytree(ROOT / experiment, tmp_path / experiment)
    shutil.copy(ROOT / "scripts/benchmark_game_of_life.py", tmp_path / "scripts")
    example = Path("examples/game_of_life")
    (tmp_path / example / "initial_states").mkdir(parents=True)
    for name in ("main.py", "initial_states/10.txt"):
        shutil.copy(ROOT / example / name, tmp_path / example / name)

    subprocess.run(
        [
            sys.executable,
            "-c",
            """
import sys
from pathlib import Path
sys.path.insert(0, "scripts/experiments/game_of_life")
from compare import python_variants
from benchmark_game_of_life import measure

variants = python_variants(Path.cwd())
assert set(variants) == {"python_original", "python_index", "python_mask", "python_final"}
for name, path in variants.items():
    source = path.read_text()
    assert ("model.flat_counts[self.index]" in source) == (name in {"python_index", "python_final"})
    assert ("bytes([cell.alive" in source) == (name in {"python_mask", "python_final"})
    result = measure(path, 10, 10, False)
    assert result["sha256"] == "c2a42310b3c776ec6e0e13ff396b92d387949eea0ba94e42f9f645e9a8fd8067"
""",
        ],
        cwd=tmp_path,
        check=True,
    )
