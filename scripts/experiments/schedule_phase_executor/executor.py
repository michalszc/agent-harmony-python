"""Private helper imported only by the experimental extension."""

from collections.abc import Callable, Sequence

MODES = ("native", "fresh", "reuse", "cached")
mode = 0


def run(callbacks: Sequence[Callable[[object], object]], state: object) -> None:
    try:
        for callback in callbacks:
            callback(state)
    finally:
        # An exception traceback may outlive the schedule.
        del callbacks, state
