"""Run differential tests and compare dispatch strategies in isolated processes."""

import argparse
import random
import subprocess
import sys
import sysconfig
from importlib import import_module
from pathlib import Path
from statistics import median

import executor

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
OUT = ROOT / "build/phase-experiment"


def worker(mode: str, task: str, packages: str) -> None:
    sys.path[:0] = [str(OUT), str(ROOT / "scripts"), packages]
    executor.mode = executor.MODES.index(mode)
    core = import_module("agent_harmony._core")
    if not Path(core.__file__ or "").is_relative_to(OUT):
        raise RuntimeError("Run the experimental build script first")

    # Check that the isolated extension really invokes the selected executor.
    class Probe:
        def should_end(self, epoch: int) -> bool:
            return epoch >= 1

        def step(self, state: object) -> None:
            self.called_from_helper = sys._getframe(1).f_code is executor.run.__code__

    target = Probe()
    queue = core.Schedule(target)
    queue.schedule_once(target, 1)
    queue.step()
    if target.called_from_helper != (mode != "native"):
        raise RuntimeError(f"Unexpected dispatch mode {mode}")
    if task == "test":
        import pytest

        raise SystemExit(
            pytest.main(
                ["tests/test_schedule.py", "tests/test_schedule_equivalence.py"]
            )
        )
    benchmark = import_module("benchmark_schedule")
    if task == "sweep":
        for size in (1, 8, 32, 128, 512, 2048, 8192, 32768, 100000, 250000):
            for case in (
                "empty",
                "two",
                "full",
                "heterogeneous",
                "mixed",
                "churn",
                "sparse",
            ):
                _, elapsed, digest = benchmark.measure(case, size)
                print(case, size, elapsed, digest)
        return
    for case, size in [
        ("empty", 10000),
        ("two", 10000),
        ("full", 10000),
        ("mixed", 10000),
        ("life", 100),
    ]:
        _, elapsed, digest = benchmark.measure(case, size)
        print(case, size, elapsed, digest)


def run(mode: str, task: str) -> str:
    cmd = [sys.executable, "-S", __file__, mode, task, sysconfig.get_path("purelib")]
    result = subprocess.run(cmd, cwd=ROOT, text=True, stdout=subprocess.PIPE)
    if result.returncode:
        print(result.stdout, file=sys.stderr)
        result.check_returncode()
    return result.stdout


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--sweep", action="store_true", help="compare ten population sizes"
    )
    task = "sweep" if parser.parse_args().sweep else "measure"
    for mode in executor.MODES:
        print(mode, run(mode, "test"), file=sys.stderr)
    results: dict[tuple[str, int, str], list[float]] = {}
    checks: dict[tuple[str, int], str] = {}
    rng = random.Random(44)
    for _ in range(7):
        for mode in rng.sample(executor.MODES, len(executor.MODES)):
            for line in run(mode, task).splitlines():
                case, size, value, digest = line.split()
                key = (case, int(size))
                if checks.setdefault(key, digest) != digest:
                    raise RuntimeError(f"Result mismatch for {case} in {mode}")
                results.setdefault((*key, mode), []).append(float(value))
    print("case,size,mode,median_ms,min_ms,max_ms")
    for (case, count, mode), values in sorted(results.items()):
        print(case, count, mode, median(values), min(values), max(values), sep=",")


if __name__ == "__main__":
    if len(sys.argv) == 4:
        worker(*sys.argv[1:])
    else:
        main()
