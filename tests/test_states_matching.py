from fractions import Fraction
from itertools import permutations
import random
import unittest

from arboreal_gh.analysis import TreeAnalysis
from arboreal_gh.matching import bottleneck_assignment, perfect_matching_at_threshold
from arboreal_gh.states import (
    DirectedState,
    PointState,
    TwoSidedState,
    VertexState,
    advance_directed,
    initial_state,
    normalize_state,
    state_branches,
    state_degree,
    state_height,
)
from arboreal_gh.tree import EdgeRoot, WeightedTree


class StateTests(unittest.TestCase):
    def setUp(self):
        self.tree = WeightedTree(
            [(0, 1, 2), (1, 2, 3), (1, 3, 5), (3, 4, 1)]
        )
        self.analysis = TreeAnalysis(self.tree)

    def test_vertex_and_directed_normalization(self):
        leaf = self.tree.vertex_index(0)
        center = self.tree.vertex_index(1)
        leaf_state = initial_state(self.tree, self.analysis, 0)
        self.assertIsInstance(leaf_state, DirectedState)
        self.assertEqual(state_degree(self.analysis, leaf_state), 1)
        self.assertEqual(state_height(self.analysis, leaf_state), Fraction(8))

        advanced = advance_directed(self.analysis, leaf_state, Fraction(2))
        self.assertIsInstance(advanced, VertexState)
        self.assertEqual(advanced, VertexState(center, leaf))
        self.assertEqual(state_degree(self.analysis, advanced), 2)
        self.assertEqual(state_height(self.analysis, advanced), Fraction(6))

    def test_point_component(self):
        leaf = self.tree.vertex_index(0)
        center = self.tree.vertex_index(1)
        state = normalize_state(self.analysis, VertexState(leaf, center))
        self.assertIsInstance(state, PointState)
        self.assertEqual(state_height(self.analysis, state), 0)

    def test_interior_root(self):
        state = initial_state(self.tree, self.analysis, EdgeRoot(1, 3, "3/2"))
        self.assertIsInstance(state, TwoSidedState)
        self.assertEqual(state_degree(self.analysis, state), 2)
        branches = state_branches(self.analysis, state)
        self.assertEqual(len(branches), 2)
        self.assertEqual(
            sorted(branch.remaining for branch in branches),
            [Fraction(3, 2), Fraction(7, 2)],
        )
        self.assertEqual(state_height(self.analysis, state), Fraction(9, 2))

    def test_reversed_edge_root_is_canonical(self):
        forward = initial_state(self.tree, self.analysis, EdgeRoot(1, 3, 2))
        reverse = initial_state(self.tree, self.analysis, EdgeRoot(3, 1, 3))
        self.assertEqual(forward, reverse)


class BottleneckTests(unittest.TestCase):
    def test_known_matrix(self):
        matrix = [[7, 2, 8], [6, 4, 3], [5, 9, 1]]
        value, matching = bottleneck_assignment(matrix)
        self.assertEqual(value, Fraction(5))
        self.assertEqual(len(set(matching)), 3)
        self.assertLessEqual(max(Fraction(matrix[i][matching[i]]) for i in range(3)), value)
        self.assertIsNone(perfect_matching_at_threshold(
            tuple(tuple(Fraction(x) for x in row) for row in matrix), Fraction(4)
        ))

    def test_against_permutation_enumeration(self):
        random_generator = random.Random(20260829)
        for size in range(1, 6):
            for _ in range(30):
                matrix = [
                    [random_generator.randint(0, 20) for _ in range(size)]
                    for _ in range(size)
                ]
                expected = min(
                    max(matrix[row][assignment[row]] for row in range(size))
                    for assignment in permutations(range(size))
                )
                actual, _ = bottleneck_assignment(matrix)
                self.assertEqual(actual, expected)


if __name__ == "__main__":
    unittest.main()
