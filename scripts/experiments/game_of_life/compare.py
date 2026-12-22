"""Compare the same starting board across Python and native Life models."""

import argparse
import csv
import hashlib
import random
import subprocess
import sys
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory

from build_cpp import NATIVE, OUT, ROOT

sys.path.insert(0, str(ROOT / "scripts"))
from benchmark_game_of_life import EXAMPLE, SIZES, sample

BASELINE = "8a647d78fd93ce138ff940480fbb04ea7296515e"
INDEXED = "d1e400f6403b990573c95e7aa1a336fe45503a8c"
METRICS = ("setup_ms", "register_ms", "execute_ms", "peak_mib")


def python_variants(folder: Path) -> dict[str, Path]:
    variants = {"python_final": EXAMPLE / "main.py"}
    for name, revision in [("python_original", BASELINE), ("python_index", INDEXED)]:
        path = folder / f"{name}.py"
        path.write_bytes(
            subprocess.check_output(
                [
                    "git",
                    "-C",
                    str(ROOT),
                    "show",
                    f"{revision}:examples/game_of_life/main.py",
                ]
            )
        )
        variants[name] = path
    baseline = variants["python_original"].read_text()
    expr = "cell.alive for row in self.cells for cell in row"
    if baseline.count(f"bytes({expr})") != 1:
        raise RuntimeError("Review mask-only variant")
    path = folder / "python_mask.py"
    path.write_text(baseline.replace(f"bytes({expr})", f"bytes([{expr}])"))
    variants["python_mask"] = path
    return variants


def native_sample(name: str, size: int, epochs: int) -> dict[str, float | str]:
    board = EXAMPLE / "initial_states" / f"{size}.txt"
    output = subprocess.check_output([OUT / name, str(epochs), board, str(size)])
    timings, cells = output.split(b"\n", 1)
    if len(cells) != size * size or set(cells) - set(b"01"):
        raise ValueError(f"Invalid board from {name}")
    setup, registration, execution, rss = map(float, timings.split())
    return {
        "setup_ms": setup,
        "register_ms": registration,
        "execute_ms": execution,
        "peak_mib": rss / (1048576 if sys.platform == "darwin" else 1024),
        "sha256": hashlib.sha256(cells).hexdigest(),
    }


def compare(size: int, epochs: int, variants: dict[str, Path]) -> None:
    board = (
        (EXAMPLE / "initial_states" / f"{size}.txt")
        .read_text(encoding="ascii")
        .splitlines()
    )
    if len(board) != size or any(
        len(row) != size or set(row) - set("01") for row in board
    ):
        raise ValueError("Invalid input board")
    names = [*variants, *NATIVE]
    samples: dict[str, list[dict[str, float | str]]] = {name: [] for name in names}
    rng = random.Random(44)
    expected = None
    for _ in range(7):
        for name in rng.sample(names, len(names)):
            row = (
                sample(variants[name], size, epochs)
                if name in variants
                else native_sample(name, size, epochs)
            )
            if expected is None:
                expected = row["sha256"]
            if row["sha256"] != expected:
                raise RuntimeError(
                    f"Board mismatch for {name} at size {size} after {epochs} epochs"
                )
            samples[name].append(row)
    writer = csv.writer(sys.stdout)
    for name, rows in samples.items():
        medians = [median(float(row[key]) for row in rows) for key in METRICS]
        writer.writerow([name, size, epochs, *medians, expected])
    sys.stdout.flush()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--size", type=int, choices=SIZES, default=500)
    parser.add_argument("--epochs", type=int, default=10)
    args = parser.parse_args()
    if args.epochs < 1:
        parser.error("epochs must be positive")
    with TemporaryDirectory(prefix="life-python-") as tmp:
        variants = python_variants(Path(tmp))
        csv.writer(sys.stdout).writerow(
            ["variant", "size", "epochs", *METRICS, "sha256"]
        )
        compare(args.size, args.epochs, variants)


if __name__ == "__main__":
    main()
