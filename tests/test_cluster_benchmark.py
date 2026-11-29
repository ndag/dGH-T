from fractions import Fraction
from pathlib import Path
import random
from tempfile import TemporaryDirectory
import unittest

try:
    import numpy as np
    from scipy.cluster.hierarchy import linkage
    from scipy.spatial.distance import squareform
except ImportError:  # pragma: no cover - depends on the test environment
    BENCHMARK_DEPENDENCIES = False
else:
    BENCHMARK_DEPENDENCIES = True
    from arboreal_gh import distance
    from arboreal_gh.analysis import TreeAnalysis
    from benchmarks.cluster_benchmark import (
        BenchmarkConfig,
        add_short_pendants,
        adjusted_rand_index,
        classical_mds,
        clustering_metrics,
        exact_k_cluster_labels,
        farthest_point_indices,
        generate_variants,
        main,
        pairwise_exact_matrix,
        random_binary_core,
    )


@unittest.skipUnless(
    BENCHMARK_DEPENDENCIES, "NumPy and SciPy are optional benchmark dependencies"
)
class ClusterBenchmarkTests(unittest.TestCase):
    def test_random_core_is_reduced_and_exactly_normalized(self):
        tree = random_binary_core(
            random.Random(13), leaf_count=7, target_diameter=Fraction(12)
        )

        self.assertEqual(TreeAnalysis(tree).diameter, 12)
        self.assertTrue(all(tree.degree(vertex) in (1, 3) for vertex in tree.vertices))
        self.assertEqual(sum(tree.degree(vertex) == 1 for vertex in tree.vertices), 7)

    def test_short_pendants_retain_core_with_bounded_distance(self):
        core = random_binary_core(
            random.Random(21), leaf_count=5, target_diameter=Fraction(10)
        )
        perturbed, lengths = add_short_pendants(
            core,
            random.Random(22),
            count=3,
            minimum_length=Fraction(1, 5),
            maximum_length=Fraction(3, 5),
        )

        self.assertEqual(len(lengths), 3)
        self.assertEqual(perturbed.vertex_count, core.vertex_count + 6)
        self.assertEqual(perturbed.edge_count, core.edge_count + 6)
        self.assertLessEqual(distance(core, perturbed), max(lengths))

    def test_pairwise_matrix_and_maximin_selection(self):
        trees = [
            random_binary_core(
                random.Random(seed), leaf_count=4, target_diameter=Fraction(8)
            )
            for seed in range(5)
        ]
        matrix = pairwise_exact_matrix(trees)
        selected = farthest_point_indices(matrix, 3)

        self.assertEqual(len(selected), 3)
        self.assertEqual(len(set(selected)), 3)
        for i in range(len(trees)):
            self.assertEqual(matrix[i][i], 0)
            for j in range(len(trees)):
                self.assertEqual(matrix[i][j], matrix[j][i])

    def test_variant_pendant_counts_follow_configured_range(self):
        core = random_binary_core(
            random.Random(31), leaf_count=4, target_diameter=Fraction(8)
        )
        config = BenchmarkConfig(
            seed=32,
            family_count=1,
            variants_per_family=6,
            candidate_pool_size=1,
            leaves_per_core=4,
            core_diameter=Fraction(8),
            pendant_count_min=3,
            pendant_count_max=5,
            pendant_min=Fraction(2, 3),
            pendant_max=Fraction(3, 2),
        )

        _, records = generate_variants([core], config)

        self.assertEqual([record.pendant_count for record in records], [3, 4, 5, 3, 4, 5])
        self.assertTrue(
            all(
                Fraction(2, 3) <= length <= Fraction(3, 2)
                for record in records
                for length in record.pendant_lengths
            )
        )

    def test_cmds_and_exact_k_single_linkage(self):
        matrix = [
            [Fraction(0), Fraction(1), Fraction(5), Fraction(6)],
            [Fraction(1), Fraction(0), Fraction(6), Fraction(5)],
            [Fraction(5), Fraction(6), Fraction(0), Fraction(1)],
            [Fraction(6), Fraction(5), Fraction(1), Fraction(0)],
        ]
        coordinates, eigenvalues, diagnostics = classical_mds(matrix)
        floating = np.asarray([[float(value) for value in row] for row in matrix])
        hierarchy = linkage(squareform(floating), method="single")
        labels = exact_k_cluster_labels(hierarchy, 4, 2)

        self.assertEqual(coordinates.shape, (4, 2))
        self.assertEqual(eigenvalues.shape, (4,))
        self.assertGreater(diagnostics["top_2_positive_share"], 0)
        self.assertEqual(len(set(labels)), 2)
        self.assertEqual(adjusted_rand_index([1, 1, 2, 2], labels), 1.0)

    def test_exact_family_copies_have_undefined_between_within_ratio(self):
        families = [1, 1, 2, 2]
        matrix = [[Fraction(a != b) for b in families] for a in families]

        metrics = clustering_metrics(matrix, families, families)

        self.assertEqual(metrics["within_family_mean"], 0)
        self.assertIsNone(metrics["between_to_within_mean_ratio"])

    def test_existing_output_is_rejected_before_running(self):
        with TemporaryDirectory() as output:
            saved_file = Path(output) / "distances_exact.csv"
            saved_file.write_text("saved matrix", encoding="utf-8")

            with self.assertRaisesRegex(SystemExit, "output already exists"):
                main(["--output", output])

            self.assertEqual(saved_file.read_text(encoding="utf-8"), "saved matrix")


if __name__ == "__main__":
    unittest.main()
