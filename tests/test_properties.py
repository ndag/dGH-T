from fractions import Fraction
import random
import unittest

from arboreal_gh import WeightedTree, distance, rooted_distance

from .naive_oracle import NaiveRootedTree, naive_rooted_distance


def random_tree(generator, vertex_count):
    if vertex_count == 1:
        return WeightedTree([], vertices=[0])
    edges = []
    for vertex in range(1, vertex_count):
        parent = generator.randrange(vertex)
        length = Fraction(generator.randint(1, 8), generator.randint(1, 4))
        edges.append((parent, vertex, length))
    return WeightedTree(edges)


def relabel(tree):
    labels = {
        label: "vertex-{}".format(index * 17 + 3)
        for index, label in enumerate(tree.vertices)
    }
    return WeightedTree(
        [(labels[u], labels[v], length) for u, v, length in reversed(tree.edges)],
        vertices=[labels[label] for label in reversed(tree.vertices)],
    ), labels


def scale(tree, factor):
    return WeightedTree(
        [(u, v, length * factor) for u, v, length in tree.edges],
        vertices=tree.vertices,
    )


class DifferentialTests(unittest.TestCase):
    def test_random_rooted_trees_against_naive_oracle(self):
        generator = random.Random(194729)
        for _ in range(80):
            tree_x = random_tree(generator, generator.randint(1, 6))
            tree_y = random_tree(generator, generator.randint(1, 6))
            root_x = generator.choice(tree_x.vertices)
            root_y = generator.choice(tree_y.vertices)
            expected = naive_rooted_distance(
                NaiveRootedTree.from_weighted_tree(tree_x, root_x),
                NaiveRootedTree.from_weighted_tree(tree_y, root_y),
            )
            actual = rooted_distance(tree_x, root_x, tree_y, root_y)
            self.assertEqual(
                actual,
                expected,
                msg="failed for X={!r}, root={!r}; Y={!r}, root={!r}".format(
                    tree_x.edges, root_x, tree_y.edges, root_y
                ),
            )


class MetricPropertyTests(unittest.TestCase):
    def test_relabeling_and_scaling(self):
        generator = random.Random(8675309)
        for _ in range(20):
            tree_x = random_tree(generator, generator.randint(1, 8))
            tree_y = random_tree(generator, generator.randint(1, 8))
            relabeled_x, labels_x = relabel(tree_x)
            relabeled_y, labels_y = relabel(tree_y)
            self.assertEqual(distance(tree_x, tree_y), distance(relabeled_x, relabeled_y))
            root_x = generator.choice(tree_x.vertices)
            root_y = generator.choice(tree_y.vertices)
            self.assertEqual(
                rooted_distance(tree_x, root_x, tree_y, root_y),
                rooted_distance(
                    relabeled_x, labels_x[root_x], relabeled_y, labels_y[root_y]
                ),
            )
            factor = Fraction(generator.randint(1, 5), generator.randint(1, 5))
            self.assertEqual(
                distance(scale(tree_x, factor), scale(tree_y, factor)),
                factor * distance(tree_x, tree_y),
            )

    def test_random_symmetry_identity_and_triangle_inequality(self):
        generator = random.Random(314159)
        for _ in range(25):
            tree_x = random_tree(generator, generator.randint(1, 7))
            tree_y = random_tree(generator, generator.randint(1, 7))
            tree_z = random_tree(generator, generator.randint(1, 7))
            d_xy = distance(tree_x, tree_y)
            d_yx = distance(tree_y, tree_x)
            self.assertEqual(d_xy, d_yx)
            self.assertEqual(distance(tree_x, tree_x), 0)
            self.assertLessEqual(d_xy, distance(tree_x, tree_z) + distance(tree_z, tree_y))

    def test_unrooted_is_no_larger_than_sampled_rooted(self):
        generator = random.Random(271828)
        for _ in range(20):
            tree_x = random_tree(generator, generator.randint(1, 8))
            tree_y = random_tree(generator, generator.randint(1, 8))
            unrooted = distance(tree_x, tree_y)
            for root_x in tree_x.vertices[:3]:
                for root_y in tree_y.vertices[:3]:
                    self.assertLessEqual(
                        unrooted, rooted_distance(tree_x, root_x, tree_y, root_y)
                    )


class AdversarialTests(unittest.TestCase):
    def test_long_subdivided_paths_do_not_recurse_per_edge(self):
        edge_count = 2500
        tree_x = WeightedTree([(i, i + 1, 1) for i in range(edge_count)])
        tree_y = WeightedTree([(i, i + 1, 1) for i in range(edge_count + 7)])
        self.assertEqual(rooted_distance(tree_x, 0, tree_y, 0), 7)

    def test_many_tied_star_branches(self):
        tree_x = WeightedTree([(0, i, 1) for i in range(1, 61)])
        tree_y = WeightedTree([(0, i, 1) for i in range(1, 61)])
        self.assertEqual(rooted_distance(tree_x, 0, tree_y, 0), 0)

    def test_deep_combs_use_an_explicit_evaluation_stack(self):
        spine_edges = 1100
        edges = [(i, i + 1, 1) for i in range(spine_edges)]
        edges.extend((i, spine_edges + i, 1) for i in range(1, spine_edges))
        tree = WeightedTree(edges)
        self.assertEqual(rooted_distance(tree, 0, tree, 0), 0)


if __name__ == "__main__":
    unittest.main()
