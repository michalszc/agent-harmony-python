# Callback storage experiments

These are isolated benchmark variants against the scheduler at `cae4be7`.
The installed package keeps the optional slots. Each patch changes the
pool implementation only. The raw variant manages entry lifetimes in a
union. The empty variant constructs every slot and moves the references
out on release. Both use the existing live bitmap for traversal.

On macOS ARM64 with CPython 3.12.11, both candidates reduced slots from
64 to 56 bytes and blocks from 16,424 to 14,376 bytes. Both passed the
59 scheduler tests including the new bitmap boundaries. The empty version
also passed the ASan and UBSan run. Its median registration RSS increase
for 250,000 three-hook agents fell from 89.7 to 84.6 MiB. RSS includes
allocator size classes and spare capacity.

The seven-run scheduler suite showed slower mixed-interval execution with
both variants. In nine fresh randomized pairs of 100,000 agents at intervals
1 through 4, the empty version took 44.09 ms versus 39.78 ms with optional
slots. Moving the repeat flag to the front of the entry also failed to
recover performance. The 5% regression limit ruled out adoption.
