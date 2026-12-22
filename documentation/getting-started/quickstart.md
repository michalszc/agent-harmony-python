# Quick start

This example schedules a single agent to move one cell per epoch. The Python
agent defines the rule, while the native grid and scheduler perform the spatial
and event operations.

```python
from agent_harmony.schedule import BaseScheduleModel, BaseScheduleTarget, Schedule
from agent_harmony.space import Field


class Model(BaseScheduleModel):
    def __init__(self) -> None:
        self.field: Field[Walker] = Field(4, 1)

    def should_end(self, epoch: int) -> bool:
        return epoch >= 2


class Walker(BaseScheduleTarget[Model]):
    def step(self, model: Model) -> None:
        position = model.field.position(self)
        assert position is not None
        x, y = position
        model.field.move(self, (x + 1, y))


model = Model()
walker = Walker()
model.field.place(walker, (0, 0))
schedule = Schedule(model)
schedule.schedule_repeating(walker, 1)
schedule.execute()

assert model.field.get((2, 0)) is walker
```

See the [API reference](../reference/index.md) and [examples](../examples.md)
for neighborhood queries and bulk updates.
