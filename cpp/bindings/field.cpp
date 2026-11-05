#include <nanobind/nanobind.h>
#include <nanobind/stl/optional.h>
#include <nanobind/stl/pair.h>
#include <nanobind/stl/vector.h>

#include <space/Field.hpp>

#include <cstdint>
#include <cstring>
#include <limits>
#include <unordered_map>
#include <unordered_set>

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
    std::uint64_t id;
};

class BatchBuffer {
public:
    BatchBuffer(nb::handle object, int dimensions, Py_ssize_t columns = 0) {
        if (object.is_none()) return;
        if (PyObject_GetBuffer(object.ptr(), &view, PyBUF_FORMAT | PyBUF_C_CONTIGUOUS) < 0)
            throw nb::python_error();
        const char* format = view.format;
        if (format && (*format == '@' || *format == '=')) ++format;
        if (!format || view.itemsize != sizeof(std::uint64_t) ||
            (std::strcmp(format, "Q") != 0 && std::strcmp(format, "L") != 0)) {
            PyBuffer_Release(&view);
            throw nb::type_error("Batch buffers must contain native-endian uint64 values");
        }
        if (view.ndim != dimensions || (columns && view.shape[1] != columns)) {
            PyBuffer_Release(&view);
            throw nb::value_error("Invalid batch buffer shape");
        }
    }

    ~BatchBuffer() { PyBuffer_Release(&view); }
    BatchBuffer(const BatchBuffer&) = delete;
    BatchBuffer& operator=(const BatchBuffer&) = delete;

    std::size_t rows() const { return view.obj ? view.shape[0] : 0; }

    std::uint64_t operator[](std::size_t index) const {
        std::uint64_t value;
        std::memcpy(&value, static_cast<const char*>(view.buf) + index * sizeof(value),
                    sizeof(value));
        return value;
    }

private:
    Py_buffer view{};
};

