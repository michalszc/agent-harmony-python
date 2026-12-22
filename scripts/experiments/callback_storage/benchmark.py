"""Measure unsupported compact callback representations against the installed design."""

import argparse
import csv
import json
import random
import subprocess
import sys
import sysconfig
from importlib import import_module
from pathlib import Path
from statistics import median

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE.parent))
from callback_storage.build import MODES, OUT  # noqa: E402

IDENTITY = "test_plain_method_is_live_until_retirement"


def worker(mode: str, case: str, size: int, trace: bool, packages: str) -> None:
    sys.path[:0] = [str(OUT / mode), str(ROOT / "scripts"), packages]
    core = import_module("agent_harmony._core")
    if not Path(core.__file__ or "").resolve().is_relative_to(OUT / mode):
        raise RuntimeError("Run the isolated build first")
    if case == "tests":
        import pytest

        class Contract:
            def pytest_collection_modifyitems(self, items: list[pytest.Item]) -> None:
                if mode != "control":
                    for item in items:
                        if item.name == IDENTITY:
                            item.add_marker(
                                pytest.mark.xfail(
                                    strict=True,
                                    raises=AssertionError,
                                    reason="compact representation drops the bound method",
                                )
                            )

        raise SystemExit(
            pytest.main(
                ["tests/test_schedule.py", "tests/test_schedule_equivalence.py"],
                plugins=[Contract()],
            )
        )
    suite = import_module("benchmark_callback_storage")
    print(json.dumps(suite.measure(case, size, trace)))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--size", type=int, default=10000)
    parser.add_argument("--trials", type=int, default=7)
    parser.add_argument(
        "--cases", nargs="+", default=["one", "two", "three", "descriptor"]
    )
    parser.add_argument("--trace", action="store_true")
    parser.add_argument("--worker", nargs=3, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.size < 1 or args.trials < 1:
        parser.error("positive size and trial count required")
    if args.worker:
        mode, case, packages = args.worker
        worker(mode, case, args.size, args.trace, packages)
        return
    cmd = [sys.executable, "-S", __file__, "--size", str(args.size)]
    if args.trace:
        cmd.append("--trace")
    packages = sysconfig.get_path("purelib")
    for mode in MODES:
        subprocess.run(
            [*cmd, "--worker", mode, "tests", packages],
            cwd=ROOT,
            stdout=sys.stderr,
            check=True,
        )
    rng = random.Random(44)
    writer = csv.writer(sys.stdout)
    keys = ("registration_ms", "execution_ms", "register_delta_mib", "traced_bytes")
    writer.writerow(["case", "size", "mode", *keys])
    for case in args.cases:
        samples: dict[str, list[dict[str, float]]] = {m: [] for m in MODES}
        for _ in range(args.trials):
            for mode in rng.sample(MODES, len(MODES)):
                samples[mode].append(
                    json.loads(
                        subprocess.check_output(
                            [*cmd, "--worker", mode, case, packages], cwd=ROOT
                        )
                    )
                )
        for mode, rows in samples.items():
            writer.writerow(
                [case, args.size, mode, *(median(r[k] for r in rows) for k in keys)]
            )
        sys.stdout.flush()


if __name__ == "__main__":
    main()
