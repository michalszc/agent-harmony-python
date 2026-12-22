"""Base classes with default scheduler hooks."""

from .protocols import ScheduleModel, ScheduleTarget


class BaseScheduleModel(ScheduleModel):
    """Base class with no-op hooks before and after each batch.

    Implement `should_end(epoch)` to decide when the simulation stops.
    """

    __slots__ = ()

    def before_step(self) -> None:
        """Run before target steps, including when the event queue is empty.

        Override this hook to prepare model state for the current epoch.
        The default implementation leaves the model unchanged.
        """

    def after_step(self) -> None:
        """Run after target advances and repeat decisions.

        Override this hook to observe or update the model at the end of a batch.
        The default implementation leaves the model unchanged.
        """


class BaseScheduleTarget[ModelT: ScheduleModel](ScheduleTarget[ModelT]):
    """Base class for targets that may advance and repeat.

    Implement `step(model)` to define what the target does in a batch.
    """

    __slots__ = ()

    def advance(self, model: ModelT, /) -> None:
        """Apply staged changes after all target steps in the batch.

        The default implementation leaves the model and target unchanged.

        Args:
            model: Model state associated with the schedule.
        """

    def is_active(self) -> bool:
        """Decide whether to keep this repeating event after the batch.

        Returns:
            `True` by default. Override this hook to return `False` when the
            event should stop repeating.
        """
        return True
