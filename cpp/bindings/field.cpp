#include <nanobind/nanobind.h>
#include <nanobind/stl/optional.h>
#include <nanobind/stl/pair.h>
#include <nanobind/stl/vector.h>

#include <space/Field.hpp>

#include <unordered_map>

namespace nb = nanobind;
using namespace nb::literals;

namespace {

using Point = std::pair<std::size_t, std::size_t>;

agh::Point native_point(Point point) {
    return {point.first, point.second};
}

struct NativeAgent {
    nb::object object;
    std::optional<agh::Point> pos;
};

class Field {
public:
    Field(std::size_t width, std::size_t height, bool toroidal)
        : grid(width, height, toroidal) {}

    std::size_t width() const { return grid.getWidth(); }
    std::size_t height() const { return grid.getHeight(); }
    bool toroidal() const { return grid.isToroidal(); }

    void place(nb::object agent, Point point) {
        if (agent.is_none()) throw nb::type_error("None cannot be placed in a field");
        if (agents.contains(agent.ptr())) throw nb::value_error("Agent is already placed");
        if (!grid.isEmpty(native_point(point))) throw nb::value_error("Cell is occupied");
        auto [entry, inserted] = agents.try_emplace(agent.ptr(), NativeAgent{agent, {}});
        grid.addAgent(entry->second, native_point(point));
    }

    void move(nb::handle agent, Point point) {
        if (!grid.moveAgent(require_agent(agent), native_point(point)))
            throw nb::value_error("Cell is occupied");
    }

    void remove(nb::handle agent) {
        grid.removeAgent(require_agent(agent));
        auto removed = agents.extract(agent.ptr());
    }

    nb::object get(Point point) const {
        const auto& cell = grid.getAgent(native_point(point));
        return cell ? std::get<NativeAgent*>(*cell)->object : nb::none();
    }

    std::optional<Point> position(nb::handle agent) const {
        auto found = agents.find(agent.ptr());
        if (found == agents.end()) return std::nullopt;
        auto point = *found->second.pos;
        return Point{point.x, point.y};
    }

    std::vector<Point> neighborhood(Point point, std::size_t radius, bool moore,
                                    bool include_center) const {
        auto points = grid.getNeighborhood(native_point(point), radius, moore, include_center);
        std::vector<Point> result;
        result.reserve(points.size());
        for (auto p : points) result.emplace_back(p.x, p.y);
        return result;
    }

    nb::list neighbors(Point point, std::size_t radius, bool moore, bool include_center) {
        nb::list result;
        for (const auto& agent : grid.getNeighbors(native_point(point), radius, moore, include_center))
            result.append(std::get<NativeAgent*>(agent)->object);
        return result;
    }

    static int traverse(PyObject* self, visitproc visit, void* arg) {
        Py_VISIT(Py_TYPE(self));
        if (!nb::inst_ready(self)) return 0;
        for (const auto& [key, agent] : nb::inst_ptr<Field>(self)->agents)
            Py_VISIT(agent.object.ptr());
        return 0;
    }

    static int clear(PyObject* self) {
        if (!nb::inst_ready(self)) return 0;
        auto& field = *nb::inst_ptr<Field>(self);
        for (auto& [key, agent] : field.agents) field.grid.removeAgent(agent);
        // Finalizers can run when references are dropped. Empty both structures first.
        decltype(agents) removed;
        removed.swap(field.agents);
        return 0;
    }

private:
    NativeAgent& require_agent(nb::handle agent) {
        auto found = agents.find(agent.ptr());
        if (found == agents.end()) throw nb::key_error("Agent is not placed in this field");
        return found->second;
    }

    std::unordered_map<PyObject*, NativeAgent> agents;
    agh::Field<NativeAgent> grid;
};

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
             "radius"_a = 1, "moore"_a = true, "include_center"_a = false);
}
