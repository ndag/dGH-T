"""Validated immutable finite metric trees."""

from dataclasses import dataclass
from fractions import Fraction
from typing import Any, Dict, Hashable, Iterable, List, Optional, Sequence, Tuple

from .rational import as_fraction, format_fraction


@dataclass(frozen=True)
class EdgeRoot:
    """A root in an edge interior.

    ``offset`` is measured from endpoint ``u`` toward endpoint ``v``.  Endpoint
    offsets are allowed and normalize to the corresponding vertex root.
    """

    u: Hashable
    v: Hashable
    offset: Any


class WeightedTree:
    """A finite combinatorial tree with strictly positive rational lengths.

    Vertex labels may be any unique hashable Python objects.  Internally they
    are mapped to dense integer indices, while the public API preserves the
    original labels.
    """

    def __init__(
        self,
        edges: Iterable[Sequence[Any]],
        *,
        vertices: Optional[Iterable[Hashable]] = None,
    ) -> None:
        edge_rows = list(edges)

        if vertices is None:
            labels_list: List[Hashable] = []
            seen_labels: Dict[Hashable, None] = {}
            for row in edge_rows:
                if len(row) != 3:
                    raise ValueError("each edge must have the form (u, v, length)")
                for label in (row[0], row[1]):
                    self._require_hashable(label)
                    if label not in seen_labels:
                        seen_labels[label] = None
                        labels_list.append(label)
            if not labels_list:
                raise ValueError(
                    "a singleton tree requires vertices=[label] when there are no edges"
                )
        else:
            labels_list = list(vertices)
            if not labels_list:
                raise ValueError("a tree must contain at least one vertex")
            seen_labels = {}
            for label in labels_list:
                self._require_hashable(label)
                if label in seen_labels:
                    raise ValueError("duplicate vertex label: {!r}".format(label))
                seen_labels[label] = None

        self._labels: Tuple[Hashable, ...] = tuple(labels_list)
        self._index: Dict[Hashable, int] = {
            label: index for index, label in enumerate(self._labels)
        }
        adjacency: List[List[Tuple[int, Fraction]]] = [
            [] for _ in range(len(self._labels))
        ]
        edge_lengths: Dict[Tuple[int, int], Fraction] = {}

        for row in edge_rows:
            if len(row) != 3:
                raise ValueError("each edge must have the form (u, v, length)")
            u_label, v_label, raw_length = row
            try:
                u = self._index[u_label]
                v = self._index[v_label]
            except KeyError as exc:
                raise ValueError(
                    "edge endpoint {!r} is missing from vertices".format(exc.args[0])
                ) from exc
            if u == v:
                raise ValueError("self-loops are not allowed in a tree")
            length = as_fraction(raw_length)
            if length <= 0:
                raise ValueError("edge lengths must be strictly positive")
            key = self._edge_key(u, v)
            if key in edge_lengths:
                raise ValueError(
                    "duplicate edge between {!r} and {!r}".format(u_label, v_label)
                )
            edge_lengths[key] = length
            adjacency[u].append((v, length))
            adjacency[v].append((u, length))

        vertex_count = len(self._labels)
        if len(edge_lengths) != vertex_count - 1:
            raise ValueError(
                "a tree with {} vertices must have {} edges; received {}".format(
                    vertex_count, vertex_count - 1, len(edge_lengths)
                )
            )

        reached = {0}
        stack = [0]
        while stack:
            vertex = stack.pop()
            for neighbor, _ in adjacency[vertex]:
                if neighbor not in reached:
                    reached.add(neighbor)
                    stack.append(neighbor)
        if len(reached) != vertex_count:
            raise ValueError("the input graph is disconnected")

        self._adjacency: Tuple[Tuple[Tuple[int, Fraction], ...], ...] = tuple(
            tuple(sorted(neighbors, key=lambda item: item[0]))
            for neighbors in adjacency
        )
        self._edge_lengths = edge_lengths

    @staticmethod
    def _require_hashable(value: Any) -> None:
        try:
            hash(value)
        except TypeError as exc:
            raise TypeError("vertex labels must be hashable") from exc

    @staticmethod
    def _edge_key(u: int, v: int) -> Tuple[int, int]:
        return (u, v) if u < v else (v, u)

    @property
    def vertex_count(self) -> int:
        return len(self._labels)

    @property
    def edge_count(self) -> int:
        return len(self._edge_lengths)

    @property
    def vertices(self) -> Tuple[Hashable, ...]:
        return self._labels

    @property
    def edges(self) -> Tuple[Tuple[Hashable, Hashable, Fraction], ...]:
        rows = []
        for (u, v), length in sorted(self._edge_lengths.items()):
            rows.append((self._labels[u], self._labels[v], length))
        return tuple(rows)

    @property
    def is_singleton(self) -> bool:
        return self.edge_count == 0

    def vertex_index(self, label: Hashable) -> int:
        try:
            return self._index[label]
        except (KeyError, TypeError) as exc:
            raise ValueError("unknown vertex label: {!r}".format(label)) from exc

    def vertex_label(self, index: int) -> Hashable:
        return self._labels[index]

    def neighbors_index(self, vertex: int) -> Tuple[Tuple[int, Fraction], ...]:
        return self._adjacency[vertex]

    def degree_index(self, vertex: int) -> int:
        return len(self._adjacency[vertex])

    def degree(self, label: Hashable) -> int:
        return self.degree_index(self.vertex_index(label))

    def edge_length_index(self, u: int, v: int) -> Fraction:
        try:
            return self._edge_lengths[self._edge_key(u, v)]
        except KeyError as exc:
            raise ValueError(
                "vertices {!r} and {!r} are not adjacent".format(
                    self._labels[u], self._labels[v]
                )
            ) from exc

    def edge_length(self, u: Hashable, v: Hashable) -> Fraction:
        return self.edge_length_index(self.vertex_index(u), self.vertex_index(v))

    def to_dict(self) -> Dict[str, Any]:
        return {
            "vertices": list(self.vertices),
            "edges": [
                [u, v, format_fraction(length)] for u, v, length in self.edges
            ],
        }

    def __repr__(self) -> str:
        return "WeightedTree(vertices={!r}, edges={!r})".format(
            self.vertices, self.edges
        )
