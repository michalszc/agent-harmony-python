"""Base classes with default scheduler hooks."""

from .protocols import ScheduleModel, ScheduleTarget


class BaseScheduleModel(ScheduleModel):
    """Model base with optional scheduler hooks."""

    __slots__ = ()

    def before_step(self) -> None:
        """Do nothing before a batch by default."""

    def after_step(self) -> None:
        """Do nothing after a batch by default."""


class BaseScheduleTarget[ModelT: ScheduleModel](ScheduleTarget[ModelT]):
    """Target base with default advance and activity hooks."""

    __slots__ = ()

    def advance(self, model: ModelT, /) -> None:
        """Leave the model and target unchanged by default."""

    def is_active(self) -> bool:
        """Keep repeating events active by default."""
        return True
