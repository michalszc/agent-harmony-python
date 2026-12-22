// Experiment only. Even for a slotted target, replacing a bound method
// with its function changes the GC-visible callback lifetime.
namespace {
enum Hook : unsigned char { Step = 1, Advance = 2, Active = 4 };

PyObject* plain_function(nb::handle target, nb::handle key) {
    auto* type = Py_TYPE(target.ptr());
    if (type->tp_dictoffset || (type->tp_flags & Py_TPFLAGS_MANAGED_DICT) ||
        type->tp_getattro != PyObject_GenericGetAttr || type->tp_getattr || !type->tp_mro)
        return nullptr;
    for (Py_ssize_t i = 0; i < PyTuple_GET_SIZE(type->tp_mro); ++i) {
        auto* base = reinterpret_cast<PyTypeObject*>(PyTuple_GET_ITEM(type->tp_mro, i));
        if (base == &PyBaseObject_Type) continue;
        auto* dict = PyType_GetDict(base);
        if (!dict || !PyDict_CheckExact(dict)) return nullptr;
        Py_ssize_t pos = 0;
        PyObject *name, *value;
        while (PyDict_Next(dict, &pos, &name, &value)) {
            if (!PyUnicode_CheckExact(name)) return nullptr;
            if (name == key.ptr() || PyUnicode_Compare(name, key.ptr()) == 0)
                return PyFunction_Check(value) ? value : nullptr;
        }
    }
    return nullptr;
}

template<class Resolve>
nb::object capture(Event& event, nb::handle key, Hook hook, Resolve resolve) {
    if constexpr (direct_capture) {
        if (auto* function = plain_function(event.target, key)) {
            event.direct |= hook;
            return nb::borrow<nb::object>(function);
        }
    }
    auto method = resolve();
    if constexpr (!direct_capture) {
        if (method.is_valid() && PyMethod_Check(method.ptr()) &&
            PyMethod_GET_SELF(method.ptr()) == event.target.ptr() &&
            PyFunction_Check(PyMethod_GET_FUNCTION(method.ptr())) &&
            PyMethod_GET_FUNCTION(method.ptr()) == plain_function(event.target, key)) {
            event.direct |= hook;
            return nb::borrow<nb::object>(PyMethod_GET_FUNCTION(method.ptr()));
        }
    }
    return method;
}

nb::object invoke(Event& event, Hook hook, nb::handle method, nb::handle state = {}) {
    if (!(event.direct & hook)) return call_target(method, state);
    PyObject* args[] = {nullptr, event.target.ptr(), state.ptr()};
    return checked_result(PyObject_Vectorcall(method.ptr(), args + 1,
        PY_VECTORCALL_ARGUMENTS_OFFSET | (state.is_valid() ? 2 : 1), nullptr));
}
}  // namespace

Event::Event(nb::object owner, Model& state, bool repeats, const TargetCallbackNames& names)
    : target(std::move(owner)), model(&state), repeating(repeats) {
    step_callback = capture(*this, names.step, Step, [&] {
        return callback(target, "step", names.step, true);
    });
    advance_callback = capture(*this, names.advance, Advance, [&] {
#if PY_VERSION_HEX < 0x030D0000
        return optional_callback(target, "advance", names.advance, names.missing_advance);
#else
        return callback(target, "advance", names.advance);
#endif
    });
    if (repeating) active_callback = capture(*this, names.is_active, Active, [&] {
#if PY_VERSION_HEX < 0x030D0000
        return optional_callback(target, "is_active", names.is_active, names.missing_active);
#else
        return callback(target, "is_active", names.is_active);
#endif
    });
}