std::size_t coordinate(std::uint64_t value) {
    if (value > std::numeric_limits<std::size_t>::max())
        throw nb::index_error("Coordinate exceeds native size");
    return static_cast<std::size_t>(value);
}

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
        auto id = available_id(0);
        auto entry = agents.try_emplace(agent.ptr(), NativeAgent{agent, {}, id}).first;
        try {
            handles.emplace(id, &entry->second);
        } catch (...) {
            agents.erase(entry);
            throw;
        }
        grid.addAgent(entry->second, native_point(point));
        ++next_id;
    }

    void move(nb::handle agent, Point point) {
        if (!grid.moveAgent(require_agent(agent), native_point(point)))
            throw nb::value_error("Cell is occupied");
    }

    void remove(nb::handle agent) {
        auto& record = require_agent(agent);
        grid.removeAgent(record);
        handles.erase(record.id);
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

    nb::object cell_ids() const {
        return snapshot([&](agh::Point point) {
            auto* agent = at(point);
            return agent ? agent->id : 0;
        });
    }

    nb::object neighbor_counts(std::size_t radius, bool moore, bool include_center) const {
        return snapshot([&](agh::Point point) {
            std::uint64_t count = 0;
            agh::forEachNeighborhoodPoint(grid, point, radius, moore, include_center,
                [&](agh::Point neighbor) { count += at(neighbor) != nullptr; });
            return count;
        });
    }

    std::optional<std::uint64_t> id_of(nb::handle agent) const {
        auto found = agents.find(agent.ptr());
        if (found == agents.end()) return std::nullopt;
        return found->second.id;
    }

    nb::object agent_by_id(std::uint64_t id) const {
        auto found = handles.find(id);
        return found == handles.end() ? nb::none() : found->second->object;
    }

    void apply_batch(nb::handle place, nb::handle place_at, nb::handle move, nb::handle remove) {
        auto objects = nb::steal<nb::tuple>(PySequence_Tuple(place.ptr()));
        if (!objects.is_valid()) throw nb::python_error();
        BatchBuffer positions(place_at, 2, 2);
        BatchBuffer moves(move, 2, 3);
        BatchBuffer removals(remove, 1);
        if (objects.size() != positions.rows())
            throw nb::value_error("Each placement requires one coordinate row");

        std::vector<NativeAgent*> departing;
        std::vector<std::pair<NativeAgent*, agh::Point>> arriving;
        std::unordered_set<std::uint64_t> changed;
        std::unordered_set<std::size_t> destinations;
        decltype(agents) new_agents;
        decltype(handles) new_handles;

        auto departing_agent = [&](std::uint64_t id) {
            auto found = handles.find(id);
            if (found == handles.end()) throw nb::key_error("Unknown agent handle");
            if (!changed.insert(id).second) throw nb::value_error("Duplicate agent in batch");
            return found->second;
        };
        auto destination = [&](std::uint64_t x, std::uint64_t y) {
            auto point = agh::checkedPosition({coordinate(x), coordinate(y)}, width(), height(),
                                              toroidal());
            if (!destinations.insert(point.y * width() + point.x).second)
                throw nb::value_error("Duplicate destination in batch");
            return point;
        };

        for (std::size_t i = 0; i < removals.rows(); ++i)
            departing.push_back(departing_agent(removals[i]));
        for (std::size_t i = 0; i < moves.rows(); ++i)
            arriving.emplace_back(departing_agent(moves[3 * i]),
                                  destination(moves[3 * i + 1], moves[3 * i + 2]));
        for (std::size_t i = 0; i < objects.size(); ++i) {
            auto object = nb::borrow<nb::object>(objects[i]);
            if (object.is_none()) throw nb::type_error("None cannot be placed in a field");
            if (agents.contains(object.ptr()) || new_agents.contains(object.ptr()))
                throw nb::value_error("Agent is already placed or appears twice in the batch");
            auto id = available_id(i);
            auto entry = new_agents.try_emplace(object.ptr(), NativeAgent{object, {}, id}).first;
            new_handles.emplace(id, &entry->second);
            arriving.emplace_back(&entry->second, destination(positions[2 * i], positions[2 * i + 1]));
        }
        for (auto [agent, point] : arriving) {
            auto* occupant = at(point);
            if (occupant && !changed.contains(occupant->id))
                throw nb::value_error("Cell is occupied");
        }

        // Reserve and construct everything before changing grid membership.
        std::vector<decltype(agents)::node_type> removed;
        removed.reserve(departing.size());
        agents.reserve(agents.size() + new_agents.size());
        handles.reserve(handles.size() + new_handles.size());
        for (auto* agent : departing) {
            grid.removeAgent(*agent);
            handles.erase(agent->id);
            removed.push_back(agents.extract(agent->object.ptr()));
        }
        for (auto [agent, point] : arriving) grid.removeAgent(*agent);
        agents.merge(new_agents);
        handles.merge(new_handles);
        next_id += objects.size();
        for (auto [agent, point] : arriving) grid.addAgent(*agent, point);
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
        field.handles.clear();
        removed.swap(field.agents);
        return 0;
    }

private:
    NativeAgent* at(agh::Point point) const {
        const auto& cell = grid.getAgent(point);
        return cell ? std::get<NativeAgent*>(*cell) : nullptr;
    }

    std::uint64_t available_id(std::size_t offset) const {
        if (!next_id || offset > std::numeric_limits<std::uint64_t>::max() - next_id)
            throw std::overflow_error("Field agent handles exhausted");
        return next_id + offset;
    }

    template<class Value>
    nb::object snapshot(Value&& value) const {
        constexpr auto max_cells = PY_SSIZE_T_MAX / sizeof(std::uint64_t);
        if (width() > max_cells / height()) throw std::overflow_error("Field snapshot is too large");
        auto bytes = nb::steal<nb::bytes>(PyBytes_FromStringAndSize(
            nullptr, static_cast<Py_ssize_t>(width() * height() * sizeof(std::uint64_t))));
        if (!bytes.is_valid()) throw nb::python_error();
        auto* data = PyBytes_AS_STRING(bytes.ptr());
        for (std::size_t y = 0; y < height(); ++y) {
            for (std::size_t x = 0; x < width(); ++x) {
                std::uint64_t cell = value(agh::Point{x, y});
                std::memcpy(data, &cell, sizeof(cell));
                data += sizeof(cell);
            }
        }
        return nb::memoryview(bytes).attr("cast")("Q", nb::make_tuple(height(), width()));
    }

    NativeAgent& require_agent(nb::handle agent) {
        auto found = agents.find(agent.ptr());
        if (found == agents.end()) throw nb::key_error("Agent is not placed in this field");
        return found->second;
    }

    std::unordered_map<PyObject*, NativeAgent> agents;
    std::unordered_map<std::uint64_t, NativeAgent*> handles;
    agh::Field<NativeAgent> grid;
    std::uint64_t next_id = 1;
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
             "radius"_a = 1, "moore"_a = true, "include_center"_a = false)
        .def("cell_ids", &Field::cell_ids)
        .def("neighbor_counts", &Field::neighbor_counts, nb::kw_only(),
             "radius"_a = 1, "moore"_a = true, "include_center"_a = false)
        .def("id_of", &Field::id_of, "agent"_a)
        .def("agent_by_id", &Field::agent_by_id, "handle"_a)
        .def("apply_batch", &Field::apply_batch, nb::kw_only(), "place"_a = nb::tuple(),
             "place_at"_a.none() = nb::none(), "move"_a.none() = nb::none(),
             "remove"_a.none() = nb::none());
}
