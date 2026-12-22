# Agent-Harmony Python

<p align="center">
  <a href="https://pypi.org/project/agent-harmony/"><img src="https://img.shields.io/pypi/v/agent-harmony" alt="PyPI version"></a>
  <a href="https://pypi.org/project/agent-harmony/"><img src="https://img.shields.io/pypi/dm/agent-harmony" alt="PyPI monthly downloads"></a>
  <a href="https://github.com/michalszc/agent-harmony-python/blob/master/pyproject.toml"><img src="https://img.shields.io/badge/python-3.12%2B-important" alt="Python 3.12 or newer"></a>
  <a href="https://github.com/michalszc/agent-harmony-python/actions/workflows/ci.yml"><img src="https://github.com/michalszc/agent-harmony-python/actions/workflows/ci.yml/badge.svg?branch=master" alt="CI on master"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-Apache%202.0-blue.svg" alt="License: Apache 2.0"></a>
  <a href="https://michalszc.github.io/agent-harmony-python/"><img src="https://img.shields.io/badge/docs-online-blue.svg" alt="Docs"></a>
</p>

Agent-Harmony is a Python framework for agent-based modeling. Write agent
state and behavior in Python. The [Agent-Harmony C++20 engine](https://github.com/Tosiekdev/Agent-Harmony)
manages spatial queries and event ordering.

- Place and move agents on bounded or wrapping grids with `Field`. Query
  neighborhoods, count neighbors with a mask, or apply moves in batches.
- Use `Schedule` to run one-time or repeating events with priorities. Separate
  decisions in `step` from updates in `advance` for synchronous simulations.
- Use ordinary Python classes or the optional typed base classes. The package
  includes type information and has no runtime package dependencies.

## Installation

Use CPython 3.12 or newer. Python 3.13 is a good starting point for development.
The examples require version 0.1.0 or later. Once published, install it with

```bash
python -m pip install "agent-harmony>=0.1.0"
```

To try this revision before publication, run the following from the repository
root in a virtual environment with a C++20 compiler available.

```bash
git submodule update --init external/agent-harmony
python -m pip install .
```

## Quick start

A walker starts at the left edge of a four-cell grid and moves right once
per epoch. The model stops after two epochs.

```python
from agent_harmony import Field, Schedule


class Model:
    def __init__(self):
        self.field = Field(4, 1)

    def should_end(self, epoch):
        return epoch >= 2


class Walker:
    def step(self, model):
        x, y = model.field.position(self)
        model.field.move(self, (x + 1, y))


model = Model()
walker = Walker()
model.field.place(walker, (0, 0))
schedule = Schedule(model)
schedule.schedule_repeating(walker, 1)
schedule.execute()
print(model.field.position(walker))  # (2, 0)
```

See the [typed version](documentation/getting-started/quickstart.md) for the
same model using the optional base classes.

## Documentation

- [Online documentation](https://michalszc.github.io/agent-harmony-python/)
- [Getting started](https://michalszc.github.io/agent-harmony-python/getting-started/)
- [API reference](https://michalszc.github.io/agent-harmony-python/reference/)
- [Release notes](https://michalszc.github.io/agent-harmony-python/release-notes/)

## Examples

Run [Game of Life](examples/game_of_life/) with one scheduled agent per
cell. The [comparison guide](scripts/experiments/game_of_life/) explains
how to measure setup, registration, execution time and peak memory against
native C++ models.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) for source installation, development setup,
repository layout, testing, and release procedures.

## License

Licensed under [Apache 2.0](LICENSE). Upstream Agent-Harmony retains its
[MIT license](LICENSE-UPSTREAM). Additional bundled notices are included in
[LICENSE-NANOBIND](LICENSE-NANOBIND) and [NOTICE](NOTICE).
