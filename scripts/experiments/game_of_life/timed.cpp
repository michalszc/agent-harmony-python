// Instrument the upstream model without timing final-board serialization.
#include <chrono>
#include <iostream>
#include <sys/resource.h>

#include "SimState.hpp"
#include <schedule/Schedule.hpp>

int main(int argc, char** argv) {
    if (argc != 4) return 1;
    const auto size = std::stoi(argv[3]);
    const auto epochs = std::stoi(argv[1]);
    if (size < 3 || epochs <= 0) return 1;

    using Clock = std::chrono::steady_clock;
    using Milliseconds = std::chrono::duration<double, std::milli>;
    const auto start = Clock::now();
    SimState state(size, size, epochs, argv[2]);
    const auto initialized = Clock::now();
    agh::Schedule<SimState, Agent> schedule(state);
    for (Agent& agent : state.getAgents<Agent>())
        schedule.scheduleRepeating(agent, 1, 1);
    const auto registered = Clock::now();
    schedule.execute();
    const auto finished = Clock::now();

    rusage usage{};
    if (getrusage(RUSAGE_SELF, &usage) || schedule.getEpochs() != static_cast<size_t>(epochs))
        return 2;
    std::cout << Milliseconds(initialized - start).count() << ' '
              << Milliseconds(registered - initialized).count() << ' '
              << Milliseconds(finished - registered).count() << ' '
              << usage.ru_maxrss << '\n';
    for (const auto& agent : state.getAgents<Agent>())
        std::cout << (agent.alive ? '1' : '0');
}
