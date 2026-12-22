"""Run Conway's Game of Life on a torus using Field and Schedule."""

import argparse
from collections.abc import Sequence
from pathlib import Path

from agent_harmony import Field, Schedule, ScheduleModel, ScheduleTarget


class Life(ScheduleModel):
    neighbor_counts: memoryview
    flat_counts: memoryview

    def __init__(self, rows: Sequence[str], epochs: int) -> None:
        size = len(rows)
        self.field: Field[Cell] = Field(size, size, toroidal=True)
        self.epochs = epochs
        self.cells = [
            [Cell((x, y), value == "1") for x, value in enumerate(row)]
            for y, row in enumerate(rows)
        ]
        for row in self.cells:
            for cell in row:
                # Cells never move, so their row-major offsets stay valid.
                x, y = cell.position
                cell.index = y * size + x
                self.field.place(cell, cell.position)

    def should_end(self, epoch: int) -> bool:
        return epoch >= self.epochs

    def before_step(self) -> None:
        alive = bytes([cell.alive for row in self.cells for cell in row])
        mask = memoryview(alive).cast("B", (self.field.height, self.field.width))
        self.neighbor_counts = self.field.neighbor_counts(mask=mask)
        # Reshape the same unsigned 64-bit counts without copying them.
        self.flat_counts = self.neighbor_counts.cast("B").cast("Q")

    def rows(self) -> tuple[str, ...]:
        return tuple(
            "".join("1" if cell.alive else "0" for cell in row) for row in self.cells
        )


class Cell(ScheduleTarget[Life]):
    __slots__ = ("alive", "index", "next_alive", "position")
    index: int

    def __init__(self, position: tuple[int, int], alive: bool) -> None:
        self.position = position
        self.alive = alive
        self.next_alive = alive

    def step(self, model: Life) -> None:
        live_neighbors = model.flat_counts[self.index]
        self.next_alive = live_neighbors == 3 or (self.alive and live_neighbors == 2)

    def advance(self, model: Life) -> None:
        self.alive = self.next_alive


def schedule_life(model: Life) -> Schedule[Life]:
    schedule = Schedule(model)
    cells = [cell for row in model.cells for cell in row]
    schedule.schedule_repeating_many(cells, 1, order=1)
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
