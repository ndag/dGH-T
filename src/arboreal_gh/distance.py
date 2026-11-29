"""Exact rooted and unrooted arboreal Gromov--Hausdorff distances."""

from dataclasses import dataclass
from fractions import Fraction
from typing import Dict, List, Optional, Tuple

from .analysis import TreeAnalysis
from .matching import bottleneck_value
from .states import (
    DirectedState,
    PointState,
    State,
    VertexState,
    advance_directed,
    initial_state,
    normalize_state,
    state_branches,
    state_degree,
    state_height,
)
from .tree import WeightedTree


@dataclass
class DistanceStats:
    """Instrumentation for one reusable rooted-distance engine."""

    state_requests: int = 0
    cache_hits: int = 0
    stem_cancellations: int = 0
    branch_assignments: int = 0
    branch_pair_requests: int = 0


@dataclass
class _EvaluationFrame:
    state_x: State
    state_y: State
    terminal_key: Optional[Tuple[State, State]] = None
    aliases: Optional[List[Tuple[State, State]]] = None
    child_matrix: Optional[List[List[Tuple[State, State]]]] = None
    next_child: int = 0


class RootedDistanceEngine:
    """Memoized exact evaluator for a fixed ordered pair of input trees."""

    def __init__(self, tree_x: WeightedTree, tree_y: WeightedTree) -> None:
        self.tree_x = tree_x
        self.tree_y = tree_y
        self.analysis_x = TreeAnalysis(tree_x)
        self.analysis_y = TreeAnalysis(tree_y)
        self._cache: Dict[Tuple[State, State], Fraction] = {}
        self.stats = DistanceStats()

    @property
    def cache_size(self) -> int:
        return len(self._cache)

    def distance(self, root_x: object, root_y: object) -> Fraction:
        """Return the pointed distance for two public root locators."""

        state_x = initial_state(self.tree_x, self.analysis_x, root_x)
        state_y = initial_state(self.tree_y, self.analysis_y, root_y)
        return self.distance_states(state_x, state_y)

    def distance_states(self, state_x: State, state_y: State) -> Fraction:
        """Return the distance between two internal recursive states.

        Evaluation uses an explicit dependency stack.  The mathematical
        recurrence can nest once per branch vertex (for example on a comb),
        so using Python calls directly would impose an artificial recursion
        limit on otherwise valid finite trees.
        """

        self.stats.state_requests += 1
        initial_key = self._normalized_key(state_x, state_y)
        if initial_key in self._cache:
            self.stats.cache_hits += 1
            return self._cache[initial_key]

        stack = [_EvaluationFrame(initial_key[0], initial_key[1])]
        while stack:
            frame = stack[-1]
            if frame.child_matrix is None:
                if self._prepare_frame(frame):
                    stack.pop()
                    continue

            if frame.child_matrix is None:  # pragma: no cover - preparation contract
                raise RuntimeError("branch frame was not prepared")

            unresolved: Optional[Tuple[State, State]] = None
            size = len(frame.child_matrix)
            while frame.next_child < size * size:
                row, column = divmod(frame.next_child, size)
                child_key = frame.child_matrix[row][column]
                if child_key not in self._cache:
                    unresolved = child_key
                    break
                frame.next_child += 1
            if unresolved is not None:
                stack.append(_EvaluationFrame(unresolved[0], unresolved[1]))
                continue

            value_matrix = [
                [self._cache[child_key] for child_key in row]
                for row in frame.child_matrix
            ]
            result = bottleneck_value(value_matrix)
            if frame.terminal_key is None:  # pragma: no cover - preparation contract
                raise RuntimeError("prepared branch frame is missing a terminal key")
            self._cache[frame.terminal_key] = result
            for alias in frame.aliases or []:
                self._cache[alias] = result
            stack.pop()

        return self._cache[initial_key]

    def _normalized_key(self, state_x: State, state_y: State) -> Tuple[State, State]:
        return (
            normalize_state(self.analysis_x, state_x),
            normalize_state(self.analysis_y, state_y),
        )

    def _prepare_frame(self, frame: _EvaluationFrame) -> bool:
        """Reduce stems, resolve base cases, or prepare branch dependencies.

        Returns ``True`` when the frame has been completely resolved.
        """

        state_x, state_y = self._normalized_key(frame.state_x, frame.state_y)
        aliases: List[Tuple[State, State]] = []
        while True:
            key = (state_x, state_y)
            if key in self._cache:
                result = self._cache[key]
                self.stats.cache_hits += 1
                for alias in aliases:
                    self._cache[alias] = result
                return True

            degree_x = state_degree(self.analysis_x, state_x)
            degree_y = state_degree(self.analysis_y, state_y)
            if degree_x == 0:
                result = state_height(self.analysis_y, state_y)
                self._cache[key] = result
                for alias in aliases:
                    self._cache[alias] = result
                return True
            if degree_y == 0:
                result = state_height(self.analysis_x, state_x)
                self._cache[key] = result
                for alias in aliases:
                    self._cache[alias] = result
                return True

            if degree_x == 1 and degree_y == 1:
                if not isinstance(state_x, DirectedState) or not isinstance(
                    state_y, DirectedState
                ):  # pragma: no cover - normalization guarantees this
                    raise RuntimeError("normalized Type-1 states must be directed")
                aliases.append(key)
                amount = min(state_x.remaining, state_y.remaining)
                state_x = advance_directed(self.analysis_x, state_x, amount)
                state_y = advance_directed(self.analysis_y, state_y, amount)
                self.stats.stem_cancellations += 1
                continue

            frame.terminal_key = key
            frame.aliases = aliases
            frame.child_matrix = self._branch_children(
                state_x, state_y, degree_x, degree_y
            )
            return False

    def _branches_for(
        self, analysis: TreeAnalysis, state: State, degree: int
    ) -> List[State]:
        if degree == 1:
            return [state]
        return list(state_branches(analysis, state))

    def _branch_children(
        self,
        state_x: State,
        state_y: State,
        degree_x: int,
        degree_y: int,
    ) -> List[List[Tuple[State, State]]]:
        """Return the state-pair matrix for the Type-2 recurrence."""

        self.stats.branch_assignments += 1
        if degree_x >= degree_y:
            high_branches = self._branches_for(
                self.analysis_x, state_x, degree_x
            )
            low_branches = self._branches_for(
                self.analysis_y, state_y, degree_y
            )
            matrix = []
            padded_low = low_branches + [PointState()] * (
                len(high_branches) - len(low_branches)
            )
            for branch_x in high_branches:
                row = []
                for branch_y in padded_low:
                    self.stats.branch_pair_requests += 1
                    self.stats.state_requests += 1
                    row.append(self._normalized_key(branch_x, branch_y))
                matrix.append(row)
        else:
            high_branches = self._branches_for(
                self.analysis_y, state_y, degree_y
            )
            low_branches = self._branches_for(
                self.analysis_x, state_x, degree_x
            )
            matrix = []
            padded_low = low_branches + [PointState()] * (
                len(high_branches) - len(low_branches)
            )
            for branch_y in high_branches:
                row = []
                for branch_x in padded_low:
                    self.stats.branch_pair_requests += 1
                    self.stats.state_requests += 1
                    row.append(self._normalized_key(branch_x, branch_y))
                matrix.append(row)
        return matrix


def rooted_distance(
    tree_x: WeightedTree,
    root_x: object,
    tree_y: WeightedTree,
    root_y: object,
) -> Fraction:
    """Return the exact pointed arboreal GH distance."""

    return RootedDistanceEngine(tree_x, tree_y).distance(root_x, root_y)


def distance(tree_x: WeightedTree, tree_y: WeightedTree) -> Fraction:
    """Return the exact unpointed arboreal GH distance."""

    engine = RootedDistanceEngine(tree_x, tree_y)
    analysis_x = engine.analysis_x
    analysis_y = engine.analysis_y

    segment_candidate = max(
        analysis_x.segment_radius,
        analysis_y.segment_radius,
        abs(analysis_x.diameter - analysis_y.diameter) / 2,
    )

    if not analysis_x.branch_vertices or not analysis_y.branch_vertices:
        return segment_candidate

    branch_candidate = min(
        engine.distance_states(
            normalize_state(analysis_x, VertexState(vertex_x)),
            normalize_state(analysis_y, VertexState(vertex_y)),
        )
        for vertex_x in analysis_x.branch_vertices
        for vertex_y in analysis_y.branch_vertices
    )
    return min(branch_candidate, segment_candidate)
