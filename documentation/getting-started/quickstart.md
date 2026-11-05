# Quick start

This example schedules a single agent to move one cell per epoch. The Python
agent defines the rule, while the native grid and scheduler perform the spatial
and event operations.

```python
from agent_harmony import Field, Schedule


class Walker:
    def step(self, model):
        x, y = model.field.position(self)
        model.field.move(self, (x + 1, y))


class Model:
    def __init__(self):
        self.field = Field(4, 1)

    def should_end(self, epoch):
        return epoch >= 2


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
