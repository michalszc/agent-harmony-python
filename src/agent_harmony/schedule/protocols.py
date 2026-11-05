"""Public contracts for models and targets used by the native scheduler."""

from abc import abstractmethod
from typing import Protocol


class ScheduleModel(Protocol):
    """Minimum interface for model state passed to a schedule.

    A model may also provide `before_step()` and `after_step()`. Use
    [BaseScheduleModel][agent_harmony.schedule.base.BaseScheduleModel] to
    inherit default implementations of these hooks.
    """

    __slots__ = ()

    @abstractmethod
    def should_end(self, epoch: int, /) -> bool:
        """Decide whether execution should stop before the next batch.

        Args:
            epoch: Current simulation epoch.

        Returns:
            `True` to end execution, or `False` to run another batch.
        """
        ...


class ScheduleTarget[ModelT: ScheduleModel](Protocol):
    """Minimum interface for an agent or batch target.

    A target may also provide `advance(model)` and `is_active()`. Use
    [BaseScheduleTarget][agent_harmony.schedule.base.BaseScheduleTarget] to
    inherit default implementations of these hooks.
    """

    __slots__ = ()

    @abstractmethod
    def step(self, model: ModelT, /) -> None:
        """Run the target's action during the step phase.

        Args:
            model: Model state associated with the schedule.
        """
        ...
