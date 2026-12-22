#include <nanobind/nanobind.h>

void bind_field(nanobind::module_& module);
void bind_schedule(nanobind::module_& module);

NB_MODULE(_core, module) {
    module.doc() = "Native bindings for Agent-Harmony.";
    module.attr("__version__") = AGENT_HARMONY_VERSION;
    bind_field(module);
    bind_schedule(module);
}
