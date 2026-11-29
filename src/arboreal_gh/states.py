"""Immutable recursive subtree states for the paper's finite-tree algorithm."""

from dataclasses import dataclass
from fractions import Fraction
from typing import List, Optional, Union

from .analysis import TreeAnalysis
from .rational import as_fraction
from .tree import EdgeRoot, WeightedTree


@dataclass(frozen=True)
class PointState:
    """A one-point rooted tree."""


@dataclass(frozen=True)
class VertexState:
    """The component at ``vertex`` retaining every edge except ``excluded``."""

    vertex: int
    excluded: Optional[int] = None


@dataclass(frozen=True)
class DirectedState:
    """A one-sided edge-interior root retaining the direction ``u -> v``.

    ``remaining`` is the length of the still-retained edge segment from the
    root to ``v``.  It is positive in every normalized directed state.
    """

    u: int
    v: int
    remaining: Fraction


@dataclass(frozen=True)
class TwoSidedState:
    """An initial root inside edge ``u-v`` retaining both directions."""

    u: int
    v: int
    offset: Fraction


State = Union[PointState, VertexState, DirectedState, TwoSidedState]


def initial_state(tree: WeightedTree, analysis: TreeAnalysis, root: object) -> State:
    """Create the normalized full-tree state for a public root locator."""

    if isinstance(root, EdgeRoot):
        u = tree.vertex_index(root.u)
        v = tree.vertex_index(root.v)
        length = tree.edge_length_index(u, v)
        offset = as_fraction(root.offset)
        if offset < 0 or offset > length:
            raise ValueError(
                "edge-root offset must lie between 0 and {}".format(length)
            )
        if offset == 0:
            return normalize_state(analysis, VertexState(u))
        if offset == length:
            return normalize_state(analysis, VertexState(v))
        if u < v:
            state = TwoSidedState(u, v, offset)
        else:
            state = TwoSidedState(v, u, length - offset)
        return normalize_state(analysis, state)

    vertex = tree.vertex_index(root)  # type: ignore[arg-type]
    return normalize_state(analysis, VertexState(vertex))


def normalize_state(analysis: TreeAnalysis, state: State) -> State:
    """Return a canonical state, eliminating empty and endpoint pieces."""

    tree = analysis.tree
    while True:
        if isinstance(state, PointState):
            return state

        if isinstance(state, VertexState):
            if state.vertex < 0 or state.vertex >= tree.vertex_count:
                raise ValueError("vertex state contains an invalid vertex index")
            retained = [
                neighbor
                for neighbor, _ in tree.neighbors_index(state.vertex)
                if neighbor != state.excluded
            ]
            if state.excluded is not None:
                tree.edge_length_index(state.vertex, state.excluded)
            if not retained:
                return PointState()
            if len(retained) == 1:
                neighbor = retained[0]
                return DirectedState(
                    state.vertex,
                    neighbor,
                    tree.edge_length_index(state.vertex, neighbor),
                )
            return state

        if isinstance(state, DirectedState):
            length = tree.edge_length_index(state.u, state.v)
            remaining = as_fraction(state.remaining)
            if remaining < 0 or remaining > length:
                raise ValueError("directed-state remainder lies outside its edge")
            if remaining == 0:
                state = VertexState(state.v, state.u)
                continue
            if remaining is not state.remaining:
                state = DirectedState(state.u, state.v, remaining)
            return state

        if isinstance(state, TwoSidedState):
            length = tree.edge_length_index(state.u, state.v)
            offset = as_fraction(state.offset)
            if offset < 0 or offset > length:
                raise ValueError("two-sided state offset lies outside its edge")
            if offset == 0:
                state = VertexState(state.u)
                continue
            if offset == length:
                state = VertexState(state.v)
                continue
            if state.u > state.v:
                state = TwoSidedState(state.v, state.u, length - offset)
                continue
            if offset is not state.offset:
                state = TwoSidedState(state.u, state.v, offset)
            return state

        raise TypeError("unsupported recursive state")


def state_degree(analysis: TreeAnalysis, state: State) -> int:
    state = normalize_state(analysis, state)
    if isinstance(state, PointState):
        return 0
    if isinstance(state, DirectedState):
        return 1
    if isinstance(state, TwoSidedState):
        return 2
    return sum(
        neighbor != state.excluded
        for neighbor, _ in analysis.tree.neighbors_index(state.vertex)
    )


def state_height(analysis: TreeAnalysis, state: State) -> Fraction:
    state = normalize_state(analysis, state)
    if isinstance(state, PointState):
        return Fraction(0)
    if isinstance(state, VertexState):
        return analysis.height_vertex(state.vertex, state.excluded)
    if isinstance(state, DirectedState):
        return analysis.height_directed(state.u, state.v, state.remaining)
    length = analysis.tree.edge_length_index(state.u, state.v)
    toward_v = DirectedState(state.u, state.v, length - state.offset)
    toward_u = DirectedState(state.v, state.u, state.offset)
    return max(
        state_height(analysis, toward_v),
        state_height(analysis, toward_u),
    )


def state_branches(analysis: TreeAnalysis, state: State) -> List[DirectedState]:
    """Return the degree-one branches of a normalized Type-2 state."""

    state = normalize_state(analysis, state)
    tree = analysis.tree
    if isinstance(state, VertexState):
        branches = []
        for neighbor, length in tree.neighbors_index(state.vertex):
            if neighbor == state.excluded:
                continue
            branches.append(DirectedState(state.vertex, neighbor, length))
        if len(branches) < 2:
            raise ValueError("branch decomposition requires a Type-2 state")
        return branches
    if isinstance(state, TwoSidedState):
        length = tree.edge_length_index(state.u, state.v)
        return [
            DirectedState(state.u, state.v, length - state.offset),
            DirectedState(state.v, state.u, state.offset),
        ]
    raise ValueError("branch decomposition requires a Type-2 state")


def advance_directed(
    analysis: TreeAnalysis, state: DirectedState, amount: Fraction
) -> State:
    """Cancel ``amount`` from the root end of a Type-1 state."""

    state = normalize_state(analysis, state)  # type: ignore[assignment]
    if not isinstance(state, DirectedState):
        raise ValueError("only a Type-1 directed state can be advanced")
    amount = as_fraction(amount)
    if amount < 0 or amount > state.remaining:
        raise ValueError("advance amount lies outside the retained edge piece")
    return normalize_state(
        analysis,
        DirectedState(state.u, state.v, state.remaining - amount),
    )
