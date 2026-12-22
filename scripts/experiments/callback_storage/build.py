"""Build disposable variants without changing the installed package."""

import shutil
import subprocess
import sys
import tomllib
from pathlib import Path
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
OUT = ROOT / "build/callback-storage"
MODES = ("control", "decompose", "direct", "combined")


def prepare(root: Path, mode: str) -> None:
    folder = Path("cpp/bindings/schedule")
    dest = root / folder
    for name in ("schedule.hpp", "event_store.hpp", "schedule.cpp"):
        shutil.copy(ROOT / folder / name, dest)
    if mode == "control":
        return
    header = dest / "schedule.hpp"
    text = header.read_text()
    if mode == "combined":
        subprocess.run(
            [
                "git",
                "apply",
                "--unidiff-zero",
                "--include=cpp/bindings/schedule/event_store.hpp",
                str(HERE / "empty.patch"),
            ],
            cwd=root,
            check=True,
        )
        text = text.replace(
            "struct Event {",
            "struct Event {\n    Event() noexcept : model(nullptr), repeating(false) {}",
        )
    header.write_text(
        text.replace(
            "    bool repeating;", "    bool repeating;\n    unsigned char direct = 0;"
        )
    )
    source = dest / "schedule.cpp"
    text = source.read_text()
    flag = "false" if mode == "decompose" else "true"
    text = (
        text[: text.index("Event::Event(")]
        + f"constexpr bool direct_capture = {flag};\n"
        + (HERE / "capture.inc").read_text()
        + text[text.index("void Event::step(") :]
    )
    for hook, member in [
        ("Step", "step"),
        ("Advance", "advance"),
        ("Active", "active"),
    ]:
        old = f"call_target({member}_callback"
        if text.count(old) != 1:
            raise RuntimeError(f"Review dispatch for {hook}")
        text = text.replace(old, f"invoke(*this, {hook}, {member}_callback")
    source.write_text(text)


def main() -> None:
    version = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]["version"]
    nb = subprocess.check_output(
        [sys.executable, "-m", "nanobind", "--cmake_dir"], text=True
    ).strip()
    with TemporaryDirectory(prefix="callback-storage-") as tmp:
        root = Path(tmp)
        shutil.copy(ROOT / "CMakeLists.txt", root)
        for folder in ("cpp", "external/agent-harmony/include"):
            shutil.copytree(ROOT / folder, root / folder)
        for mode in MODES:
            prepare(root, mode)
            build = root / "out" / mode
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
                [
                    "cmake",
                    "--build",
                    str(build),
                    "--config",
                    "Release",
                    "--parallel",
                    "4",
                ],
                check=True,
            )
            out = OUT / mode
            shutil.copytree(
                ROOT / "src/agent_harmony",
                out / "agent_harmony",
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
                    str(out),
                ],
                check=True,
            )


if __name__ == "__main__":
    main()
