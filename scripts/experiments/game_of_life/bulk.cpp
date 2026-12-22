// Diagnostic control for a fully occupied, square, stationary toroidal grid.
// The pinned model inserts all agents in row-major order.
void SimState::beforeStep() {
    const auto n = space.getWidth();
    mask.resize(n * n);
    counts.resize(n * n);
    size_t i = 0;
    for (auto& agent : getAgents<Agent>()) mask[i++] = agent.alive;
    for (size_t y = 0; y < n; ++y) {
        const auto* above = &mask[((y + n - 1) % n) * n];
        const auto* row = &mask[y * n];
        const auto* below = &mask[((y + 1) % n) * n];
        for (size_t x = 0; x < n; ++x) {
            const auto left = x ? x - 1 : n - 1;
            const auto right = x + 1 == n ? 0 : x + 1;
            counts[y * n + x] = above[left] + above[x] + above[right]
                + row[left] + row[right] + below[left] + below[x] + below[right];
        }
    }
}
