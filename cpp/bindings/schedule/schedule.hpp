#pragma once

#include "event_store.hpp"

#include <nanobind/nanobind.h>

#include <schedule/Schedule.hpp>

#include <cstddef>
#include <optional>

namespace agent_harmony::bindings {

namespace nb = nanobind;

struct Event;

struct Model {
    explicit Model(nb::object state);

    void beforeStep();
    void afterStep();
    bool shouldEnd(std::size_t epoch);

    nb::object state;
    nb::object before;
    nb::object after;
    nb::object stop;
    Event* retired = nullptr;
};

struct TargetCallbackNames {
    TargetCallbackNames();

    nb::object step;
    nb::object advance;
    nb::object is_active;
#if PY_VERSION_HEX < 0x030D0000
    // A hint selects a lookup strategy, never a cached attribute result.
    mutable bool missing_advance = false;
    mutable bool missing_active = false;
#endif
};

struct Event {
    Event(nb::object target, Model& model, bool repeating, const TargetCallbackNames& names);

    void step(Model& state);
    void advance(Model& state);
    bool isActive();
    void retire();

    nb::object target;
    nb::object step_callback;
    nb::object advance_callback;
    nb::object active_callback;
    // After retirement the event only needs the intrusive list link.
    union {
        Model* model;
        Event* next_retired;
    };
    bool repeating;
};

class Schedule {
public:
    explicit Schedule(nb::object state);
    Schedule(const Schedule&) = delete;
    Schedule& operator=(const Schedule&) = delete;

    std::size_t epoch() const;
    void schedule_once(nb::object target, std::size_t time, std::size_t order);
    void schedule_repeating(nb::object target, std::size_t time, std::size_t order,
                            std::size_t interval);
    void schedule_repeating_many(nb::handle targets, std::size_t time, std::size_t order,
                                 std::size_t interval);
    void step();
    void execute();

    static int traverse(PyObject* self, visitproc visit, void* arg);
    static int clear(PyObject* self);

private:
    void require_open() const;
    void enqueue(nb::object target, std::size_t time, std::size_t order, std::size_t interval);
    void step_batch();

    template<class Action>
    void run(Action&& action);

    void close();

    Model model;
    TargetCallbackNames callback_names;
    // The native queue borrows event pointers. Keep their Python callbacks alive
    // through all phases of the selected batch.
    EventStore<Event> events;
    std::optional<agh::Schedule<Model, Event>> native;
    std::size_t closed_epoch = 0;
    bool running = false;
};

}  // namespace agent_harmony::bindings
