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
        [sys.executable, "-I", str(experiment / "verify.py")],
        cwd=tmp_path,
        check=True,
    )
