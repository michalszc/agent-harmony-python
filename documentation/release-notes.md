# Release notes

## 0.1.0 — Unreleased

- Added a native `Field` for single-agent cells, neighborhood queries, bulk
  snapshots, and atomic batch updates. The field retains the original Python
  agent objects.
- Added a native `Schedule` for individual agents and batch targets. It supports
  one-time and repeating events, priorities, and separate step and advance phases.
- Added structural scheduler protocols and optional base classes with default
  hooks. The Python API and C++ bindings are organized into space and schedule
  sections, with a generated API reference.
- Added a Game of Life example that schedules each cell independently and
  includes five starting boards. Removed the basic usage notebook and its
  validation workflow.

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
