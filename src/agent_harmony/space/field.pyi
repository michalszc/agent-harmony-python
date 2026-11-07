"""Native spatial field."""

from collections.abc import Buffer, Sequence

type Point = tuple[int, int]

class Field[AgentT]:
    """A rectangular grid that stores one agent per cell.

    A field retains the original Python objects and compares agents by identity.
    Coordinates are nonnegative `(x, y)` pairs. In a toroidal field, coordinates
    wrap across opposite edges.
    """

    def __init__(self, width: int, height: int, *, toroidal: bool = False) -> None:
        """Create an empty field.

        Args:
            width: Number of columns.
            height: Number of rows.
            toroidal: Wrap coordinates across opposite edges.

        Raises:
            ValueError: Either dimension is zero.
        """
        ...
    @property
    def width(self) -> int:
        """Number of columns in the field."""
        ...
    @property
    def height(self) -> int:
        """Number of rows in the field."""
        ...
    @property
    def toroidal(self) -> bool:
        """Whether coordinates wrap across opposite edges."""
        ...
    def place(self, agent: AgentT, point: Point) -> None:
        """Place an agent in an empty cell and assign it a handle.

        Args:
            agent: Python object to register.
            point: Destination as an `(x, y)` pair.

        Raises:
            TypeError: The agent is `None`.
            ValueError: The agent is already registered or the cell is occupied.
            IndexError: The destination is outside a bounded field.
        """
        ...
    def move(self, agent: AgentT, point: Point) -> None:
        """Move a registered agent while preserving its handle.

        Moving to the agent's current cell leaves it in place.

        Args:
            agent: Registered object to move.
            point: Destination as an `(x, y)` pair.

        Raises:
            KeyError: The agent is absent.
            ValueError: Another agent occupies the destination.
            IndexError: The destination is outside a bounded field.
        """
        ...
    def remove(self, agent: AgentT) -> None:
        """Remove an agent and retire its handle.

        Args:
            agent: Registered object to remove.

        Raises:
            KeyError: The agent is absent.
        """
        ...
    def get(self, point: Point) -> AgentT | None:
        """Look up the occupant of a cell.

        Args:
            point: Cell coordinates as an `(x, y)` pair.

        Returns:
            The original agent object, or `None` if the cell is empty.

        Raises:
            IndexError: The point is outside a bounded field.
        """
        ...
    def position(self, agent: AgentT) -> Point | None:
        """Look up an agent's coordinates.

        Args:
            agent: Object to find by identity.

        Returns:
            The agent's in-bounds `(x, y)` coordinates, or `None` if absent.
        """
        ...
    def neighborhood(
        self,
        point: Point,
        *,
        radius: int = 1,
        moore: bool = True,
        include_center: bool = False,
    ) -> list[Point]:
        """Find neighboring cells, including empty ones.

        A bounded field clips the neighborhood to its edges. A toroidal field
        returns each wrapped cell at most once.

        Args:
            point: Center of the neighborhood.
            radius: Maximum distance from the center in cells.
            moore: Use Chebyshev distance when true, or Manhattan distance otherwise.
            include_center: Include the center cell.

        Returns:
            Neighboring `(x, y)` coordinates in row-major order.
        """
        ...
    def neighbors(
        self,
        point: Point,
        *,
        radius: int = 1,
        moore: bool = True,
        include_center: bool = False,
    ) -> list[AgentT]:
        """Find agents in the cells returned by the neighborhood query.

        Args:
            point: Center of the neighborhood.
            radius: Maximum distance from the center in cells.
            moore: Use Chebyshev distance when true, or Manhattan distance otherwise.
            include_center: Include the agent at the center if present.

        Returns:
            Original agent objects in row-major cell order, skipping empty cells.
        """
        ...
    def cell_ids(self) -> memoryview:
        """Copy the field's cell handles into a read-only snapshot.

        Returns:
            A native-endian `uint64` buffer of shape `(height, width)`, indexed
            as `[y, x]`. Zero marks an empty cell. Later grid changes leave the
            snapshot intact.
        """
        ...
    def neighbor_counts(
        self,
        *,
        radius: int = 1,
        moore: bool = True,
        include_center: bool = False,
        mask: Buffer | None = None,
    ) -> memoryview:
        """Count occupied neighbors around every cell, including empty centers.

        Args:
            radius: Maximum distance from each center in cells.
            moore: Use Chebyshev distance when true, or Manhattan distance otherwise.
            include_center: Count an occupied center cell.
            mask: C-contiguous unsigned-byte buffer of shape `(height, width)`.
                Nonzero bytes select occupied positions to count. If omitted,
                count every occupied neighbor.

        Returns:
            A read-only, native-endian `uint64` snapshot of shape `(height, width)`.
            Each wrapped cell is counted at most once per center.
        """
        ...
    def id_of(self, agent: AgentT) -> int | None:
        """Find the field-local handle assigned to an agent.

        Args:
            agent: Object to find by identity.

        Returns:
            The handle, or `None` if the agent is absent.
        """
        ...
    def agent_by_id(self, handle: int) -> AgentT | None:
        """Resolve a field-local handle to the original agent.

        Args:
            handle: Handle obtained from this field.

        Returns:
            The original object, or `None` for an unknown or retired handle.
        """
        ...
    def apply_batch(
        self,
        *,
        place: Sequence[AgentT] = (),
        place_at: Buffer | None = None,
        move: Buffer | None = None,
        remove: Buffer | None = None,
    ) -> None:
        """Validate and apply a set of placements, moves, and removals atomically.

        Buffers must be C-contiguous and contain native-endian `uint64` values.
        Destinations vacated by the batch are available within that batch, which
        permits swaps and cycles. A rejected batch preserves the field state.

        Args:
            place: Objects to place in the field.
            place_at: One `(x, y)` row per object in `place`.
            move: Rows of `(handle, x, y)` for agents that move.
            remove: One-dimensional buffer of handles to remove.

        Raises:
            TypeError: An agent is `None` or a buffer has the wrong value type.
            ValueError: A buffer has the wrong shape, an agent is duplicated,
                or a destination is occupied or claimed more than once.
            KeyError: A move or removal refers to an unknown handle.
            IndexError: A destination is outside a bounded field.
        """
        ...
