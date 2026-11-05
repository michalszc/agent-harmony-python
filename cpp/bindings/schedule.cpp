#include <nanobind/nanobind.h>

#include <schedule/Schedule.hpp>

#include <memory>
#include <optional>
#include <unordered_map>
#include <utility>

namespace nb = nanobind;
using namespace nb::literals;

namespace {

nb::object callback(nb::handle owner, const char* name, bool required = false) {
    auto method = nb::steal<nb::object>(PyObject_GetAttrString(owner.ptr(), name));
    if (!method.is_valid()) {
        if (required || !PyErr_ExceptionMatches(PyExc_AttributeError))
            throw nb::python_error();
        PyErr_Clear();
        return {};
    }
    if (!PyCallable_Check(method.ptr()))
        throw nb::type_error("Schedule hooks and target methods must be callable");
    return method;
}

bool truth(nb::handle value) {
    int result = PyObject_IsTrue(value.ptr());
    if (result < 0) throw nb::python_error();
    return result != 0;
}

struct Event;

struct Model {
    explicit Model(nb::object state)
        : state(std::move(state)), before(callback(this->state, "before_step")),
          after(callback(this->state, "after_step")),
          stop(callback(this->state, "should_end", true)) {}

    void beforeStep() { if (before.is_valid()) before(); }
    void afterStep() { if (after.is_valid()) after(); }
    bool shouldEnd(std::size_t epoch) { return truth(stop(epoch)); }

    nb::object state;
    nb::object before;
    nb::object after;
    nb::object stop;
    Event* retired = nullptr;
};

struct Event {
    Event(nb::object target, Model& model, bool repeating)
        : target(std::move(target)), step_callback(callback(this->target, "step", true)),
          advance_callback(callback(this->target, "advance")),
          active_callback(repeating ? callback(this->target, "is_active") : nb::object{}),
          model(model), repeating(repeating) {}

    void step(Model& state) {
        step_callback(state.state);
        if (!repeating) retire();
    }

    void advance(Model& state) {
        if (advance_callback.is_valid()) advance_callback(state.state);
    }

    bool isActive() {
        if (!active_callback.is_valid() || truth(active_callback())) return true;
        retire();
        return false;
    }

    void retire() {
        next_retired = model.retired;
        model.retired = this;
    }

    nb::object target;
    nb::object step_callback;
    nb::object advance_callback;
    nb::object active_callback;
    Model& model;
    bool repeating;
    Event* next_retired = nullptr;
};

class Schedule {
public:
    explicit Schedule(nb::object state) : model(std::move(state)), native(std::in_place, model) {}
    Schedule(const Schedule&) = delete;
    Schedule& operator=(const Schedule&) = delete;

    std::size_t epoch() const { return native ? native->getEpochs() : closed_epoch; }

    void schedule_once(nb::object target, std::size_t time, std::size_t order) {
        enqueue(std::move(target), time, order, 0);
    }

    void schedule_repeating(nb::object target, std::size_t time, std::size_t order,
                            std::size_t interval) {
        if (!interval) throw nb::value_error("Repeating events require a positive interval");
        enqueue(std::move(target), time, order, interval);
    }

    void step() { run([&] { step_batch(); }); }
    void execute() { run([&] { while (native->isActive()) step_batch(); }); }

    static int traverse(PyObject* self, visitproc visit, void* arg) {
        Py_VISIT(Py_TYPE(self));
        if (!nb::inst_ready(self)) return 0;
        auto& schedule = *nb::inst_ptr<Schedule>(self);
        Py_VISIT(schedule.model.state.ptr());
        Py_VISIT(schedule.model.before.ptr());
        Py_VISIT(schedule.model.after.ptr());
        Py_VISIT(schedule.model.stop.ptr());
        for (const auto& [key, event] : schedule.events) {
            Py_VISIT(event->target.ptr());
            Py_VISIT(event->step_callback.ptr());
            Py_VISIT(event->advance_callback.ptr());
            Py_VISIT(event->active_callback.ptr());
        }
        return 0;
    }

    static int clear(PyObject* self) {
        if (nb::inst_ready(self)) nb::inst_ptr<Schedule>(self)->close();
        return 0;
    }

private:
    void require_open() const {
        if (!native) throw std::runtime_error("Schedule is closed");
    }

    void enqueue(nb::object target, std::size_t time, std::size_t order, std::size_t interval) {
        require_open();
        auto event = std::make_unique<Event>(std::move(target), model, interval != 0);
        require_open();
        auto* key = event.get();
        events.emplace(key, std::move(event));
        try {
            if (interval) native->scheduleRepeating(*key, time, order, interval);
            else native->scheduleOnce(*key, time, order);
        } catch (...) {
            auto removed = events.extract(key);
            throw;
        }
    }

    void step_batch() {
        native->step();
        // The native batch no longer holds these pointers. Extract before decref,
        // so a target finalizer can safely register another event.
        while (auto* event = model.retired) {
            model.retired = event->next_retired;
            auto removed = events.extract(event);
        }
    }

    template<class Action>
    void run(Action&& action) {
        require_open();
        if (running) throw std::runtime_error("Schedule is already running");
        running = true;
        try {
            action();
            running = false;
        } catch (...) {
            close();
            running = false;
            throw;
        }
    }

    void close() {
        if (!native) return;
        closed_epoch = native->getEpochs();
        native.reset();
        model.retired = nullptr;
        auto removed_model = std::move(model);
        decltype(events) removed_events;
        removed_events.swap(events);
    }

    Model model;
    std::unordered_map<Event*, std::unique_ptr<Event>> events;
    std::optional<agh::Schedule<Model, Event>> native;
    std::size_t closed_epoch = 0;
    bool running = false;
};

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
        .def("step", &Schedule::step)
        .def("execute", &Schedule::execute);
}
