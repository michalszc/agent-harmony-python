#pragma once

#include <array>
#include <cstddef>
#include <cstdint>
#include <list>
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
    static_assert(Capacity > 0 && Capacity <= UINT16_MAX);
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
        std::array<std::optional<Entry>, Capacity> slots;
        std::array<Index, Capacity> free;
        Index used = 0;
        Index available = 0;

        bool full() const { return used == Capacity && !available; }
    };
    Blocks blocks;

public:
    Event& insert(Event&& event) {
        if (blocks.empty() || blocks.front().full()) blocks.emplace_front();
        auto block = blocks.begin();
        Index index = block->available ? block->free[--block->available] : block->used++;
        auto& entry = block->slots[index].emplace(std::move(event), block, index);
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
        block->slots[index].reset();
        if (block->full()) blocks.splice(blocks.begin(), blocks, block);
        block->free[block->available++] = index;
        if (block->available == block->used) blocks.erase(block);
    }

    template<class Visit>
    int traverse(Visit visit) const {
        for (const auto& block : blocks) {
            for (Index i = 0; i < block.used; ++i) {
                if (const auto& slot = block.slots[i]) {
                    if (int result = visit(*slot)) return result;
                }
            }
        }
        return 0;
    }

    void swap(EventStore& other) noexcept { blocks.swap(other.blocks); }
};

}  // namespace agent_harmony::bindings
