"""Build the isolated experiment from the pinned headers and current bindings."""

import shutil
import subprocess
import sys
import tomllib
from pathlib import Path
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
OUT = ROOT / "build/phase-experiment"


def replace(path: Path, old: str, new: str) -> None:
    text = path.read_text()
    if text.count(old) != 1:
        raise RuntimeError(f"Review phase integration for changed source {path}")
    path.write_text(text.replace(old, new))


def prepare(root: Path) -> None:
    shutil.copy(ROOT / "CMakeLists.txt", root)
    shutil.copytree(ROOT / "cpp", root / "cpp")
    headers = Path("external/agent-harmony/include")
    shutil.copytree(ROOT / headers, root / headers)
    replace(
        root / headers / "schedule/ScheduleImpl.hpp",
        """    for (auto& event : events) event.step(model);
    if constexpr ((Advanceable<Agents, M> && ...)) {
        for (auto& event : events) event.advance(model);
    }""",
        "    dispatch_phases(events, model);",
    )
    folder = root / "cpp/bindings/schedule"
    shutil.copy(HERE / "phase.hpp", folder)
    header = folder / "schedule.hpp"
    replace(
        header,
        "    Event* retired = nullptr;",
        """    Event* retired = nullptr;
    nb::object steps, advances;
    nb::object runner = nb::module_::import_("executor").attr("run");
    int mode = nb::cast<int>(nb::module_::import_("executor").attr("mode"));""",
    )
    with header.open("a") as stream:
        stream.write('\n#include "phase.hpp"\n')
    source = folder / "schedule.cpp"
    replace(
        source,
        "    Py_VISIT(schedule.model.stop.ptr());",
        """    Py_VISIT(schedule.model.stop.ptr());
    Py_VISIT(schedule.model.runner.ptr());
    Py_VISIT(schedule.model.steps.ptr());
    Py_VISIT(schedule.model.advances.ptr());""",
    )
    replace(
        source,
        "    native->step();",
        """    native->step();
    if (model.retired) {
        model.steps.reset();
        model.advances.reset();
    }""",
    )


def main() -> None:
    version = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]["version"]
    nb = subprocess.check_output(
        [sys.executable, "-m", "nanobind", "--cmake_dir"], text=True
    ).strip()
    with TemporaryDirectory(prefix="schedule-phase-") as tmp:
        root = Path(tmp)
        prepare(root)
        build = root / "out"
        subprocess.run(
            [
                "cmake",
                "-S",
                str(root),
                "-B",
                str(build),
                "-DSKBUILD=ON",
                f"-DSKBUILD_PROJECT_VERSION={version}",
                "-DCMAKE_BUILD_TYPE=Release",
                f"-DPython_EXECUTABLE={sys.executable}",
                f"-Dnanobind_DIR={nb}",
            ],
            check=True,
        )
        subprocess.run(
            ["cmake", "--build", str(build), "--config", "Release", "--parallel", "4"],
            check=True,
        )
        shutil.copytree(
            ROOT / "src/agent_harmony",
            OUT / "agent_harmony",
            dirs_exist_ok=True,
            ignore=shutil.ignore_patterns("__pycache__", "*.so", "*.pyd"),
        )
        subprocess.run(
            [
                "cmake",
                "--install",
                str(build),
                "--config",
                "Release",
                "--prefix",
                str(OUT),
            ],
            check=True,
        )


if __name__ == "__main__":
    main()
