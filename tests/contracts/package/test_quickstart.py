"""Run the published examples with the installed package."""

import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]


@pytest.mark.parametrize(
    ("document", "output"),
    [("README.md", "(2, 0)"), ("documentation/getting-started/quickstart.md", "")],
)
def test_quickstart(document: str, output: str, tmp_path: Path) -> None:
    text = (ROOT / document).read_text(encoding="utf-8")
    (snippet,) = re.findall(r"```python\n(.*?)\n```", text, re.DOTALL)
    result = subprocess.run(
        [sys.executable, "-c", snippet],
        cwd=tmp_path,
        check=True,
        text=True,
        stdout=subprocess.PIPE,
    )
    assert result.stdout.strip() == output
