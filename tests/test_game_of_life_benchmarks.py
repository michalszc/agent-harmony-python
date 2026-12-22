"""Regression coverage for running the benchmark from a source snapshot."""

import csv
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.skipif(sys.platform == "win32", reason="RSS measurements require resource")
def test_benchmark_without_git(tmp_path: Path) -> None:
    script = Path("scripts/benchmark_game_of_life.py")
    (tmp_path / script.parent).mkdir()
    shutil.copy(ROOT / script, tmp_path / script)
    example = Path("examples/game_of_life")
    (tmp_path / example / "initial_states").mkdir(parents=True)
    for name in ("main.py", "initial_states/10.txt"):
        shutil.copy(ROOT / example / name, tmp_path / example / name)

    output = subprocess.check_output(
        [sys.executable, "-I", str(script), "--size", "10", "--epochs", "10"],
        cwd=tmp_path,
        text=True,
    )
    (row,) = csv.DictReader(output.splitlines())
    assert (row["size"], row["epochs"]) == ("10", "10")
    assert (
        row["sha256"]
        == "c2a42310b3c776ec6e0e13ff396b92d387949eea0ba94e42f9f645e9a8fd8067"
    )
