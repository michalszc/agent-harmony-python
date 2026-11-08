#include "schedule.hpp"

namespace nb = nanobind;
using namespace nb::literals;
using agent_harmony::bindings::Schedule;

namespace {

PyType_Slot schedule_slots[] = {
    {Py_tp_traverse, reinterpret_cast<void*>(Schedule::traverse)},
    {Py_tp_clear, reinterpret_cast<void*>(Schedule::clear)},
    {0, nullptr}
};

}  // namespace

void bind_schedule(nb::module_& module) {
    nb::class_<Schedule>(module, "Schedule", nb::is_generic(), nb::is_final(),
                         nb::type_slots(schedule_slots))
        .def(nb::init<nb::object>(), "model"_a)
        .def_prop_ro("epoch", &Schedule::epoch)
        .def("schedule_once", &Schedule::schedule_once, "target"_a, "time"_a,
             nb::kw_only(), "order"_a = 0)
        .def("schedule_repeating", &Schedule::schedule_repeating, "target"_a, "time"_a,
             nb::kw_only(), "order"_a = 0, "interval"_a = 1)
        .def("schedule_repeating_many", &Schedule::schedule_repeating_many, "targets"_a, "time"_a,
             nb::kw_only(), "order"_a = 0, "interval"_a = 1)
        .def("step", &Schedule::step)
        .def("execute", &Schedule::execute);
}
