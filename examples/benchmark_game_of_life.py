"""Compare scheduled headless Game of Life with the pinned C++ model."""

import argparse
import os
import platform
import random
import shlex
import statistics
import subprocess
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

from game_of_life import Life, schedule_life

REFERENCE_REVISION = "70830a60dc1cd6235ec0bbf7394f2e1216f3860e"
REFERENCE_PATH = "game_of_life/AgH/without_visualization"
EXAMPLES = Path(__file__).resolve().parent
HEADERS = EXAMPLES.parent / "external/agent-harmony/include"
SIZE = 256
EPOCHS = 100
RUNS = 5

type Result = tuple[float, tuple[str, ...]]


def compile_reference(checkout: Path, build_dir: Path, compiler: list[str]) -> Path:
    for filename in ("Agent.cpp", "Agent.hpp", "SimState.cpp", "SimState.hpp"):
        source = subprocess.check_output(
            [
                "git",
                "-C",
                str(checkout),
                "show",
                f"{REFERENCE_REVISION}:{REFERENCE_PATH}/{filename}",
            ]
        )
        (build_dir / filename).write_bytes(source)

    binary = build_dir / "life-reference"
    # Supply the reference's implicit algorithm include and allow its int coordinates.
    subprocess.run(
        [
            *compiler,
            "-std=c++20",
            "-O3",
            "-DNDEBUG",
            "-Wno-narrowing",
            "-include",
            "algorithm",
            "-I",
            str(HEADERS),
            "-I",
            str(build_dir),
            str(EXAMPLES / "game_of_life_benchmark.cpp"),
            str(build_dir / "Agent.cpp"),
            str(build_dir / "SimState.cpp"),
            "-o",
            str(binary),
        ],
        check=True,
    )
    return binary


def run_cpp(binary: Path, board: Path) -> Result:
    result = subprocess.run(
        [str(binary), str(EPOCHS), str(board), str(SIZE)],
        check=True,
        capture_output=True,
        text=True,
    )
    return float(result.stderr), tuple(result.stdout.splitlines())


def run_scheduled(rows: tuple[str, ...]) -> Result:
    model = Life(rows, EPOCHS)
    schedule = schedule_life(model)
    start = perf_counter()
    schedule.execute()
    elapsed = perf_counter() - start
    return elapsed, model.rows()


def run_python(rows: tuple[str, ...]) -> Result:
    live = {
        (x, y)
        for y, row in enumerate(rows)
        for x, cell in enumerate(row)
        if cell == "1"
    }
    offsets = tuple((dx, dy) for dy in (-1, 0, 1) for dx in (-1, 0, 1) if dx or dy)
    start = perf_counter()
    for _ in range(EPOCHS):
        counts = Counter(
            ((x + dx) % SIZE, (y + dy) % SIZE) for x, y in live for dx, dy in offsets
        )
        live = {
            cell
            for cell, count in counts.items()
            if count == 3 or (count == 2 and cell in live)
        }
    elapsed = perf_counter() - start
    final = tuple(
        "".join("1" if (x, y) in live else "0" for x in range(SIZE))
        for y in range(SIZE)
    )
    return elapsed, final


def hardware() -> str:
    if platform.system() == "Darwin":
        info = subprocess.run(
            ["system_profiler", "SPHardwareDataType"],
            capture_output=True,
            text=True,
            check=False,
        )
        for line in info.stdout.splitlines():
            label, _, value = line.strip().partition(":")
            if label in {"Chip", "Processor Name"}:
                return value.strip()
    return platform.processor() or platform.machine()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference", type=Path, required=True)
    args = parser.parse_args()

    compiler = shlex.split(os.environ.get("CXX", "c++"))
    generator = random.Random(2026)
    rows = tuple(
        "".join("1" if generator.random() < 0.3 else "0" for _ in range(SIZE))
        for _ in range(SIZE)
    )
    cpp_times, scheduled_times, python_times = [], [], []
    with TemporaryDirectory(prefix="agent-harmony-benchmark-") as temporary:
        build_dir = Path(temporary)
        binary = compile_reference(args.reference, build_dir, compiler)
        board = build_dir / "board.txt"
        board.write_text("\n".join(rows) + "\n", encoding="ascii")

        for _ in range(RUNS):
            cpp_time, cpp_board = run_cpp(binary, board)
            scheduled_time, scheduled_board = run_scheduled(rows)
            python_time, python_board = run_python(rows)
            if not cpp_board == scheduled_board == python_board:
                raise RuntimeError(
                    "The three simulations produced different final boards"
                )
            cpp_times.append(cpp_time)
            scheduled_times.append(scheduled_time)
            python_times.append(python_time)

    cpp = statistics.median(cpp_times)
    scheduled = statistics.median(scheduled_times)
    python = statistics.median(python_times)
    version = subprocess.check_output([*compiler, "--version"], text=True)
    print(
        f"{hardware()} | Python {platform.python_version()} | {version.splitlines()[0]}"
    )
    print(f"{SIZE} x {SIZE}, {EPOCHS} generations, {RUNS} runs, identical final boards")
    print(f"C++ per-cell:         {cpp:.6f} s")
    print(f"Python Field + Schedule: {scheduled:.6f} s")
    print(f"Standard-library Python: {python:.6f} s")
    print(f"Python Field + Schedule / C++: {scheduled / cpp:.3f}x")
    if scheduled >= python:
        raise RuntimeError("The bulk Field path did not beat the Python reference")


if __name__ == "__main__":
    main()
