import json
import subprocess
import sys
from pathlib import Path

import pytest


@pytest.mark.parametrize("mode", ["scalar", "batch"])
@pytest.mark.parametrize("count", [0, 7, 16])
def test_field_worker(mode: str, count: int) -> None:
    script = Path(__file__).parents[1] / "scripts" / "benchmark_field.py"
    result = json.loads(
        subprocess.check_output(
            [sys.executable, str(script), "--worker", mode, "4", str(count)]
        )
    )
    assert result["population"] == count
    assert result["id_sum"] == count * (count + 1) // 2
    for metric in ("construct_ms", "place_ms", "cold_ms", "warm_ns", "turnover_ms"):
        assert result[metric] >= 0
    if sys.platform != "win32":
        assert result["indexed_mib"] >= result["placed_mib"] >= result["empty_mib"] > 0
