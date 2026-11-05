#include "SimState.hpp"

#include <schedule/Schedule.hpp>

#include <chrono>
#include <iomanip>
#include <iostream>

int main(int argc, char** argv) {
    if (argc != 4) return 2;

    const int size = std::stoi(argv[3]);
    SimState state(size, size, std::stoi(argv[1]), argv[2]);
    agh::Schedule<SimState, Agent> schedule(state);
    for (Agent& agent : state.getAgents<Agent>())
        schedule.scheduleRepeating(agent, 1, 1);

    const auto start = std::chrono::steady_clock::now();
    schedule.execute();
    const std::chrono::duration<double> elapsed = std::chrono::steady_clock::now() - start;

    std::cerr << std::setprecision(12) << elapsed.count() << '\n';
    for (std::size_t y = 0; y < state.space.getHeight(); ++y) {
        for (std::size_t x = 0; x < state.space.getWidth(); ++x) {
            const auto& cell = state.space.getAgent({x, y});
            std::cout << (std::get<Agent*>(*cell)->alive ? '1' : '0');
        }
        std::cout << '\n';
    }
}
