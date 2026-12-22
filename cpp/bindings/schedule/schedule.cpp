#include "schedule.hpp"

#include <utility>

namespace agent_harmony::bindings {

namespace {

nb::object checked_callback(nb::object method, bool required) {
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

nb::object callback(nb::handle owner, const char* name, bool required = false) {
    return checked_callback(
        nb::steal<nb::object>(PyObject_GetAttrString(owner.ptr(), name)), required);
}

nb::object callback_name(const char* name) {
    auto key = nb::steal<nb::object>(PyUnicode_InternFromString(name));
    if (!key.is_valid()) throw nb::python_error();
    return key;
}

nb::object callback(nb::handle owner, const char* name, nb::handle key, bool required = false) {
    auto* type = Py_TYPE(owner.ptr());
    // Preserve the original lookup for custom and legacy attribute handlers.
    if (type->tp_getattro != PyObject_GenericGetAttr || type->tp_getattr)
        return callback(owner, name, required);
#if PY_VERSION_HEX >= 0x030D0000
    if (!required) {
        PyObject* method = nullptr;
        const int found = PyObject_GetOptionalAttr(owner.ptr(), key.ptr(), &method);
        if (found == 0) return {};
        if (found < 0) throw nb::python_error();
        return checked_callback(nb::steal<nb::object>(method), true);
    }
#endif
    return checked_callback(nb::steal<nb::object>(PyObject_GetAttr(owner.ptr(), key.ptr())), required);
}

#if PY_VERSION_HEX < 0x030D0000
// 3.12 raises and clears AttributeError for every missing optional hook.
// Only scan small, dictionary-free targets. Check all bases on every use,
// without calling user-defined equality, getters or descriptors.
bool absent_on_simple_target(PyTypeObject* type, PyObject* key) {
    // Bound the extra work for complex types. The caps cover a slotted
    // target with one simple base and object, including its slot descriptors.
    if (type->tp_dictoffset || (type->tp_flags & Py_TPFLAGS_MANAGED_DICT) ||
        type->tp_getattro != PyObject_GenericGetAttr || type->tp_getattr ||
        !type->tp_mro || PyTuple_GET_SIZE(type->tp_mro) > 3)
        return false;
    for (Py_ssize_t i = 0; i < PyTuple_GET_SIZE(type->tp_mro); ++i) {
        auto* base = reinterpret_cast<PyTypeObject*>(PyTuple_GET_ITEM(type->tp_mro, i));
        if (base == &PyBaseObject_Type) continue;
        auto* dict = PyType_GetDict(base);
        if (!dict || !PyDict_CheckExact(dict) || PyDict_Size(dict) > 12) return false;
        Py_ssize_t pos = 0;
        PyObject* name;
        while (PyDict_Next(dict, &pos, &name, nullptr)) {
            if (!PyUnicode_CheckExact(name) || name == key ||
                (PyUnicode_GET_LENGTH(name) == PyUnicode_GET_LENGTH(key) &&
                 PyUnicode_Compare(name, key) == 0))
                return false;
        }
    }
    return true;
}

nb::object optional_callback(nb::handle owner, const char* name, nb::handle key,
                             bool& missing) {
    if (missing && absent_on_simple_target(Py_TYPE(owner.ptr()), key.ptr())) return {};
    auto method = callback(owner, name, key);
    missing = !method.is_valid();
    return method;
}
#endif

nb::object checked_result(PyObject* result) {
    if (!result) throw nb::python_error();
    return nb::steal<nb::object>(result);
}

nb::object call_target(nb::handle method, nb::handle state = {}) {
    auto* callback = method.ptr();
    // Keep the captured method alive. Its receiver may differ from the target.
    if (PyMethod_Check(callback) && PyFunction_Check(PyMethod_GET_FUNCTION(callback))) {
        PyObject* args[] = {nullptr, PyMethod_GET_SELF(callback), state.ptr()};
        return checked_result(PyObject_Vectorcall(
            PyMethod_GET_FUNCTION(callback), args + 1,
            PY_VECTORCALL_ARGUMENTS_OFFSET | (state.is_valid() ? 2 : 1), nullptr));
    }
    if (!state.is_valid()) return checked_result(PyObject_CallNoArgs(callback));
    PyObject* args[] = {nullptr, state.ptr()};
    return checked_result(PyObject_Vectorcall(callback, args + 1,
                                             PY_VECTORCALL_ARGUMENTS_OFFSET | 1, nullptr));
}

bool truth(nb::handle value) {
    int result = PyObject_IsTrue(value.ptr());
    if (result < 0) throw nb::python_error();
    return result != 0;
}

}  // namespace

Model::Model(nb::object state)
    : state(std::move(state)), before(callback(this->state, "before_step")),
      after(callback(this->state, "after_step")),
      stop(callback(this->state, "should_end", true)) {}

void Model::beforeStep() { if (before.is_valid()) before(); }

void Model::afterStep() { if (after.is_valid()) after(); }

bool Model::shouldEnd(std::size_t epoch) { return truth(stop(epoch)); }

TargetCallbackNames::TargetCallbackNames()
    : step(callback_name("step")), advance(callback_name("advance")),
      is_active(callback_name("is_active")) {}

Event::Event(nb::object target, Model& model, bool repeating, const TargetCallbackNames& names)
    : target(std::move(target)), step_callback(callback(this->target, "step", names.step, true)),
#if PY_VERSION_HEX < 0x030D0000
      advance_callback(optional_callback(this->target, "advance", names.advance,
                                         names.missing_advance)),
      active_callback(repeating ? optional_callback(this->target, "is_active", names.is_active,
                                                     names.missing_active) : nb::object{}),
#else
      advance_callback(callback(this->target, "advance", names.advance)),
      active_callback(repeating ? callback(this->target, "is_active", names.is_active) : nb::object{}),
#endif
      model(&model), repeating(repeating) {}

void Event::step(Model& state) {
    call_target(step_callback, state.state);
    if (!repeating) retire();
}

void Event::advance(Model& state) {
    if (advance_callback.is_valid()) call_target(advance_callback, state.state);
}

bool Event::isActive() {
    if (!active_callback.is_valid()) return true;
    if (truth(call_target(active_callback))) return true;
    retire();
    return false;
}

void Event::retire() {
    auto* state = model;
    next_retired = state->retired;
    state->retired = this;
}

Schedule::Schedule(nb::object state)
    : model(std::move(state)), native(std::in_place, model) {}

std::size_t Schedule::epoch() const { return native ? native->getEpochs() : closed_epoch; }

void Schedule::schedule_once(nb::object target, std::size_t time, std::size_t order) {
    enqueue(std::move(target), time, order, 0);
}

void Schedule::schedule_repeating(nb::object target, std::size_t time, std::size_t order,
                                  std::size_t interval) {
    if (!interval) throw nb::value_error("Repeating events require a positive interval");
    enqueue(std::move(target), time, order, interval);
}

void Schedule::schedule_repeating_many(nb::handle targets, std::size_t time, std::size_t order,
                                       std::size_t interval) {
    if (!interval) throw nb::value_error("Repeating events require a positive interval");
    require_open();
    auto iterator = nb::iter(targets);
    while (auto* target = PyIter_Next(iterator.ptr())) {
        enqueue(nb::steal<nb::object>(target), time, order, interval);
    }
    if (PyErr_Occurred()) throw nb::python_error();
}

int Schedule::traverse(PyObject* self, visitproc visit, void* arg) {
    Py_VISIT(Py_TYPE(self));
    if (!nb::inst_ready(self)) return 0;
    auto& schedule = *nb::inst_ptr<Schedule>(self);
    Py_VISIT(schedule.model.state.ptr());
    Py_VISIT(schedule.model.before.ptr());
    Py_VISIT(schedule.model.after.ptr());
    Py_VISIT(schedule.model.stop.ptr());
    return schedule.events.traverse([&](const Event& event) -> int {
        Py_VISIT(event.target.ptr());
        Py_VISIT(event.step_callback.ptr());
        Py_VISIT(event.advance_callback.ptr());
        Py_VISIT(event.active_callback.ptr());
        return 0;
    });
}

int Schedule::clear(PyObject* self) {
    if (nb::inst_ready(self)) nb::inst_ptr<Schedule>(self)->close();
    return 0;
}

void Schedule::require_open() const {
    if (!native) throw std::runtime_error("Schedule is closed");
}

void Schedule::enqueue(nb::object target, std::size_t time, std::size_t order, std::size_t interval) {
    require_open();
    // Attribute lookup can reenter or close the schedule. Resolve on the stack.
    Event pending(std::move(target), model, interval != 0, callback_names);
    require_open();
    auto& event = events.insert(std::move(pending));
    try {
        if (interval) native->scheduleRepeating(event, time, order, interval);
        else native->scheduleOnce(event, time, order);
    } catch (...) {
        events.release(event);
        throw;
    }
}

void Schedule::step_batch() {
    // Upstream selects the batch and runs its step, advance, and repeat phases.
    native->step();
    // The native batch no longer holds these pointers. Extract before decref,
    // so a target finalizer can safely register another event.
    while (auto* event = model.retired) {
        model.retired = event->next_retired;
        events.release(*event);
    }
}

template<class Action>
void Schedule::run(Action&& action) {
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

void Schedule::step() { run([&] { step_batch(); }); }

void Schedule::execute() { run([&] { while (native->isActive()) step_batch(); }); }

void Schedule::close() {
    if (!native) return;
    closed_epoch = native->getEpochs();
    // Drop the queue before releasing its targets and the model.
    native.reset();
    model.retired = nullptr;
    auto removed_model = std::move(model);
    decltype(events) removed_events;
    removed_events.swap(events);
}

}  // namespace agent_harmony::bindings
