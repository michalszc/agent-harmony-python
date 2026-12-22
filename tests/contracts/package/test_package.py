"""Smoke tests shared by editable, wheel, and sdist installations."""

from importlib import machinery, metadata, resources

import agent_harmony
from agent_harmony import _core


def test_package_import() -> None:
    assert agent_harmony.__name__ == "agent_harmony"


def test_package_version() -> None:
    assert agent_harmony.__version__ == metadata.version("agent-harmony")
    assert agent_harmony.__version__ == _core.__version__


def test_native_extension_loaded() -> None:
    assert _core.__file__ is not None
    assert any(
        _core.__file__.endswith(suffix) for suffix in machinery.EXTENSION_SUFFIXES
    )


def test_package_is_typed() -> None:
    package = resources.files("agent_harmony")
    assert package.joinpath("py.typed").is_file()
    assert package.joinpath("_core.pyi").is_file()
    assert package.joinpath("space", "field.pyi").is_file()
    assert package.joinpath("schedule", "schedule.pyi").is_file()


def test_sectional_imports_reexport_the_same_types() -> None:
    from agent_harmony.schedule import (
        BaseScheduleModel,
        BaseScheduleTarget,
        Schedule,
        ScheduleModel,
        ScheduleTarget,
    )
    from agent_harmony.space import Field
    from agent_harmony.space.field import Field as SectionField

    assert agent_harmony.Field is Field is SectionField is _core.Field
    assert agent_harmony.Schedule is Schedule is _core.Schedule
    assert agent_harmony.ScheduleModel is ScheduleModel
    assert agent_harmony.ScheduleTarget is ScheduleTarget
    assert agent_harmony.BaseScheduleModel is BaseScheduleModel
    assert agent_harmony.BaseScheduleTarget is BaseScheduleTarget


def test_release_metadata() -> None:
    info = metadata.metadata("agent-harmony")
    assert "Development Status :: 3 - Alpha" in info.get_all("Classifier", [])
    assert "agent-based modeling framework" in info["Summary"]
    assert not info.get_all("Requires-Dist")
