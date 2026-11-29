from fractions import Fraction
import unittest

from arboreal_gh import EdgeRoot, WeightedTree, distance, rooted_distance
from arboreal_gh.distance import RootedDistanceEngine


def path(length, *, split=None):
    if split is None:
        return WeightedTree([(0, 1, length)])
    return WeightedTree([(0, 1, split), (1, 2, Fraction(length) - split)])


def star(lengths):
    return WeightedTree([(0, index + 1, length) for index, length in enumerate(lengths)])


class RootedDistanceTests(unittest.TestCase):
    def test_point_cases(self):
        point = WeightedTree([], vertices=["p"])
        tree = WeightedTree([("a", "b", 2), ("b", "c", 3)])
        self.assertEqual(rooted_distance(point, "p", point, "p"), 0)
        self.assertEqual(rooted_distance(point, "p", tree, "a"), 5)
        self.assertEqual(rooted_distance(tree, "b", point, "p"), 3)

    def test_endpoint_rooted_paths(self):
        for left, right in [(1, 4), (Fraction(3, 2), Fraction(11, 4)), (5, 5)]:
            tree_x = path(left)
            tree_y = path(right)
            expected = abs(Fraction(left) - Fraction(right))
            self.assertEqual(rooted_distance(tree_x, 0, tree_y, 0), expected)
            self.assertEqual(rooted_distance(tree_y, 0, tree_x, 0), expected)

    def test_rooted_stars_use_bottleneck_assignment(self):
        tree_x = star([1, 4, 7])
        tree_y = star([2, 5])
        self.assertEqual(rooted_distance(tree_x, 0, tree_y, 0), 2)

    def test_identical_interior_roots(self):
        tree_x = path(5)
        tree_y = path(5)
        self.assertEqual(
            rooted_distance(
                tree_x,
                EdgeRoot(0, 1, "3/2"),
                tree_y,
                EdgeRoot(1, 0, "7/2"),
            ),
            0,
        )

    def test_subdivision_invariance(self):
        unsplit = path(5)
        split = path(5, split=Fraction(7, 3))
        comparison = star([2, 6, 8])
        self.assertEqual(
            rooted_distance(unsplit, 0, comparison, 0),
            rooted_distance(split, 0, comparison, 0),
        )

    def test_unrooted_subdivision_is_an_isometry(self):
        unsplit = WeightedTree([(0, 1, 3), (0, 2, 4), (0, 3, 5)])
        subdivided = WeightedTree(
            [(0, 4, 1), (4, 1, 2), (0, 2, 4), (0, 3, 5)]
        )
        self.assertEqual(distance(unsplit, subdivided), 0)

    def test_engine_reuses_cache(self):
        tree_x = star([1, 4, 7])
        tree_y = star([2, 5, 9])
        engine = RootedDistanceEngine(tree_x, tree_y)
        first = engine.distance(0, 0)
        requests = engine.stats.state_requests
        second = engine.distance(0, 0)
        self.assertEqual(first, second)
        self.assertGreater(engine.stats.cache_hits, 0)
        self.assertEqual(engine.stats.state_requests, requests + 1)


class UnrootedDistanceTests(unittest.TestCase):
    def test_points_and_paths(self):
        point = WeightedTree([], vertices=[0])
        interval = path(6)
        self.assertEqual(distance(point, point), 0)
        self.assertEqual(distance(point, interval), 3)
        self.assertEqual(distance(path(2), path(7)), Fraction(5, 2))

    def test_identical_stars(self):
        tree_x = star([2, 3, 5, 7])
        tree_y = star([7, 2, 5, 3])
        self.assertEqual(distance(tree_x, tree_y), 0)

    def test_segment_candidate_can_beat_branch_roots(self):
        tree_x = star([1, 1, 1])
        tree_y = star([1, 1, 3])
        self.assertEqual(rooted_distance(tree_x, 0, tree_y, 0), 2)
        self.assertEqual(distance(tree_x, tree_y), 1)

    def test_symmetry(self):
        tree_x = star([1, 3, 8])
        tree_y = WeightedTree([(0, 1, 2), (1, 2, 4), (1, 3, 5), (3, 4, 2)])
        self.assertEqual(distance(tree_x, tree_y), distance(tree_y, tree_x))


if __name__ == "__main__":
    unittest.main()
