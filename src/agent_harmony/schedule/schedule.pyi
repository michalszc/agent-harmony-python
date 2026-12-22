"""Native event scheduler."""

from collections.abc import Iterable

from .protocols import ScheduleModel, ScheduleTarget

class Schedule[ModelT: ScheduleModel]:
    """Order simulation events by epoch, priority, and insertion order.

    For each batch, the scheduler calls the model's before hook, all target
    steps, all available advances, repeat decisions, and the after hook.
    Events added during callbacks run in a later batch, even at the current
    epoch. Callback exceptions propagate and close the schedule. Completed
    model changes persist.
    """

    def __init__(self, model: ModelT) -> None:
        """Create a schedule starting at epoch zero.

        Args:
            model: Model state passed to targets and consulted for termination.
        """
        ...
    @property
    def epoch(self) -> int:
        """Current simulation epoch."""
        ...
    def schedule_once(
        self, target: ScheduleTarget[ModelT], time: int, *, order: int = 0
    ) -> None:
        """Queue one event for a target.

        Args:
            target: Agent or batch target that implements `step(model)`.
            time: Current or future epoch at which to run the event.
            order: Priority within the epoch. Lower values run first.

        Raises:
            ValueError: The requested epoch is in the past.
            RuntimeError: The schedule is closed.
        """
        ...
    def schedule_repeating(
        self,
        target: ScheduleTarget[ModelT],
        time: int,
        *,
        order: int = 0,
        interval: int = 1,
    ) -> None:
        """Queue an event that repeats while its target stays active.

        The scheduler checks `is_active()`, when provided, after the step and
        advance phases. A false result prevents subsequent repetitions.

        Args:
            target: Agent or batch target that implements `step(model)`.
            time: Current or future epoch at which the event first runs.
            order: Priority within an epoch. Lower values run first.
            interval: Positive number of epochs between repetitions.

        Raises:
            ValueError: The start epoch is in the past or the interval is zero.
            RuntimeError: The schedule is closed.
        """
        ...
    def schedule_repeating_many(
        self,
        targets: Iterable[ScheduleTarget[ModelT]],
        time: int,
        *,
        order: int = 0,
        interval: int = 1,
    ) -> None:
        """Queue a repeating event for each target in iteration order.

        Callbacks are captured as each target is registered. If iteration or
        registration raises, previously registered events stay queued. An empty
        iterable queues no events.

        Args:
            targets: Agents or batch targets that implement `step(model)`.
            time: Current or future epoch at which the events first run.
            order: Priority within the epoch. Lower values run first.
            interval: Positive number of epochs between repetitions.
        """
        ...
    def step(self) -> None:
        """Run the next event batch and update the epoch.

        An empty event queue advances the epoch by one and runs the model hooks.

        Raises:
            RuntimeError: The schedule is closed or already running.
        """
        ...
    def execute(self) -> None:
        """Run batches until the model's `should_end(epoch)` returns true.

        The stop predicate runs before the first batch and between batches.

        Raises:
            RuntimeError: The schedule is closed or already running.
        """
        ...
