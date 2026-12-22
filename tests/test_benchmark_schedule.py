"""Small scheduler workloads exercise worker behavior without timing thresholds."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

BENCHMARKS = Path(__file__).parents[1] / "benchmarks"


def test_schedule_churn() -> None:
    result = subprocess.check_output(
        [
            sys.executable,
            "-c",
            "from schedule import measure; print(measure('churn', 8)[2])",
        ],
        cwd=BENCHMARKS,
        text=True,
    )
    assert result.strip() == "10/8"


@pytest.mark.skipif(sys.platform == "win32", reason="RSS measurements require resource")
@pytest.mark.parametrize("mode", ["repeat", "retire"])
def test_schedule_memory_worker(mode: str) -> None:
    values = json.loads(
        subprocess.check_output(
            [
                sys.executable,
                str(BENCHMARKS / "schedule_memory.py"),
                "--worker",
                mode,
                "--size",
                "8",
            ]
        )
    )
    assert len(values) == 6
    assert all(value >= 0 for value in values)
