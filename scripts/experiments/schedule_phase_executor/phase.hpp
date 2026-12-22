#pragma once

// Included only in the temporary build, after Schedule and Event are defined.
namespace agent_harmony::bindings {

template<class Actions>
void dispatch_phases(Actions actions, Model& model) {
    if (model.mode == 0) {
        for (auto& action : actions) action.step(model);
        for (auto& action : actions) action.advance(model);
        return;
    }
    auto target = [](const auto& action) { return std::get<Event*>(action.agent); };
    auto phase = [&](nb::object Event::*member, nb::object& cache) {
        auto method = [&](const auto& action) { return (target(action)->*member).ptr(); };
        Py_ssize_t count = 0;
        bool hit = model.mode == 3 && cache.is_valid();
        for (const auto& action : actions) {
            if (auto* cb = method(action)) {
                if (hit && (count >= PyTuple_GET_SIZE(cache.ptr()) ||
                            PyTuple_GET_ITEM(cache.ptr(), count) != cb)) hit = false;
                ++count;
            }
        }
        if (!count) {
            cache.reset();
            return;
        }
        if (!hit || PyTuple_GET_SIZE(cache.ptr()) != count) {
            if (model.mode == 3) {
                auto items = nb::steal<nb::object>(PyTuple_New(count));
                if (!items.is_valid()) throw nb::python_error();
                Py_ssize_t i = 0;
                for (const auto& action : actions) {
                    if (auto* cb = method(action))
                        PyTuple_SET_ITEM(items.ptr(), i++, Py_NewRef(cb));
                }
                cache = std::move(items);
            } else {
                if (model.mode == 1 || !cache.is_valid() || PyList_GET_SIZE(cache.ptr()) != count) {
                    cache = nb::steal<nb::object>(PyList_New(count));
                    if (!cache.is_valid()) throw nb::python_error();
                }
                Py_ssize_t i = 0;
                for (const auto& action : actions) {
                    if (auto* cb = method(action)) {
                        if (PyList_SetItem(cache.ptr(), i++, Py_NewRef(cb)) < 0)
                            throw nb::python_error();
                    }
                }
            }
        }
        model.runner(cache, model.state);
        if (model.mode == 1) cache.reset();
    };

    phase(&Event::step_callback, model.steps);
    for (const auto& action : actions) {
        auto* event = target(action);
        if (!event->repeating) event->retire();
    }
    phase(&Event::advance_callback, model.advances);
    // The engine still interleaves each isActive() with its enqueue.
}

}  // namespace agent_harmony::bindings
