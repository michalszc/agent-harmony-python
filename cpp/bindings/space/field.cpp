#include "field.hpp"

#include <algorithm>
#include <limits>

namespace agent_harmony::bindings {

namespace {

agh::Point native_point(Point point) {
    return {point.first, point.second};
}

}  // namespace

Field::Field(std::size_t width, std::size_t height, bool toroidal)
    : grid(width, height, toroidal),
      // The grid has already validated the area. Wait for 25% occupancy
      // before reserving for the full grid on the next scalar placement.
      reserve_threshold(std::max<std::size_t>(1024, 1 + (width * height - 1) / 4)) {}

void Field::place(nb::object agent, Point point) {
    if (agent.is_none()) throw nb::type_error("None cannot be placed in a field");
    if (agents.contains(agent.ptr())) throw nb::value_error("Agent is already placed");
    if (!grid.isEmpty(native_point(point))) throw nb::value_error("Cell is occupied");
    auto id = available_id(0);
    if (agents.size() >= reserve_threshold) [[unlikely]] {
        const auto capacity = width() * height();
        if (agents.bucket_count() < capacity) agents.reserve(identity_capacity(capacity));
        reserve_threshold = std::numeric_limits<std::size_t>::max();
    }
    auto entry = agents.try_emplace(agent.ptr(), NativeAgent{agent, {}, id}).first;
    try {
        if (handles) handles->emplace(id, &entry->second);
    } catch (...) {
        agents.erase(entry);
        throw;
    }
    grid.addAgent(entry->second, native_point(point));
    ++next_id;
}

void Field::move(nb::handle agent, Point point) {
    if (!grid.moveAgent(require_agent(agent), native_point(point)))
        throw nb::value_error("Cell is occupied");
}

void Field::remove(nb::handle agent) {
    auto& record = require_agent(agent);
    grid.removeAgent(record);
    if (handles) handles->erase(record.id);
    auto removed = agents.extract(agent.ptr());
}

nb::object Field::get(Point point) const {
    const auto& cell = grid.getAgent(native_point(point));
    return cell ? std::get<NativeAgent*>(*cell)->object : nb::none();
}

std::optional<Point> Field::position(nb::handle agent) const {
    auto found = agents.find(agent.ptr());
    if (found == agents.end()) return std::nullopt;
    auto point = *found->second.pos;
    return Point{point.x, point.y};
}

std::vector<Point> Field::neighborhood(Point point, std::size_t radius, bool moore,
                                       bool include_center) const {
    auto points = grid.getNeighborhood(native_point(point), radius, moore, include_center);
    std::vector<Point> result;
    result.reserve(points.size());
    for (auto p : points) result.emplace_back(p.x, p.y);
    return result;
}

nb::list Field::neighbors(Point point, std::size_t radius, bool moore, bool include_center) {
    nb::list result;
    agh::forEachNeighborhoodPoint(grid, native_point(point), radius, moore, include_center,
        [&](agh::Point neighbor) {
            if (auto* agent = at(neighbor)) result.append(agent->object);
        });
    return result;
}

std::optional<std::uint64_t> Field::id_of(nb::handle agent) const {
    auto found = agents.find(agent.ptr());
    if (found == agents.end()) return std::nullopt;
    return found->second.id;
}

void Field::build_handle_index() {
    // Publish only a complete index, even if an allocation fails.
    HandleIndex index;
    index.reserve(agents.size());
    if (next_id - 1 == agents.size()) {
        // With no retired IDs, insert in ID order to keep sequential lookups
        // local. Never allocate scratch space based on historical population.
        std::vector<NativeAgent*> ordered(agents.size());
        for (auto& [key, record] : agents) ordered[record.id - 1] = &record;
        for (auto* record : ordered) index.emplace(record->id, record);
    } else {
        for (auto& [key, record] : agents) index.emplace(record.id, &record);
    }
    handles.emplace(std::move(index));
}

nb::object Field::agent_by_id(std::uint64_t id) {
    auto& index = ensure_handle_index();
    auto found = index.find(id);
    return found == index.end() ? nb::none() : found->second->object;
}

int Field::traverse(PyObject* self, visitproc visit, void* arg) {
    Py_VISIT(Py_TYPE(self));
    if (!nb::inst_ready(self)) return 0;
    for (const auto& [key, agent] : nb::inst_ptr<Field>(self)->agents)
        Py_VISIT(agent.object.ptr());
    return 0;
}

int Field::clear(PyObject* self) {
    if (!nb::inst_ready(self)) return 0;
    auto& field = *nb::inst_ptr<Field>(self);
    for (auto& [key, agent] : field.agents) field.grid.removeAgent(agent);
    // Finalizers can run when references are dropped. Empty both structures first.
    decltype(agents) removed;
    field.handles.reset();
    removed.swap(field.agents);
    return 0;
}

NativeAgent* Field::at(agh::Point point) const {
    const auto& cell = grid.getAgent(point);
    return cell ? std::get<NativeAgent*>(*cell) : nullptr;
}

std::uint64_t Field::available_id(std::size_t offset) const {
    if (!next_id || offset > std::numeric_limits<std::uint64_t>::max() - next_id)
        throw std::overflow_error("Field agent handles exhausted");
    return next_id + offset;
}

NativeAgent& Field::require_agent(nb::handle agent) {
    auto found = agents.find(agent.ptr());
    if (found == agents.end()) throw nb::key_error("Agent is not placed in this field");
    return found->second;
}

}  // namespace agent_harmony::bindings
