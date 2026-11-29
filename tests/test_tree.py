from decimal import Decimal
from fractions import Fraction
import random
import unittest

from arboreal_gh.analysis import TreeAnalysis
from arboreal_gh.rational import as_fraction, format_fraction
from arboreal_gh.tree import WeightedTree


class RationalTests(unittest.TestCase):
    def test_exact_inputs(self):
        self.assertEqual(as_fraction(3), Fraction(3))
        self.assertEqual(as_fraction("0.125"), Fraction(1, 8))
        self.assertEqual(as_fraction("7/9"), Fraction(7, 9))
        self.assertEqual(as_fraction(Decimal("0.2")), Fraction(1, 5))
        self.assertEqual(format_fraction(Fraction(8, 4)), "2")
        self.assertEqual(format_fraction(Fraction(3, 5)), "3/5")

    def test_float_is_rejected(self):
        with self.assertRaises(TypeError):
            as_fraction(0.1)


class WeightedTreeTests(unittest.TestCase):
    def test_validation_and_round_trip(self):
        tree = WeightedTree(
            [("a", "b", "3/2"), ("b", "c", 2)],
            vertices=["a", "b", "c"],
        )
        self.assertEqual(tree.edge_count, 2)
        self.assertEqual(tree.edge_length("a", "b"), Fraction(3, 2))
        self.assertEqual(tree.degree("b"), 2)
        self.assertEqual(tree.to_dict()["edges"][0][2], "3/2")

    def test_singleton_requires_vertex(self):
        tree = WeightedTree([], vertices=["only"])
        self.assertTrue(tree.is_singleton)
        with self.assertRaises(ValueError):
            WeightedTree([])

    def test_invalid_graphs(self):
        with self.assertRaises(ValueError):
            WeightedTree([(0, 1, 1), (1, 2, 1), (2, 0, 1)])
        with self.assertRaises(ValueError):
            WeightedTree([(0, 1, 0)])
        with self.assertRaises(ValueError):
            WeightedTree([(0, 1, 1), (0, 1, 2)])


class AnalysisTests(unittest.TestCase):
    def test_directed_heights_and_diameter(self):
        tree = WeightedTree(
            [(0, 1, 2), (1, 2, 3), (1, 3, 5), (3, 4, 1)]
        )
        analysis = TreeAnalysis(tree)
        i0, i1 = tree.vertex_index(0), tree.vertex_index(1)
        self.assertEqual(analysis.directed_height[(i0, i1)], Fraction(8))
        self.assertEqual(analysis.directed_height[(i1, i0)], Fraction(2))
        self.assertEqual(analysis.height_vertex(i1, i0), Fraction(6))
        self.assertEqual(analysis.diameter, Fraction(9))
        self.assertEqual(analysis.segment_radius, Fraction(2))

    def test_star_segment_radius(self):
        tree = WeightedTree([(0, 1, 5), (0, 2, 4), (0, 3, 3)])
        analysis = TreeAnalysis(tree)
        self.assertEqual(analysis.diameter, Fraction(9))
        self.assertEqual(analysis.segment_radius, Fraction(3))

    def test_random_preprocessing_against_brute_walks(self):
        generator = random.Random(123456)
        for _ in range(40):
            vertex_count = generator.randint(2, 12)
            tree = WeightedTree(
                [
                    (
                        vertex,
                        generator.randrange(vertex),
                        Fraction(generator.randint(1, 9), generator.randint(1, 4)),
                    )
                    for vertex in range(1, vertex_count)
                ]
            )
            analysis = TreeAnalysis(tree)

            all_distances = []
            for start in range(vertex_count):
                distances = {start: Fraction(0)}
                stack = [(start, -1)]
                while stack:
                    vertex, parent = stack.pop()
                    for neighbor, length in tree.neighbors_index(vertex):
                        if neighbor == parent:
                            continue
                        distances[neighbor] = distances[vertex] + length
                        stack.append((neighbor, vertex))
                all_distances.append(distances)
            brute_diameter = max(
                distance
                for distances in all_distances
                for distance in distances.values()
            )
            self.assertEqual(analysis.diameter, brute_diameter)

            path = set(analysis.diameter_path)
            brute_segment_radius = max(
                min(all_distances[vertex][path_vertex] for path_vertex in path)
                for vertex in range(vertex_count)
            )
            self.assertEqual(analysis.segment_radius, brute_segment_radius)

            for u in range(vertex_count):
                for v, length in tree.neighbors_index(u):
                    maximum = length
                    stack = [(v, u, length)]
                    while stack:
                        vertex, parent, distance = stack.pop()
                        maximum = max(maximum, distance)
                        for neighbor, child_length in tree.neighbors_index(vertex):
                            if neighbor != parent:
                                stack.append(
                                    (neighbor, vertex, distance + child_length)
                                )
                    self.assertEqual(analysis.directed_height[(u, v)], maximum)


if __name__ == "__main__":
    unittest.main()
