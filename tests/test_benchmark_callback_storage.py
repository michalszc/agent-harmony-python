import json
import subprocess
import sys
from pathlib import Path

import pytest


@pytest.mark.parametrize(
    "case",
    [
        "one",
        "two",
        "three",
        "descriptor",
        "once",
        "duplicate",
        "retire",
        "static",
        "instance",
        "class",
        "inherited",
        "mixed",
    ],
)
def test_callback_worker(case: str) -> None:
    script = Path(__file__).parents[1] / "scripts" / "benchmark_callback_storage.py"
    row = json.loads(
        subprocess.check_output(
            [sys.executable, str(script), "--worker", case, "--size", "17"]
        )
    )
    assert row["events"] == 17
    assert row["epoch"] == (1 if case in {"once", "retire"} else 10)
    assert row["registration_ms"] > 0
    assert row["execution_ms"] > 0
    assert row["released"]
