"""Test built distributions in disposable environments outside the checkout."""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
import tarfile
import venv
from pathlib import Path
from tempfile import TemporaryDirectory

SMOKE = """
from importlib import machinery, metadata, resources
import agent_harmony
from agent_harmony import _core
from agent_harmony.schedule import Schedule
from agent_harmony.space.field import Field
assert agent_harmony.__version__ == metadata.version('agent-harmony')
assert _core.__version__ == agent_harmony.__version__
assert any(_core.__file__.endswith(s) for s in machinery.EXTENSION_SUFFIXES)
assert resources.files('agent_harmony').joinpath('py.typed').is_file()
assert resources.files('agent_harmony').joinpath('_core.pyi').is_file()
assert resources.files('agent_harmony').joinpath('space', 'field.pyi').is_file()
assert resources.files('agent_harmony').joinpath('schedule', 'schedule.pyi').is_file()
assert Field is agent_harmony.Field is _core.Field
assert Schedule is agent_harmony.Schedule is _core.Schedule
assert 'site-packages' in _core.__file__
print('Installed native package:', agent_harmony.__version__)
"""


def check_installed(python: Path, project: Path, environment: dict[str, str]) -> None:
    readme = (project / "README.md").read_text(encoding="utf-8")
    (example,) = re.findall(r"```python\n(.*?)\n```", readme, re.DOTALL)
    command = [str(python), "-I"]
    subprocess.run([*command, "-c", SMOKE], cwd=project, env=environment, check=True)
    output = subprocess.check_output(
        [*command, "-c", example], cwd=project, env=environment, text=True
    )
    if output.strip() != "(2, 0)":
        raise ValueError(f"Unexpected README output: {output!r}")
    if sys.platform != "win32":
        # The CLI verifies that all seven trials agree and uses Unix RSS metrics.
        subprocess.run(
            [*command, "benchmarks/game_of_life.py", "--size", "10", "--epochs", "10"],
            cwd=project,
            env=environment,
            check=True,
        )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dist", type=Path, default=Path("dist"))
    args = parser.parse_args()
    wheels = list(args.dist.resolve().glob("*.whl"))
    sdists = list(args.dist.resolve().glob("*.tar.gz"))
    if len(wheels) != 1 or len(sdists) != 1:
        raise ValueError(
            "Build exactly one local wheel and sdist before installation checks"
        )
    environment = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
    with TemporaryDirectory(prefix="agent-harmony-install-") as temporary:
        root = Path(temporary)
        target = root / "environment"
        venv.create(target, with_pip=True)
        python = target / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
        subprocess.run(
            [
                str(python),
                "-m",
                "pip",
                "install",
                "--no-index",
                "--no-deps",
                "--only-binary=:all:",
                str(wheels[0]),
            ],
            cwd=root,
            env=environment,
            check=True,
        )
        source = root / "source"
        with tarfile.open(sdists[0]) as archive:
            archive.extractall(source, filter="data")
        project = next(source.iterdir())
        check_installed(python, project, environment)
        # Reuse approved build tools; the source build has no Git metadata and
        # cannot download upstream sources or Python build dependencies.
        environment["PIP_NO_INDEX"] = "1"
        environment["CMAKE_ARGS"] = "-DFETCHCONTENT_FULLY_DISCONNECTED=ON"
        subprocess.run(
            [
                sys.executable,
                "-m",
                "build",
                "--wheel",
                "--no-isolation",
                "--outdir",
                str(root / "rebuilt"),
                str(project),
            ],
            cwd=root,
            env=environment,
            check=True,
        )
        rebuilt = next((root / "rebuilt").glob("*.whl"))
        subprocess.run(
            [
                str(python),
                "-m",
                "pip",
                "install",
                "--no-index",
                "--no-deps",
                "--force-reinstall",
                str(rebuilt),
            ],
            cwd=root,
            env=environment,
            check=True,
        )
        check_installed(python, project, environment)


if __name__ == "__main__":
    main()
