"""Reject incomplete or mislabeled artifacts before release."""

from __future__ import annotations

import tarfile
import zipfile
from email.message import Message
from importlib import util
from importlib.metadata import metadata
from pathlib import Path

import pytest

SPEC = util.spec_from_file_location(
    "check_dist", Path(__file__).parents[3] / "scripts" / "check_dist.py"
)
assert SPEC is not None and SPEC.loader is not None
CHECK = util.module_from_spec(SPEC)
SPEC.loader.exec_module(CHECK)


def test_rejects_wrong_version() -> None:
    with pytest.raises(ValueError, match="identity"):
        CHECK.check_metadata(
            b"Name: agent-harmony\nVersion: 9.0.0\n", "agent-harmony", "0.0.0"
        )


def test_rejects_runtime_dependency() -> None:
    with pytest.raises(ValueError, match="runtime dependencies"):
        CHECK.check_metadata(
            b"Name: agent-harmony\nVersion: 0.0.0\nRequires-Dist: pandas\n",
            "agent-harmony",
            "0.0.0",
        )


def test_rejects_missing_notices() -> None:
    with pytest.raises(ValueError, match="license metadata"):
        CHECK.check_metadata(
            b"Name: agent-harmony\nVersion: 0.0.0\n", "agent-harmony", "0.0.0"
        )


def test_rejects_wheel_without_metadata(tmp_path: Path) -> None:
    wheel = tmp_path / "broken.whl"
    with zipfile.ZipFile(wheel, "w") as archive:
        archive.writestr("agent_harmony/__init__.py", "")
    with pytest.raises(ValueError, match="metadata"):
        CHECK.check_wheel(wheel, "agent-harmony", "0.0.0")


def installed_metadata() -> Message:
    installed = metadata("agent-harmony")
    info = Message()
    for key in (
        "Name",
        "Version",
        "Summary",
        "Requires-Python",
        "License-Expression",
        "Classifier",
        "License-File",
    ):
        for value in installed.get_all(key, []):
            info[key] = value
    return info


@pytest.mark.parametrize(
    "field", ["Summary", "Requires-Python", "License-Expression", "Classifier"]
)
def test_rejects_stale_metadata(field: str) -> None:
    info = installed_metadata()
    del info[field]
    info[field] = "stale"
    with pytest.raises(ValueError, match=field):
        CHECK.check_metadata(info.as_bytes(), info["Name"], info["Version"])


def test_sdist_requires_benchmarks_and_example_inputs(tmp_path: Path) -> None:
    path = tmp_path / "incomplete.tar.gz"
    with tarfile.open(path, "w:gz") as archive:
        archive.addfile(tarfile.TarInfo("package/PKG-INFO"))
    with pytest.raises(ValueError, match=r"initial_states/500\.txt") as error:
        CHECK.check_sdist(path, "agent-harmony", "0.1.0")
    for required in ("initial_states/LICENSE", "examples/game_of_life/main.py"):
        assert required in str(error.value)
    for name in (
        "README.md",
        "callback_storage.py",
        "field.py",
        "field_memory.py",
        "game_of_life.py",
        "schedule.py",
        "schedule_memory.py",
    ):
        assert f"benchmarks/{name}" in str(error.value)


def test_sdist_rejects_experiments(tmp_path: Path) -> None:
    path = tmp_path / "extra.tar.gz"
    with tarfile.open(path, "w:gz") as archive:
        archive.addfile(tarfile.TarInfo("package/experiments/demo.py"))
    with pytest.raises(ValueError, match="excluded development files"):
        CHECK.check_sdist(path, "agent-harmony", "0.1.0")


@pytest.mark.parametrize(
    "extra",
    [
        "experiments/demo.py",
        "benchmarks/demo.py",
        "agent_harmony/benchmarks/demo.py",
        "agent_harmony/experiments/demo.py",
        "examples/main.py",
        "scripts/demo.py",
    ],
)
def test_wheel_rejects_experiments(tmp_path: Path, extra: str) -> None:
    path = tmp_path / "extra.whl"
    info = installed_metadata()
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("pkg.dist-info/METADATA", info.as_bytes())
        archive.writestr("pkg.dist-info/WHEEL", "Root-Is-Purelib: false\n")
        for license_file in CHECK.LICENSES:
            archive.writestr("pkg.dist-info/licenses/" + license_file, "")
        package = Path(__file__).parents[3] / "src/agent_harmony"
        for source in package.rglob("*"):
            if source.suffix in {".py", ".pyi", ".typed"}:
                archive.write(source, source.relative_to(package.parent))
        archive.writestr("agent_harmony/_core.so", "")
        archive.writestr(extra, "")
    with pytest.raises(ValueError, match="development-only"):
        CHECK.check_wheel(path, info["Name"], info["Version"])
