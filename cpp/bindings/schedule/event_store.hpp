#pragma once

#include <array>
#include <bit>
#include <cstddef>
#include <cstdint>
#include <list>
#include <memory>
#include <optional>
#include <type_traits>
#include <utility>

namespace agent_harmony::bindings {

// Full blocks follow blocks with free slots. Splicing keeps every borrowed
// address stable, including during registration from inside a callback.
template<class Event, std::size_t Capacity = 256>
class EventStore {
    using Index = std::uint16_t;
    static_assert(std::is_nothrow_move_constructible_v<Event>);
    static_assert(Capacity > 0 && Capacity <= UINT16_MAX && Capacity % 64 == 0);
    struct Block;
    using Blocks = std::list<Block>;
    using Iterator = typename Blocks::iterator;

    struct Entry : Event {
        Entry(Event&& event, Iterator owner, Index slot)
            : Event(std::move(event)), slot(slot), owner(owner) {}
        Index slot;
        Iterator owner;
    };

    struct Block {
        // Keep the 256 slots in their own allocation. On macOS arm64 the
        // array fits a 16 KiB size class without the bitmap and list links.
        using Slots = std::array<std::optional<Entry>, Capacity>;
        std::unique_ptr<Slots> slots = std::make_unique<Slots>();
        // A set bit denotes a live Python owner. Scan four words per block
        // even if only one long-lived agent survives a population turnover.
        std::array<std::uint64_t, Capacity / 64> live{};
        Index size = 0;

        Index acquire() {
            std::size_t word = 0;
            while (live[word] == UINT64_MAX) ++word;  // only called on non-full blocks
            const auto bit = std::countr_zero(~live[word]);
            live[word] |= std::uint64_t{1} << bit;
            ++size;
            return static_cast<Index>(word * 64 + bit);
        }

        bool full() const { return size == Capacity; }
    };
    Blocks blocks;

public:
    Event& insert(Event&& event) {
        if (blocks.empty() || blocks.front().full()) blocks.emplace_front();
        auto block = blocks.begin();
        const auto index = block->acquire();
        auto& entry = (*block->slots)[index].emplace(std::move(event), block, index);
        if (block->full()) blocks.splice(blocks.end(), blocks, block);
        return entry;
    }

    void release(Event& event) {
        auto& entry = static_cast<Entry&>(event);
        auto block = entry.owner;
        auto index = entry.slot;
        // Move all Python references off-store before changing membership.
        // Finalizers can reenter the scheduler when detached goes out of scope.
        Event detached(std::move(event));
        (*block->slots)[index].reset();
        if (block->full()) blocks.splice(blocks.begin(), blocks, block);
        block->live[index / 64] &= ~(std::uint64_t{1} << (index % 64));
        if (--block->size == 0) blocks.erase(block);
    }

    template<class Visit>
    int traverse(Visit visit) const {
        for (const auto& block : blocks) {
            const auto& slots = *block.slots;
            for (std::size_t word = 0; word < block.live.size(); ++word) {
                for (auto bits = block.live[word]; bits; bits &= bits - 1) {
                    const auto i = word * 64 + std::countr_zero(bits);
                    if (int result = visit(*slots[i])) return result;
                }
            }
        }
        return 0;
    }

    void swap(EventStore& other) noexcept { blocks.swap(other.blocks); }
};

}  // namespace agent_harmony::bindings
