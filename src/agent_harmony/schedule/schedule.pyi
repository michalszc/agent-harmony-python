"""Native event scheduler."""

from .protocols import ScheduleModel, ScheduleTarget

class Schedule[ModelT: ScheduleModel]:
    def __init__(self, model: ModelT) -> None: ...
    @property
    def epoch(self) -> int: ...
    def schedule_once(
        self, target: ScheduleTarget[ModelT], time: int, *, order: int = 0
    ) -> None: ...
    def schedule_repeating(
        self,
        target: ScheduleTarget[ModelT],
        time: int,
        *,
        order: int = 0,
        interval: int = 1,
    ) -> None: ...
    def step(self) -> None: ...
    def execute(self) -> None: ...
