#include "field.hpp"

#include <nanobind/stl/optional.h>
#include <nanobind/stl/pair.h>
#include <nanobind/stl/vector.h>

namespace nb = nanobind;
using namespace nb::literals;
using agent_harmony::bindings::Field;

namespace {

PyType_Slot field_slots[] = {
    {Py_tp_traverse, reinterpret_cast<void*>(Field::traverse)},
    {Py_tp_clear, reinterpret_cast<void*>(Field::clear)},
    {0, nullptr}
};

}  // namespace

void bind_field(nb::module_& module) {
    nb::class_<Field>(module, "Field", nb::is_generic(), nb::is_final(),
                      nb::type_slots(field_slots))
        .def(nb::init<std::size_t, std::size_t, bool>(), "width"_a, "height"_a,
             nb::kw_only(), "toroidal"_a = false)
        .def_prop_ro("width", &Field::width)
        .def_prop_ro("height", &Field::height)
        .def_prop_ro("toroidal", &Field::toroidal)
        .def("place", &Field::place, "agent"_a, "point"_a)
        .def("move", &Field::move, "agent"_a, "point"_a)
        .def("remove", &Field::remove, "agent"_a)
        .def("get", &Field::get, "point"_a)
        .def("position", &Field::position, "agent"_a)
        .def("neighborhood", &Field::neighborhood, "point"_a, nb::kw_only(),
             "radius"_a = 1, "moore"_a = true, "include_center"_a = false)
        .def("neighbors", &Field::neighbors, "point"_a, nb::kw_only(),
             "radius"_a = 1, "moore"_a = true, "include_center"_a = false)
        .def("cell_ids", &Field::cell_ids)
        .def("neighbor_counts", &Field::neighbor_counts, nb::kw_only(),
             "radius"_a = 1, "moore"_a = true, "include_center"_a = false,
             "mask"_a.none() = nb::none())
        .def("id_of", &Field::id_of, "agent"_a)
        .def("agent_by_id", &Field::agent_by_id, "handle"_a)
        .def("apply_batch", &Field::apply_batch, nb::kw_only(), "place"_a = nb::tuple(),
             "place_at"_a.none() = nb::none(), "move"_a.none() = nb::none(),
             "remove"_a.none() = nb::none());
}
