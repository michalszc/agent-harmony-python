"""Run Conway's Game of Life on a torus using Field and Schedule."""

import argparse
from collections.abc import Sequence
from pathlib import Path

import numpy as np
from numpy.typing import NDArray

from agent_harmony import Field, Schedule


class Cell:
    __slots__ = ()


class Life:
    def __init__(self, rows: Sequence[str], epochs: int) -> None:
        size = len(rows)
        self.field: Field[Cell] = Field(size, size, toroidal=True)
        self.epochs = epochs
        coords = np.array(
            [
                (x, y)
                for y, row in enumerate(rows)
                for x, cell in enumerate(row)
                if cell == "1"
            ],
            dtype=np.uint64,
        ).reshape(-1, 2)
        self.field.apply_batch(place=[Cell() for _ in coords], place_at=coords)

    def should_end(self, epoch: int) -> bool:
        return epoch >= self.epochs

    def rows(self) -> tuple[str, ...]:
        return tuple(
            "".join("1" if cell else "0" for cell in row)
            for row in np.asarray(self.field.cell_ids())
        )


class LifeTick:
    def step(self, model: Life) -> None:
        field = model.field
        handles: NDArray[np.uint64] = np.asarray(field.cell_ids())
        counts = np.asarray(field.neighbor_counts())
        alive = handles != 0
        next_alive = (counts == 3) | (alive & (counts == 2))

        y, x = np.nonzero(next_alive & ~alive)
        births = np.column_stack((x, y)).astype(np.uint64)
        deaths = handles[alive & ~next_alive]
        field.apply_batch(place=[Cell() for _ in x], place_at=births, remove=deaths)


def schedule_life(model: Life) -> Schedule[Life]:
    schedule = Schedule(model)
    schedule.schedule_repeating(LifeTick(), 1)
    return schedule


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("epochs", type=int)
    parser.add_argument("initial_state_file", type=Path)
    parser.add_argument("size", type=int)
    args = parser.parse_args()

    if args.epochs < 0 or args.size <= 0:
        parser.error("epochs must be nonnegative and size must be positive")
    try:
        rows = args.initial_state_file.read_text(encoding="ascii").splitlines()
    except (OSError, UnicodeError) as error:
        parser.error(str(error))
    if len(rows) != args.size or any(
        len(row) != args.size or set(row) - {"0", "1"} for row in rows
    ):
        parser.error("initial state must contain size rows of size binary digits")

    model = Life(rows, args.epochs)
    schedule_life(model).execute()
    print("\n".join(model.rows()))


if __name__ == "__main__":
    main()
