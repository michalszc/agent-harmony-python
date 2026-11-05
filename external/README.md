# Upstream dependency

`agent-harmony/` is the Git submodule for
[Tosiekdev/Agent-Harmony](https://github.com/Tosiekdev/Agent-Harmony), pinned to
`6aacddb3be7f30490b91715ca7e1267ddfd5c9ca`.

Initialize it with `make submodules`. Do not copy or edit upstream source files
in the parent repository. A deliberate dependency update changes the gitlink,
this record, and `LICENSE-UPSTREAM` if upstream changes its notice.

The CMake integration uses only the core headers. Upstream's experimental SFML
visualization and its nested submodule are outside the Python build.
Source distributions include upstream
headers, sources, CMake input, and license so wheel builds need no Git checkout
or network fetch of C++ dependencies.
