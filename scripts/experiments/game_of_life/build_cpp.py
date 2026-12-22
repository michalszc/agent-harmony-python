"""Build the pinned native Game of Life model and three diagnostic controls."""

import argparse
import io
import os
import shutil
import subprocess
import tarfile
from pathlib import Path
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
OUT = ROOT / "build/game-of-life"
REFERENCE = "70830a60dc1cd6235ec0bbf7394f2e1216f3860e"
PINNED = "c3cf3911bb5c2f1bf2be7d2618f20c0b114040bb"
CURRENT = "25c8661c5acc7e0f3ad137ae7e8c017efd15966a"
MODEL = Path("game_of_life/AgH/without_visualization")
NATIVE = ("cpp_original", "cpp_current", "cpp_reserved", "cpp_bulk")


def export(repo: Path, revision: str, folder: Path, dest: Path) -> Path:
    data = subprocess.check_output(
        ["git", "-C", str(repo), "archive", revision, str(folder)]
    )
    with tarfile.open(fileobj=io.BytesIO(data)) as archive:
        archive.extractall(dest, filter="data")
    return dest / folder


def replace(path: Path, old: str, new: str) -> None:
    text = path.read_text()
    if text.count(old) != 1:
        raise RuntimeError(f"Unexpected reference source in {path}")
    path.write_text(text.replace(old, new))


def build(reference: Path, engine: Path, compiler: str) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="life-native-") as directory:
        root = Path(directory)
        model = export(reference, REFERENCE, MODEL, root)
        original = export(engine, PINNED, Path("include"), root / "old")
        current = export(engine, CURRENT, Path("include"), root / "current")
        reserved = root / "reserved"
        shutil.copytree(current, reserved)
        replace(
            reserved / "utilities/Utils.hpp",
            "    std::vector<A> result;",
            "    std::vector<A> result;\n    if (r == 1) result.reserve(9);",
        )
        # Newer Point coordinates are unsigned. The model only supplies nonnegative indices.
        modern = root / "modern"
        shutil.copytree(model, modern)
        replace(
            modern / "SimState.cpp",
            "{x, y}",
            "{static_cast<size_t>(x), static_cast<size_t>(y)}",
        )
        bulk = root / "bulk"
        shutil.copytree(modern, bulk)
        replace(
            bulk / "SimState.hpp",
            "    int duration;",
            "    int duration;\n    std::vector<unsigned char> mask, counts;",
        )
        replace(
            bulk / "SimState.cpp",
            "void SimState::beforeStep() {}",
            (HERE / "bulk.cpp").read_text(),
        )
        agent = bulk / "Agent.cpp"
        text = agent.read_text()
        replace(
            agent,
            text[text.index("    std::vector") : text.index("    if (alive)")],
            "    const auto aliveNeighbours = model.counts[pos->y * model.space.getWidth() + pos->x];\n",
        )
        for name, src, headers in zip(
            NATIVE,
            (model, modern, modern, bulk),
            (original, current, reserved, current),
            strict=True,
        ):
            subprocess.run(
                [
                    compiler,
                    "-std=c++20",
                    "-O3",
                    "-DNDEBUG",
                    "-include",
                    "algorithm",
                    f"-I{src}",
                    f"-I{headers}",
                    str(HERE / "timed.cpp"),
                    str(src / "Agent.cpp"),
                    str(src / "SimState.cpp"),
                    "-o",
                    str(OUT / name),
                ],
                check=True,
            )
            print(f"Built {name}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--reference", type=Path, default=ROOT / "build/callbacks/reference"
    )
    parser.add_argument("--engine", type=Path, default=ROOT / "external/agent-harmony")
    args = parser.parse_args()
    compiler = os.environ.get("CXX", "c++")
    subprocess.run([compiler, "--version"], check=True)
    build(args.reference, args.engine, compiler)
