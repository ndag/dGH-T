"""Linear bottleneck assignment via threshold perfect matching."""

from collections import deque
from fractions import Fraction
from typing import Iterable, Optional, Sequence, Tuple

from .rational import as_fraction


def perfect_matching_at_threshold(
    matrix: Sequence[Sequence[Fraction]], threshold: Fraction
) -> Optional[Tuple[int, ...]]:
    """Return a row-to-column perfect matching using entries <= threshold."""

    size = len(matrix)
    if size == 0:
        return tuple()
    if any(len(row) != size for row in matrix):
        raise ValueError("bottleneck assignment requires a square matrix")

    adjacency = [
        [column for column, value in enumerate(row) if value <= threshold]
        for row in matrix
    ]
    if any(not columns for columns in adjacency):
        return None

    unmatched = -1
    pair_row = [unmatched] * size
    pair_column = [unmatched] * size
    distance = [0] * size
    infinity = size + 1

    def bfs() -> bool:
        queue = deque()
        found = False
        for row in range(size):
            if pair_row[row] == unmatched:
                distance[row] = 0
                queue.append(row)
            else:
                distance[row] = infinity
        while queue:
            row = queue.popleft()
            for column in adjacency[row]:
                paired = pair_column[column]
                if paired == unmatched:
                    found = True
                elif distance[paired] == infinity:
                    distance[paired] = distance[row] + 1
                    queue.append(paired)
        return found

    matched = 0
    while bfs():
        next_edge = [0] * size

        def augment_iteratively(start: int) -> bool:
            row_stack = [start]
            while row_stack:
                row = row_stack[-1]
                advanced = False
                while next_edge[row] < len(adjacency[row]):
                    column = adjacency[row][next_edge[row]]
                    next_edge[row] += 1
                    paired = pair_column[column]
                    if paired == unmatched:
                        free_column = column
                        for path_row in reversed(row_stack):
                            previous_column = pair_row[path_row]
                            pair_row[path_row] = free_column
                            pair_column[free_column] = path_row
                            free_column = previous_column
                        return True
                    if distance[paired] == distance[row] + 1:
                        row_stack.append(paired)
                        advanced = True
                        break
                if not advanced:
                    distance[row] = infinity
                    row_stack.pop()
            return False

        for row in range(size):
            if pair_row[row] == unmatched and augment_iteratively(row):
                matched += 1
    if matched != size:
        return None
    return tuple(pair_row)


def bottleneck_assignment(
    raw_matrix: Iterable[Iterable[object]],
) -> Tuple[Fraction, Tuple[int, ...]]:
    """Return the minimum bottleneck value and one optimal assignment."""

    matrix = tuple(
        tuple(as_fraction(value) for value in row) for row in raw_matrix
    )
    size = len(matrix)
    if size == 0:
        return Fraction(0), tuple()
    if any(len(row) != size for row in matrix):
        raise ValueError("bottleneck assignment requires a square matrix")
    values = sorted({value for row in matrix for value in row})
    low = 0
    high = len(values) - 1
    while low < high:
        middle = (low + high) // 2
        matching = perfect_matching_at_threshold(matrix, values[middle])
        if matching is None:
            low = middle + 1
        else:
            high = middle
    matching = perfect_matching_at_threshold(matrix, values[low])
    if matching is None:  # pragma: no cover - the largest threshold is complete
        raise RuntimeError("no perfect assignment exists")
    return values[low], matching


def bottleneck_value(raw_matrix: Iterable[Iterable[object]]) -> Fraction:
    """Return only the optimal bottleneck value."""

    return bottleneck_assignment(raw_matrix)[0]
