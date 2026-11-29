"""A slow, mutation-based rooted oracle used only by the test suite.

Unlike the production evaluator, this implementation constructs each
truncated tree and each root branch explicitly, and enumerates every branch
permutation.  It is intentionally suitable only for tiny differential tests.
"""

from fractions import Fraction
from itertools import permutations
from typing import Dict, Mapping

from arboreal_gh.tree import WeightedTree


Adjacency = Dict[int, Dict[int, Fraction]]


class NaiveRootedTree:
    def __init__(self, adjacency: Mapping[int, Mapping[int, Fraction]], root: int):
        self.adjacency: Adjacency = {
            vertex: dict(neighbors) for vertex, neighbors in adjacency.items()
        }
        self.root = root

    @classmethod
    def from_weighted_tree(cls, tree: WeightedTree, root_label: object):
        root = tree.vertex_index(root_label)  # type: ignore[arg-type]
        adjacency: Adjacency = {vertex: {} for vertex in range(tree.vertex_count)}
        for vertex in range(tree.vertex_count):
            for neighbor, length in tree.neighbors_index(vertex):
                adjacency[vertex][neighbor] = length
        return cls(adjacency, root)

    @classmethod
    def point(cls):
        return cls({0: {}}, 0)

    @property
    def root_degree(self) -> int:
        return len(self.adjacency[self.root])

    def height(self) -> Fraction:
        maximum = Fraction(0)
        stack = [(self.root, -1, Fraction(0))]
        while stack:
            vertex, parent, distance = stack.pop()
            maximum = max(maximum, distance)
            for neighbor, length in self.adjacency[vertex].items():
                if neighbor != parent:
                    stack.append((neighbor, vertex, distance + length))
        return maximum

    def first_edge_length(self) -> Fraction:
        if self.root_degree != 1:
            raise ValueError("first_edge_length requires a degree-one root")
        return next(iter(self.adjacency[self.root].values()))

    def truncate_stem(self, amount: Fraction):
        if self.root_degree != 1:
            raise ValueError("truncate_stem requires a degree-one root")
        adjacency = {vertex: dict(neighbors) for vertex, neighbors in self.adjacency.items()}
        old_root = self.root
        neighbor, length = next(iter(adjacency[old_root].items()))
        if amount < 0 or amount > length:
            raise ValueError("invalid stem truncation")
        del adjacency[neighbor][old_root]
        del adjacency[old_root]
        if amount == length:
            return NaiveRootedTree(adjacency, neighbor)
        new_root = max(adjacency, default=-1) + 1
        adjacency[new_root] = {neighbor: length - amount}
        adjacency[neighbor][new_root] = length - amount
        return NaiveRootedTree(adjacency, new_root)

    def branches(self):
        if self.root_degree == 0:
            return []
        output = []
        for first_neighbor in self.adjacency[self.root]:
            retained = {self.root}
            stack = [(first_neighbor, self.root)]
            while stack:
                vertex, parent = stack.pop()
                retained.add(vertex)
                for neighbor in self.adjacency[vertex]:
                    if neighbor != parent:
                        stack.append((neighbor, vertex))
            branch_adjacency: Adjacency = {vertex: {} for vertex in retained}
            for vertex in retained:
                for neighbor, length in self.adjacency[vertex].items():
                    if neighbor in retained:
                        branch_adjacency[vertex][neighbor] = length
            output.append(NaiveRootedTree(branch_adjacency, self.root))
        return output


def naive_rooted_distance(tree_x: NaiveRootedTree, tree_y: NaiveRootedTree) -> Fraction:
    degree_x = tree_x.root_degree
    degree_y = tree_y.root_degree
    if degree_x == 0:
        return tree_y.height()
    if degree_y == 0:
        return tree_x.height()
    if degree_x == 1 and degree_y == 1:
        amount = min(tree_x.first_edge_length(), tree_y.first_edge_length())
        return naive_rooted_distance(
            tree_x.truncate_stem(amount), tree_y.truncate_stem(amount)
        )

    branches_x = tree_x.branches()
    branches_y = tree_y.branches()
    size = max(len(branches_x), len(branches_y))
    branches_x.extend(NaiveRootedTree.point() for _ in range(size - len(branches_x)))
    branches_y.extend(NaiveRootedTree.point() for _ in range(size - len(branches_y)))
    matrix = [
        [naive_rooted_distance(branch_x, branch_y) for branch_y in branches_y]
        for branch_x in branches_x
    ]
    return min(
        max(matrix[row][assignment[row]] for row in range(size))
        for assignment in permutations(range(size))
    )
