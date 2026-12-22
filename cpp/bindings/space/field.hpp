#pragma once

#include <nanobind/nanobind.h>

#include <space/Field.hpp>

#include <cstddef>
#include <cstdint>
#include <optional>
#include <unordered_map>
#include <utility>
#include <vector>

namespace agent_harmony::bindings {

namespace nb = nanobind;

using Point = std::pair<std::size_t, std::size_t>;

struct NativeAgent {
    nb::object object;
    std::optional<agh::Point> pos;
    std::uint64_t id;
};

class Field {
public:
    Field(std::size_t width, std::size_t height, bool toroidal);

    std::size_t width() const { return grid.getWidth(); }
    std::size_t height() const { return grid.getHeight(); }
    bool toroidal() const { return grid.isToroidal(); }

    void place(nb::object agent, Point point);
    void move(nb::handle agent, Point point);
    void remove(nb::handle agent);
    nb::object get(Point point) const;
    std::optional<Point> position(nb::handle agent) const;
    std::vector<Point> neighborhood(Point point, std::size_t radius, bool moore,
                                    bool include_center) const;
    nb::list neighbors(Point point, std::size_t radius, bool moore, bool include_center);

    nb::object cell_ids() const;
    nb::object neighbor_counts(std::size_t radius, bool moore, bool include_center,
                               nb::handle mask) const;
    std::optional<std::uint64_t> id_of(nb::handle agent) const;
    nb::object agent_by_id(std::uint64_t id);
    void apply_batch(nb::handle place, nb::handle place_at, nb::handle move, nb::handle remove);

    static int traverse(PyObject* self, visitproc visit, void* arg);
    static int clear(PyObject* self);

private:
    using HandleIndex = std::unordered_map<std::uint64_t, NativeAgent*>;
    void build_handle_index();
    HandleIndex& ensure_handle_index() {
        if (!handles) [[unlikely]] build_handle_index();
        return *handles;
    }

    // Avoid requesting power-of-two bucket counts for aligned pointer keys
    // on implementations that use the low hash bits for those counts.
    static std::size_t identity_capacity(std::size_t count) { return count | std::size_t{1}; }

    NativeAgent* at(agh::Point point) const;
    std::uint64_t available_id(std::size_t offset) const;
    NativeAgent& require_agent(nb::handle agent);

    template<class Value>
    nb::object snapshot(Value&& value) const;

    // The map owns records at stable addresses. Both the grid and handles borrow them.
    std::unordered_map<PyObject*, NativeAgent> agents;
    std::optional<HandleIndex> handles;
    agh::Field<NativeAgent> grid;
    std::size_t reserve_threshold;
    std::uint64_t next_id = 1;
};

}  // namespace agent_harmony::bindings
