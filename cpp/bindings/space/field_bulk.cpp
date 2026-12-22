#include "field.hpp"

#include <algorithm>
#include <cstring>
#include <limits>
#include <unordered_set>

namespace agent_harmony::bindings {

namespace {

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

class MaskBuffer {
public:
    MaskBuffer(nb::handle object, std::size_t width, std::size_t height) {
        if (object.is_none()) return;
        if (PyObject_GetBuffer(object.ptr(), &view, PyBUF_FORMAT | PyBUF_C_CONTIGUOUS) < 0)
            throw nb::python_error();
        const char* format = view.format;
        if (format && *format && std::strchr("@=<>!", *format)) ++format;
        if (!format || view.itemsize != 1 || std::strcmp(format, "B") != 0) {
            PyBuffer_Release(&view);
            throw nb::type_error("Neighbor mask must contain unsigned-byte values");
        }
        if (view.ndim != 2 || static_cast<std::size_t>(view.shape[0]) != height ||
            static_cast<std::size_t>(view.shape[1]) != width) {
            PyBuffer_Release(&view);
            throw nb::value_error("Neighbor mask shape must be (height, width)");
        }
    }

    ~MaskBuffer() { PyBuffer_Release(&view); }
    MaskBuffer(const MaskBuffer&) = delete;
    MaskBuffer& operator=(const MaskBuffer&) = delete;

    const unsigned char* data() const { return static_cast<const unsigned char*>(view.buf); }

private:
    Py_buffer view{};
};

std::size_t coordinate(std::uint64_t value) {
    if (value > std::numeric_limits<std::size_t>::max())
        throw nb::index_error("Coordinate exceeds native size");
    return static_cast<std::size_t>(value);
}

}  // namespace

template<class Value>
nb::object Field::snapshot(Value&& value) const {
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

nb::object Field::cell_ids() const {
    return snapshot([&](agh::Point point) {
        auto* agent = at(point);
        return agent ? agent->id : 0;
    });
}

nb::object Field::neighbor_counts(std::size_t radius, bool moore, bool include_center,
                                  nb::handle mask) const {
    const auto field_width = width();
    const auto field_height = height();
    const MaskBuffer selection(mask, field_width, field_height);
    const auto* selected = selection.data();
    if (radius == 1 && field_width >= 3 && field_height >= 3) {
        const bool wraps = toroidal();
        using Row = std::vector<unsigned char>;
        Row above(field_width + 2), center(field_width + 2), below(field_width + 2);
        auto load_row = [&](Row& row, std::size_t y) {
            if (y == field_height) {
                if (!wraps) {
                    std::fill(row.begin(), row.end(), 0);
                    return;
                }
                y = 0;
            }
            const auto* mask_row = selected ? selected + y * field_width : nullptr;
            for (std::size_t x = 0; x < field_width; ++x)
                row[x + 1] = (!mask_row || mask_row[x]) && at({x, y}) != nullptr;
            row.front() = wraps ? row[field_width] : 0;
            row.back() = wraps ? row[1] : 0;
        };
        load_row(above, wraps ? field_height - 1 : field_height);
        load_row(center, 0);
        return snapshot([&](agh::Point point) {
            if (point.x == 0) {
                if (point.y != 0) {
                    above.swap(center);
                    center.swap(below);
                }
                load_row(below, point.y + 1);
            }
            const auto x = point.x + 1;
            std::uint64_t count = above[x] + below[x] + center[x - 1] + center[x + 1];
            if (moore) count += above[x - 1] + above[x + 1] + below[x - 1] + below[x + 1];
            if (include_center) count += center[x];
            return count;
        });
    }
    return snapshot([&](agh::Point point) {
        std::uint64_t count = 0;
        agh::forEachNeighborhoodPoint(grid, point, radius, moore, include_center,
            [&](agh::Point neighbor) {
                if (!selected || selected[neighbor.y * field_width + neighbor.x])
                    count += at(neighbor) != nullptr;
            });
        return count;
    });
}

void Field::apply_batch(nb::handle place, nb::handle place_at, nb::handle move, nb::handle remove) {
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
    // Sequence and buffer conversion can run Python and activate the index.
    // Only moves and removals require looking up existing handles.
    if (removals.rows() || moves.rows()) ensure_handle_index();
    std::optional<HandleIndex> new_handles;
    if (objects.size()) {
        const auto count = std::min(objects.size(), width() * height());
        new_agents.reserve(identity_capacity(count));
        if (handles) new_handles.emplace().reserve(count);
    }

    auto departing_agent = [&](std::uint64_t id) {
        auto found = handles->find(id);
        if (found == handles->end()) throw nb::key_error("Unknown agent handle");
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
        if (new_handles) new_handles->emplace(id, &entry->second);
        arriving.emplace_back(&entry->second, destination(positions[2 * i], positions[2 * i + 1]));
    }
    for (auto [agent, point] : arriving) {
        auto* occupant = at(point);
        if (occupant && !changed.contains(occupant->id))
            throw nb::value_error("Cell is occupied");
    }

    // Validate and reserve before changing membership. Keep removed objects alive
    // until both indexes and the grid agree, since decref can run Python finalizers.
    std::vector<decltype(agents)::node_type> removed;
    removed.reserve(departing.size());
    // Both maps use the default maximum load factor of one. Avoid shrinking
    // previously reserved capacity on a small batch or a move-only update.
    const auto population = agents.size() - departing.size() + new_agents.size();
    // An empty map can report a single placeholder bucket.
    if (!new_agents.empty() && population >= agents.bucket_count())
        agents.reserve(identity_capacity(population));
    if (new_handles && population >= handles->bucket_count()) handles->reserve(population);
    for (auto* agent : departing) {
        grid.removeAgent(*agent);
        handles->erase(agent->id);
        removed.push_back(agents.extract(agent->object.ptr()));
    }
    for (auto [agent, point] : arriving) grid.removeAgent(*agent);
    agents.merge(new_agents);
    if (new_handles) handles->merge(*new_handles);
    next_id += objects.size();
    for (auto [agent, point] : arriving) grid.addAgent(*agent, point);
}

}  // namespace agent_harmony::bindings
