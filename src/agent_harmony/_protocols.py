"""Public contracts for models and targets used by the native scheduler."""

from abc import abstractmethod
from typing import Protocol


class ScheduleModel(Protocol):
    """Model state supplied to scheduled targets.

    A model may also define before_step() and after_step().
    """

    __slots__ = ()

    @abstractmethod
    def should_end(self, epoch: int, /) -> bool:
        """Return whether execution should stop at this epoch."""
        ...


class ScheduleTarget[ModelT: ScheduleModel](Protocol):
    """An agent or other target run by the scheduler.

    A target may also define advance(model) and is_active().
    """

    __slots__ = ()

    @abstractmethod
    def step(self, model: ModelT, /) -> None:
        """Run the target's action for the current event."""
        ...
