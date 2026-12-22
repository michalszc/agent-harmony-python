"""Fresh-process Game of Life timings on Linux and macOS, in milliseconds."""

import argparse
import csv
import hashlib
import json
import resource
import subprocess
import sys
from importlib import util
from pathlib import Path
from statistics import median
from time import perf_counter_ns
from types import ModuleType

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "examples/game_of_life"
SIZES = (10, 50, 100, 250, 500)


def load_example(path: Path) -> ModuleType:
    spec = util.spec_from_file_location("life_example", path)
    if spec is None or spec.loader is None:
        raise ValueError(f"Cannot import {path}")
    module = util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def measure(
    path: Path, size: int, epochs: int, detailed: bool
) -> dict[str, float | str]:
    life = load_example(path)
    start = perf_counter_ns()
    rows = (
        (EXAMPLE / "initial_states" / f"{size}.txt")
        .read_text(encoding="ascii")
        .splitlines()
    )
    model = life.Life(rows, epochs)
    initialized = perf_counter_ns()
    schedule = life.schedule_life(model)
    registered = perf_counter_ns()
    schedule.execute()
    finished = perf_counter_ns()
    assert schedule.epoch == epochs
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    result: dict[str, float | str] = {
        "setup_ms": (initialized - start) / 1e6,
        "register_ms": (registered - initialized) / 1e6,
        "execute_ms": (finished - registered) / 1e6,
        "peak_mib": peak / (1048576 if sys.platform == "darwin" else 1024),
        "sha256": hashlib.sha256("".join(model.rows()).encode("ascii")).hexdigest(),
    }
    if detailed:
        # Replay the component operations outside the timed simulation.
        field = life.Field(size, size, toroidal=True)
        started = perf_counter_ns()
        for row in model.cells:
            for cell in row:
                field.place(cell, cell.position)
        result["place_ms"] = (perf_counter_ns() - started) / 1e6
        counts_ns = 0

        class Meter:
            height = width = size

            def neighbor_counts(self, *, mask: memoryview) -> memoryview:
                nonlocal counts_ns
                t = perf_counter_ns()
                counts: memoryview = field.neighbor_counts(mask=mask)
                counts_ns += perf_counter_ns() - t
                return counts

        model.field = Meter()
        started = perf_counter_ns()
        for _ in range(10):
            model.before_step()
        elapsed = perf_counter_ns() - started
        result["prepare_excluding_counts_ms_per_tick"] = (elapsed - counts_ns) / 1e7
        result["counts_ms_per_tick"] = counts_ns / 1e7
    return result


def sample(
    path: Path, size: int, epochs: int, detailed: bool = False
) -> dict[str, float | str]:
    cmd = [
        sys.executable,
        __file__,
        "--worker",
        str(path),
        "--size",
        str(size),
        "--epochs",
        str(epochs),
    ]
    if detailed:
        cmd.append("--detailed")
    result: dict[str, float | str] = json.loads(subprocess.check_output(cmd))
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--size", type=int, choices=SIZES, default=500)
    parser.add_argument("--epochs", type=int, default=10)
    parser.add_argument("--worker", type=Path, help=argparse.SUPPRESS)
    parser.add_argument("--detailed", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.epochs < 1:
        parser.error("epochs must be positive")
    if args.worker:
        print(json.dumps(measure(args.worker, args.size, args.epochs, args.detailed)))
        return
    rows = [sample(EXAMPLE / "main.py", args.size, args.epochs, True) for _ in range(7)]
    if len({r["sha256"] for r in rows}) != 1:
        raise RuntimeError("Board mismatch between trials")
    writer = csv.writer(sys.stdout)
    writer.writerow(["size", "epochs", *rows[0]])
    writer.writerow(
        [
            args.size,
            args.epochs,
            *(
                rows[0][key]
                if key == "sha256"
                else median(float(row[key]) for row in rows)
                for key in rows[0]
            ),
        ]
    )


if __name__ == "__main__":
    main()
