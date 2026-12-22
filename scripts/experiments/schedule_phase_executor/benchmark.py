"""Run differential tests and compare dispatch strategies in isolated processes."""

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
    for case, size in [
        ("empty", 10000),
        ("two", 10000),
        ("full", 10000),
        ("mixed", 10000),
        ("life", 100),
    ]:
        _, elapsed, digest = benchmark.measure(case, size)
        print(case, elapsed, digest)


def run(mode: str, task: str) -> str:
    cmd = [sys.executable, "-S", __file__, mode, task, sysconfig.get_path("purelib")]
    result = subprocess.run(cmd, cwd=ROOT, text=True, stdout=subprocess.PIPE)
    if result.returncode:
        print(result.stdout, file=sys.stderr)
        result.check_returncode()
    return result.stdout


def main() -> None:
    for mode in executor.MODES:
        print(mode, run(mode, "test"), file=sys.stderr)
    results: dict[tuple[str, str], list[float]] = {}
    checks: dict[str, str] = {}
    rng = random.Random(44)
    for _ in range(7):
        for mode in rng.sample(executor.MODES, len(executor.MODES)):
            for line in run(mode, "measure").splitlines():
                case, value, digest = line.split()
                if checks.setdefault(case, digest) != digest:
                    raise RuntimeError(f"Result mismatch for {case} in {mode}")
                results.setdefault((case, mode), []).append(float(value))
    print("case,mode,execution_ms")
    for (case, mode), values in sorted(results.items()):
        print(case, mode, round(median(values), 3), sep=",")


if __name__ == "__main__":
    if len(sys.argv) == 4:
        worker(*sys.argv[1:])
    else:
        main()
