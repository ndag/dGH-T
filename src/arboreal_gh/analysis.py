"""Linear preprocessing tables for recursive tree states."""

from fractions import Fraction
from typing import Dict, List, Optional, Set, Tuple

from .tree import WeightedTree


class TreeAnalysis:
    """Reusable directed-height and diameter information for one tree."""

    def __init__(self, tree: WeightedTree) -> None:
        self.tree = tree
        size = tree.vertex_count
        self._parent = [-2] * size
        self._parent[0] = -1
        order = [0]
        for vertex in order:
            for neighbor, _ in tree.neighbors_index(vertex):
                if neighbor == self._parent[vertex]:
                    continue
                self._parent[neighbor] = vertex
                order.append(neighbor)
        self._order = tuple(order)

        downward = [Fraction(0) for _ in range(size)]
        subtree_edges = [0 for _ in range(size)]
        heights: Dict[Tuple[int, int], Fraction] = {}

        for vertex in reversed(order):
            best = Fraction(0)
            count = 0
            for neighbor, length in tree.neighbors_index(vertex):
                if self._parent[neighbor] != vertex:
                    continue
                branch_height = length + downward[neighbor]
                heights[(vertex, neighbor)] = branch_height
                if branch_height > best:
                    best = branch_height
                count += 1 + subtree_edges[neighbor]
            downward[vertex] = best
            subtree_edges[vertex] = count

        for vertex in order:
            incident: List[Tuple[Fraction, int]] = []
            parent = self._parent[vertex]
            if parent >= 0:
                incident.append((heights[(vertex, parent)], parent))
            for neighbor, _ in tree.neighbors_index(vertex):
                if self._parent[neighbor] == vertex:
                    incident.append((heights[(vertex, neighbor)], neighbor))
            incident.sort(key=lambda item: (item[0], -item[1]), reverse=True)
            top_one = incident[0] if incident else (Fraction(0), -1)
            top_two = incident[1] if len(incident) > 1 else (Fraction(0), -1)

            for child, length in tree.neighbors_index(vertex):
                if self._parent[child] != vertex:
                    continue
                best_excluding_child = (
                    top_one[0] if top_one[1] != child else top_two[0]
                )
                heights[(child, vertex)] = length + best_excluding_child

        self.directed_height = heights
        self.directed_edge_count: Dict[Tuple[int, int], int] = {}
        total_edges = tree.edge_count
        for child in order[1:]:
            parent = self._parent[child]
            self.directed_edge_count[(parent, child)] = 1 + subtree_edges[child]
            self.directed_edge_count[(child, parent)] = total_edges - subtree_edges[child]

        self._top_two: List[Tuple[Tuple[Fraction, int], Tuple[Fraction, int]]] = []
        for vertex in range(size):
            incident = [
                (heights[(vertex, neighbor)], neighbor)
                for neighbor, _ in tree.neighbors_index(vertex)
            ]
            incident.sort(key=lambda item: (item[0], -item[1]), reverse=True)
            first = incident[0] if incident else (Fraction(0), -1)
            second = incident[1] if len(incident) > 1 else (Fraction(0), -1)
            self._top_two.append((first, second))

        self.branch_vertices = tuple(
            vertex
            for vertex in range(size)
            if tree.degree_index(vertex) >= 3
        )
        (
            self.diameter_start,
            self.diameter_end,
            self.diameter,
            self.diameter_path,
        ) = self._diameter_data()
        self.segment_radius = self._segment_radius()

    def height_vertex(self, vertex: int, excluded: Optional[int] = None) -> Fraction:
        first, second = self._top_two[vertex]
        if first[1] == excluded:
            return second[0]
        return first[0]

    def height_directed(self, u: int, v: int, remaining: Fraction) -> Fraction:
        return remaining + self.height_vertex(v, u)

    def _farthest(
        self, start: int
    ) -> Tuple[int, List[Fraction], List[int]]:
        size = self.tree.vertex_count
        distances = [Fraction(0) for _ in range(size)]
        parents = [-1 for _ in range(size)]
        stack = [start]
        order = [start]
        while stack:
            vertex = stack.pop()
            for neighbor, length in self.tree.neighbors_index(vertex):
                if neighbor == parents[vertex]:
                    continue
                parents[neighbor] = vertex
                distances[neighbor] = distances[vertex] + length
                stack.append(neighbor)
                order.append(neighbor)
        farthest = max(order, key=lambda vertex: (distances[vertex], -vertex))
        return farthest, distances, parents

    def _diameter_data(self) -> Tuple[int, int, Fraction, Tuple[int, ...]]:
        if self.tree.is_singleton:
            return 0, 0, Fraction(0), (0,)
        start, _, _ = self._farthest(0)
        end, distances, parents = self._farthest(start)
        reverse_path = [end]
        while reverse_path[-1] != start:
            reverse_path.append(parents[reverse_path[-1]])
        path = tuple(reversed(reverse_path))
        return start, end, distances[end], path

    def _segment_radius(self) -> Fraction:
        path_set: Set[int] = set(self.diameter_path)
        maximum = Fraction(0)
        for path_vertex in self.diameter_path:
            for neighbor, length in self.tree.neighbors_index(path_vertex):
                if neighbor in path_set:
                    continue
                stack = [(neighbor, path_vertex, length)]
                while stack:
                    vertex, parent, distance = stack.pop()
                    if distance > maximum:
                        maximum = distance
                    for child, child_length in self.tree.neighbors_index(vertex):
                        if child == parent or child in path_set:
                            continue
                        stack.append((child, vertex, distance + child_length))
        return maximum
