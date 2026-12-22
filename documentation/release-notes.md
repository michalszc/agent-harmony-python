# Release notes

## 0.1.0 — Unreleased

### Added

- Use `Field` to place Python objects on bounded or toroidal grids with one
  agent per cell. Query neighborhoods, count neighbors with a mask, take
  snapshots of cell handles and apply batches of changes atomically.
- Register one-time and repeating events with `Schedule`, individually or in
  groups. Priorities order events within an epoch. Separate `step` and
  `advance` phases let agents compute decisions before applying updates.
- Implement the scheduler protocols with ordinary Python classes or inherit
  the optional base classes for default hooks. Both APIs include type stubs
  and generated reference documentation.
- Run Game of Life with one scheduled agent per cell on five bundled boards.
- Measure scheduler, callback, field and Game of Life performance with
  six benchmark scripts included in the source distribution.

### Performance

- The C++ scheduler groups large queues with repeated event times into a
  sorted backlog while preserving time, priority and insertion order.
- The bindings pool events in blocks and allocate slot storage separately
  from bookkeeping. Bound Python methods use direct calls with their
  captured receiver. Each supplied callback still runs for each event.
- On CPython 3.12, registration can skip repeated exceptions for absent
  optional hooks on simple slotted classes.
- Field placement adjusts capacity as occupancy grows. The reverse handle
  index is built on the first reverse lookup or move/removal batch, which
  takes linear time and memory in the live population.
- Game of Life uses specialized radius-one neighbor counts, flat indexing
  and a list comprehension to construct the live-cell mask.

### Changed

- The Python package and native bindings now group spatial and scheduling
  functionality into separate modules. Import `Field` and `Schedule` from
  `agent_harmony` or their respective `space` and `schedule` packages.
- The package is classified as Alpha and retains Python 3.12 as its minimum.

### Removed

- Game of Life replaces the basic usage script and notebook. The notebook
  validation workflow and its helper script have been removed.

## 0.0.0 — 2026-10-25

- Established `agent-harmony` packaging and the typed `agent_harmony` import.
- Added a metadata-only nanobind extension, CMake/scikit-build-core build, and a
  pinned Agent-Harmony Git submodule with Apache, MIT, and nanobind notices.
- Added wheel/sdist archive checks, clean wheel installation, and source-archive
  rebuilding without C++ dependency downloads.
- Retained the existing CI/CD, documentation, notebook, release, and stale
  workflows; extended wheel jobs to test the full suite on Python 3.12–3.14
  across Linux x86_64, both macOS architectures, and Windows x86_64/ARM64.
- Added package examples, developer guidance, and a consistent Make interface.
- No simulation functionality is implemented in this milestone.
