"""Pendant-perturbation clustering benchmark for arboreal GH distance.

The benchmark deliberately separates *core selection* from *perturbation*:

1. Generate a pool of exact rational, reduced binary metric trees.
2. Normalize every candidate to the same diameter.
3. Select separated cores by farthest-point sampling in arboreal GH distance.
4. Add short pendant edges while retaining an isometric copy of each core.
5. Compute the exact all-pairs distance matrix and analyze it with classical
   multidimensional scaling (cMDS) and single-linkage clustering (SLHC).

NumPy, SciPy, and Matplotlib are benchmark-only dependencies.  The
``arboreal_gh`` library itself remains dependency-free.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import os
import random
import sys
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, dataclass
from fractions import Fraction
from pathlib import Path
from time import perf_counter
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

try:
    import numpy as np
    from scipy.cluster.hierarchy import dendrogram, linkage
    from scipy.spatial.distance import squareform
except ImportError as exc:  # pragma: no cover - environment-dependent error path
    raise SystemExit(
        "cluster_benchmark.py requires NumPy and SciPy; "
        "install the benchmark dependencies first"
    ) from exc

from arboreal_gh import WeightedTree, distance
from arboreal_gh.analysis import TreeAnalysis


DEFAULT_SEED = 20260829
DEFAULT_OUTPUT = Path("build/experiments/pendant_clusters")


@dataclass(frozen=True)
class VariantRecord:
    """Metadata accompanying one perturbed tree."""

    tree_id: str
    family: int
    variant: int
    pendant_count: int
    pendant_lengths: Tuple[Fraction, ...]


@dataclass(frozen=True)
class BenchmarkConfig:
    seed: int
    family_count: int
    variants_per_family: int
    candidate_pool_size: int
    leaves_per_core: int
    core_diameter: Fraction
    pendant_count_min: int
    pendant_count_max: int
    pendant_min: Fraction
    pendant_max: Fraction


def _edge_key(u: int, v: int) -> Tuple[int, int]:
    return (u, v) if u < v else (v, u)


def _weighted_tree_from_map(edges: Dict[Tuple[int, int], Fraction]) -> WeightedTree:
    rows = [(u, v, length) for (u, v), length in sorted(edges.items())]
    return WeightedTree(rows)


def random_binary_core(
    rng: random.Random,
    *,
    leaf_count: int,
    target_diameter: Fraction,
) -> WeightedTree:
    """Generate a reduced rational tree and normalize its diameter exactly.

    Starting with a three-arm star, each insertion splits an existing edge and
    adds a new leaf.  Thus every non-leaf vertex has degree three and no
    degree-two artifacts can encode a family label.
    """

    if leaf_count < 3:
        raise ValueError("leaf_count must be at least 3")
    if target_diameter <= 0:
        raise ValueError("target_diameter must be positive")

    edges: Dict[Tuple[int, int], Fraction] = {}
    for leaf in (1, 2, 3):
        edges[_edge_key(0, leaf)] = Fraction(rng.randint(3, 18), 2)

    next_vertex = 4
    split_ratios = (
        Fraction(1, 4),
        Fraction(1, 3),
        Fraction(2, 5),
        Fraction(1, 2),
        Fraction(3, 5),
        Fraction(2, 3),
        Fraction(3, 4),
    )
    for _ in range(leaf_count - 3):
        chosen = rng.choice(sorted(edges))
        old_length = edges.pop(chosen)
        branch_vertex = next_vertex
        leaf_vertex = next_vertex + 1
        next_vertex += 2
        ratio = rng.choice(split_ratios)
        u, v = chosen
        edges[_edge_key(u, branch_vertex)] = old_length * ratio
        edges[_edge_key(branch_vertex, v)] = old_length * (1 - ratio)
        edges[_edge_key(branch_vertex, leaf_vertex)] = Fraction(
            rng.randint(3, 18), 2
        )

    tree = _weighted_tree_from_map(edges)
    scale = target_diameter / TreeAnalysis(tree).diameter
    normalized = {
        edge: length * scale for edge, length in edges.items()
    }
    return _weighted_tree_from_map(normalized)


def add_short_pendants(
    core: WeightedTree,
    rng: random.Random,
    *,
    count: int,
    minimum_length: Fraction,
    maximum_length: Fraction,
) -> Tuple[WeightedTree, Tuple[Fraction, ...]]:
    """Attach pendants at exact interior points of the embedded core.

    The set ``core_edges`` is updated when an edge is split, but the newly
    added pendant is never an attachment target.  Consequently the result
    contains an isometric copy of the entire input core and every change is a
    genuine pendant perturbation of that copy.
    """

    if count < 1:
        raise ValueError("count must be positive")
    if minimum_length <= 0 or maximum_length < minimum_length:
        raise ValueError("invalid pendant length interval")

    edges = {
        _edge_key(int(u), int(v)): length for u, v, length in core.edges
    }
    core_edges = set(edges)
    next_vertex = max(int(vertex) for vertex in core.vertices) + 1
    split_ratios = (
        Fraction(1, 3),
        Fraction(2, 5),
        Fraction(1, 2),
        Fraction(3, 5),
        Fraction(2, 3),
    )
    # Sample on a shared exact grid, including both endpoints.
    grid_denominator = 30
    low_tick = math.ceil(minimum_length * grid_denominator)
    high_tick = math.floor(maximum_length * grid_denominator)
    if low_tick > high_tick:
        raise ValueError("pendant interval contains no points on the 1/30 grid")

    pendant_lengths: List[Fraction] = []
    for _ in range(count):
        chosen = rng.choice(sorted(core_edges))
        old_length = edges.pop(chosen)
        core_edges.remove(chosen)
        joint = next_vertex
        leaf = next_vertex + 1
        next_vertex += 2
        ratio = rng.choice(split_ratios)
        u, v = chosen
        first = _edge_key(u, joint)
        second = _edge_key(joint, v)
        pendant = _edge_key(joint, leaf)
        edges[first] = old_length * ratio
        edges[second] = old_length * (1 - ratio)
        core_edges.update((first, second))
        pendant_length = Fraction(rng.randint(low_tick, high_tick), grid_denominator)
        edges[pendant] = pendant_length
        pendant_lengths.append(pendant_length)

    return _weighted_tree_from_map(edges), tuple(pendant_lengths)


def generate_candidate_cores(config: BenchmarkConfig) -> List[WeightedTree]:
    rng = random.Random(config.seed)
    return [
        random_binary_core(
            rng,
            leaf_count=config.leaves_per_core,
            target_diameter=config.core_diameter,
        )
        for _ in range(config.candidate_pool_size)
    ]


_WORKER_TREES: Sequence[WeightedTree] = ()


def _initialize_distance_worker(trees: Sequence[WeightedTree]) -> None:
    global _WORKER_TREES
    _WORKER_TREES = trees


def _distance_worker(pair: Tuple[int, int]) -> Tuple[int, int, Fraction]:
    i, j = pair
    return i, j, distance(_WORKER_TREES[i], _WORKER_TREES[j])


def pairwise_exact_matrix(
    trees: Sequence[WeightedTree],
    *,
    workers: int = 1,
    progress_label: Optional[str] = None,
) -> List[List[Fraction]]:
    """Compute a symmetric exact distance matrix, optionally in processes."""

    size = len(trees)
    matrix = [[Fraction(0) for _ in range(size)] for _ in range(size)]
    pairs = [(i, j) for i in range(size) for j in range(i + 1, size)]
    total = len(pairs)
    report_every = max(1, total // 20)

    def record(results: Iterable[Tuple[int, int, Fraction]]) -> None:
        for completed, (i, j, value) in enumerate(results, start=1):
            matrix[i][j] = value
            matrix[j][i] = value
            if progress_label and (completed % report_every == 0 or completed == total):
                print(
                    "{}: {}/{} pairs ({}%)".format(
                        progress_label, completed, total, 100 * completed // total
                    ),
                    flush=True,
                )

    if workers <= 1 or total == 0:
        record((i, j, distance(trees[i], trees[j])) for i, j in pairs)
    else:
        chunksize = max(1, total // (workers * 20))
        try:
            with ProcessPoolExecutor(
                max_workers=workers,
                initializer=_initialize_distance_worker,
                initargs=(trees,),
            ) as executor:
                record(executor.map(_distance_worker, pairs, chunksize=chunksize))
        except PermissionError:
            # Some restricted runners disallow the POSIX semaphores used by a
            # process pool.  Correctness does not depend on parallelism.
            if progress_label:
                print(
                    "{}: process workers unavailable; falling back to one worker".format(
                        progress_label
                    ),
                    flush=True,
                )
            matrix = [[Fraction(0) for _ in range(size)] for _ in range(size)]
            record((i, j, distance(trees[i], trees[j])) for i, j in pairs)
    return matrix


def farthest_point_indices(
    matrix: Sequence[Sequence[Fraction]], count: int
) -> List[int]:
    """Select a deterministic maximin subset, seeded by a farthest pair."""

    size = len(matrix)
    if count < 1 or count > size:
        raise ValueError("count must lie between 1 and the matrix size")
    if count == 1:
        return [0]

    first, second = max(
        ((i, j) for i in range(size) for j in range(i + 1, size)),
        key=lambda pair: (matrix[pair[0]][pair[1]], -pair[0], -pair[1]),
    )
    selected = [first, second]
    while len(selected) < count:
        remaining = [index for index in range(size) if index not in selected]
        chosen = max(
            remaining,
            key=lambda index: (
                min(matrix[index][other] for other in selected),
                -index,
            ),
        )
        selected.append(chosen)
    return selected[:count]


def generate_variants(
    cores: Sequence[WeightedTree], config: BenchmarkConfig
) -> Tuple[List[WeightedTree], List[VariantRecord]]:
    trees: List[WeightedTree] = []
    records: List[VariantRecord] = []
    for family, core in enumerate(cores):
        for variant in range(config.variants_per_family):
            # An independent seed prevents changes in an earlier family from
            # shifting the random stream for all later families.
            variant_seed = config.seed + 1_000_003 * (family + 1) + 9_973 * variant
            rng = random.Random(variant_seed)
            count_span = config.pendant_count_max - config.pendant_count_min + 1
            pendant_count = config.pendant_count_min + (variant % count_span)
            tree, lengths = add_short_pendants(
                core,
                rng,
                count=pendant_count,
                minimum_length=config.pendant_min,
                maximum_length=config.pendant_max,
            )
            tree_id = "F{:02d}-V{:02d}".format(family + 1, variant + 1)
            trees.append(tree)
            records.append(
                VariantRecord(
                    tree_id=tree_id,
                    family=family + 1,
                    variant=variant + 1,
                    pendant_count=pendant_count,
                    pendant_lengths=lengths,
                )
            )
    return trees, records


def classical_mds(
    distance_matrix: Sequence[Sequence[Fraction]], dimensions: int = 2
) -> Tuple[np.ndarray, np.ndarray, Dict[str, float]]:
    """Return cMDS coordinates, eigenvalues, and fidelity diagnostics."""

    values = np.asarray(
        [[float(value) for value in row] for row in distance_matrix], dtype=float
    )
    size = values.shape[0]
    # Double-center directly instead of multiplying by dense centering
    # matrices.  Besides doing less work, this avoids spurious BLAS overflow
    # warnings observed after multiprocessing on some macOS NumPy builds.
    squared = values * values
    row_means = squared.mean(axis=1, keepdims=True)
    column_means = squared.mean(axis=0, keepdims=True)
    gram = -0.5 * (squared - row_means - column_means + squared.mean())
    eigenvalues, eigenvectors = np.linalg.eigh(gram)
    order = np.argsort(eigenvalues)[::-1]
    eigenvalues = eigenvalues[order]
    eigenvectors = eigenvectors[:, order]
    positive = np.maximum(eigenvalues[:dimensions], 0.0)
    coordinates = eigenvectors[:, :dimensions] * np.sqrt(positive)

    positive_sum = float(eigenvalues[eigenvalues > 0].sum())
    negative_sum = float(-eigenvalues[eigenvalues < 0].sum())
    total_magnitude = positive_sum + negative_sum
    diagnostics = {
        "top_2_positive_share": (
            float(positive.sum() / positive_sum) if positive_sum else 0.0
        ),
        "negative_eigenvalue_mass_share": max(
            0.0, negative_sum / total_magnitude if total_magnitude else 0.0
        ),
        "positive_eigenvalue_count": int(np.count_nonzero(eigenvalues > 1e-10)),
        "negative_eigenvalue_count": int(np.count_nonzero(eigenvalues < -1e-10)),
    }
    return coordinates, eigenvalues, diagnostics


def exact_k_cluster_labels(linkage_matrix: np.ndarray, size: int, k: int) -> np.ndarray:
    """Cut the first ``size-k`` linkage merges to obtain exactly ``k`` groups."""

    if k < 1 or k > size:
        raise ValueError("k must lie between 1 and size")
    members: Dict[int, List[int]] = {index: [index] for index in range(size)}
    for merge_index, row in enumerate(linkage_matrix):
        left, right = int(row[0]), int(row[1])
        members[size + merge_index] = members[left] + members[right]

    parent = list(range(size))

    def find(item: int) -> int:
        while parent[item] != item:
            parent[item] = parent[parent[item]]
            item = parent[item]
        return item

    def union(left: int, right: int) -> None:
        left_root = find(left)
        right_root = find(right)
        if left_root != right_root:
            parent[right_root] = left_root

    for row in linkage_matrix[: size - k]:
        leaves = members[int(row[0])] + members[int(row[1])]
        anchor = leaves[0]
        for leaf in leaves[1:]:
            union(anchor, leaf)

    roots: Dict[int, int] = {}
    labels = np.empty(size, dtype=int)
    for index in range(size):
        root = find(index)
        if root not in roots:
            roots[root] = len(roots) + 1
        labels[index] = roots[root]
    return labels


def adjusted_rand_index(truth: Sequence[int], predicted: Sequence[int]) -> float:
    """Compute the adjusted Rand index without a scikit-learn dependency."""

    if len(truth) != len(predicted):
        raise ValueError("label sequences must have equal length")
    contingency: Dict[Tuple[int, int], int] = Counter(zip(truth, predicted))
    truth_counts = Counter(truth)
    predicted_counts = Counter(predicted)

    def choose_two(value: int) -> int:
        return value * (value - 1) // 2

    sum_cells = sum(choose_two(value) for value in contingency.values())
    sum_truth = sum(choose_two(value) for value in truth_counts.values())
    sum_predicted = sum(choose_two(value) for value in predicted_counts.values())
    total_pairs = choose_two(len(truth))
    if total_pairs == 0:
        return 1.0
    expected = sum_truth * sum_predicted / total_pairs
    maximum = 0.5 * (sum_truth + sum_predicted)
    if maximum == expected:
        return 1.0
    return (sum_cells - expected) / (maximum - expected)


def clustering_metrics(
    matrix: Sequence[Sequence[Fraction]],
    truth: Sequence[int],
    predicted: Sequence[int],
) -> Dict[str, Optional[float]]:
    size = len(matrix)
    within: List[Fraction] = []
    between: List[Fraction] = []
    for i in range(size):
        for j in range(i + 1, size):
            (within if truth[i] == truth[j] else between).append(matrix[i][j])

    nearest_correct = 0
    nearest_tie_correct = 0
    silhouettes = []
    family_members: Dict[int, List[int]] = defaultdict(list)
    for index, family in enumerate(truth):
        family_members[family].append(index)

    for i in range(size):
        others = [j for j in range(size) if j != i]
        nearest_value = min(matrix[i][j] for j in others)
        tied = [j for j in others if matrix[i][j] == nearest_value]
        nearest_correct += int(truth[tied[0]] == truth[i])
        nearest_tie_correct += int(any(truth[j] == truth[i] for j in tied))

        same = [j for j in family_members[truth[i]] if j != i]
        a = sum(float(matrix[i][j]) for j in same) / len(same) if same else 0.0
        b = min(
            sum(float(matrix[i][j]) for j in members) / len(members)
            for family, members in family_members.items()
            if family != truth[i]
        )
        silhouettes.append((b - a) / max(a, b) if max(a, b) else 0.0)

    cluster_members: Dict[int, List[int]] = defaultdict(list)
    for index, label in enumerate(predicted):
        cluster_members[int(label)].append(index)
    purity_count = sum(
        max(Counter(truth[index] for index in members).values())
        for members in cluster_members.values()
    )
    within_mean = float(np.mean([float(value) for value in within]))
    between_mean = float(np.mean([float(value) for value in between]))

    return {
        "adjusted_rand_index": adjusted_rand_index(truth, predicted),
        "cluster_purity": purity_count / size,
        "one_nearest_neighbor_accuracy": nearest_correct / size,
        "tie_aware_one_nearest_neighbor_accuracy": nearest_tie_correct / size,
        "mean_silhouette": float(np.mean(silhouettes)),
        "within_family_mean": within_mean,
        "within_family_max": float(max(within)),
        "between_family_mean": between_mean,
        "between_family_min": float(min(between)),
        "between_to_within_mean_ratio": between_mean / within_mean if within_mean else None,
        "strict_pairwise_gap": float(min(between) - max(within)),
        "predicted_cluster_count": len(cluster_members),
    }


def _fraction_text(value: Fraction) -> str:
    return str(value.numerator) if value.denominator == 1 else str(value)


def _json_tree(tree: WeightedTree) -> Dict[str, object]:
    return {
        "vertices": list(tree.vertices),
        "edges": [
            [u, v, _fraction_text(length)] for u, v, length in tree.edges
        ],
    }


def _write_matrix_csv(
    path: Path,
    ids: Sequence[str],
    matrix: Sequence[Sequence[Fraction]],
    *,
    exact: bool,
) -> None:
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["tree_id", *ids])
        for tree_id, row in zip(ids, matrix):
            values = [
                _fraction_text(value) if exact else "{:.12g}".format(float(value))
                for value in row
            ]
            writer.writerow([tree_id, *values])


def _write_outputs(
    output: Path,
    config: BenchmarkConfig,
    candidate_indices: Sequence[int],
    cores: Sequence[WeightedTree],
    variants: Sequence[WeightedTree],
    records: Sequence[VariantRecord],
    matrix: Sequence[Sequence[Fraction]],
    coordinates: np.ndarray,
    eigenvalues: np.ndarray,
    linkage_matrix: np.ndarray,
    cluster_labels: np.ndarray,
    metrics: Dict[str, object],
) -> None:
    output.mkdir(parents=True, exist_ok=False)
    ids = [record.tree_id for record in records]
    _write_matrix_csv(output / "distances_exact.csv", ids, matrix, exact=True)
    _write_matrix_csv(output / "distances_float.csv", ids, matrix, exact=False)

    with (output / "embedding.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(
            ["tree_id", "family", "variant", "cmds_1", "cmds_2", "slhc_cluster"]
        )
        for record, point, cluster in zip(records, coordinates, cluster_labels):
            writer.writerow(
                [
                    record.tree_id,
                    record.family,
                    record.variant,
                    "{:.12g}".format(point[0]),
                    "{:.12g}".format(point[1]),
                    int(cluster),
                ]
            )

    with (output / "linkage.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["left", "right", "distance", "count"])
        for left, right, value, count in linkage_matrix:
            writer.writerow([int(left), int(right), "{:.12g}".format(value), int(count)])

    config_json = asdict(config)
    for key in ("core_diameter", "pendant_min", "pendant_max"):
        config_json[key] = _fraction_text(config_json[key])
    dataset = {
        "config": config_json,
        "selected_candidate_indices": list(candidate_indices),
        "cores": [
            {
                "family": family + 1,
                "source_candidate": candidate_indices[family],
                "tree": _json_tree(core),
            }
            for family, core in enumerate(cores)
        ],
        "variants": [
            {
                **asdict(record),
                "pendant_lengths": [
                    _fraction_text(value) for value in record.pendant_lengths
                ],
                "tree": _json_tree(tree),
            }
            for record, tree in zip(records, variants)
        ],
    }
    (output / "dataset.json").write_text(
        json.dumps(dataset, indent=2) + "\n", encoding="utf-8"
    )

    visualization_data = {
        "points": [
            {
                "id": record.tree_id,
                "family": record.family,
                "variant": record.variant,
                "pendants": record.pendant_count,
                "x": float(point[0]),
                "y": float(point[1]),
                "cluster": int(cluster),
            }
            for record, point, cluster in zip(records, coordinates, cluster_labels)
        ],
        "linkage": [
            {
                "left": int(row[0]),
                "right": int(row[1]),
                "distance": float(row[2]),
                "count": int(row[3]),
            }
            for row in linkage_matrix
        ],
        "metrics": metrics,
    }
    (output / "visualization.json").write_text(
        json.dumps(visualization_data, indent=2) + "\n", encoding="utf-8"
    )
    (output / "metrics.json").write_text(
        json.dumps(metrics, indent=2) + "\n", encoding="utf-8"
    )
    (output / "eigenvalues.json").write_text(
        json.dumps([float(value) for value in eigenvalues], indent=2) + "\n",
        encoding="utf-8",
    )


def _write_static_plot(
    output: Path,
    records: Sequence[VariantRecord],
    coordinates: np.ndarray,
    linkage_matrix: np.ndarray,
) -> None:
    try:
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError as exc:  # pragma: no cover - environment-dependent error path
        raise SystemExit(
            "static plot generation requires Matplotlib; use --skip-plot to omit it"
        ) from exc

    figure, axes = plt.subplots(1, 2, figsize=(13, 5.4), constrained_layout=True)
    colors = plt.get_cmap("tab10")
    markers = ("o", "s", "^", "D", "P", "X", "v", "<", ">", "h")
    families = sorted({record.family for record in records})
    for family in families:
        indices = [index for index, record in enumerate(records) if record.family == family]
        axes[0].scatter(
            coordinates[indices, 0],
            coordinates[indices, 1],
            label="F{:02d}".format(family),
            color=colors((family - 1) % 10),
            marker=markers[(family - 1) % len(markers)],
            s=34,
        )
    axes[0].set_title("Classical MDS")
    axes[0].set_xlabel("cMDS coordinate 1")
    axes[0].set_ylabel("cMDS coordinate 2")
    axes[0].axhline(0, color="0.85", linewidth=0.7, zorder=0)
    axes[0].axvline(0, color="0.85", linewidth=0.7, zorder=0)
    axes[0].legend(ncols=2, fontsize=8, frameon=False)

    hierarchy = dendrogram(
        linkage_matrix,
        ax=axes[1],
        no_labels=True,
        color_threshold=0,
        above_threshold_color="0.45",
    )
    leaf_order = hierarchy["leaves"]
    for position, leaf_index in enumerate(leaf_order):
        family = records[leaf_index].family
        axes[1].scatter(
            5 + 10 * position,
            0,
            color=colors((family - 1) % 10),
            marker=markers[(family - 1) % len(markers)],
            s=15,
            clip_on=False,
            zorder=3,
        )
    axes[1].set_title("Single-linkage hierarchy")
    axes[1].set_xlabel("Trees (leaf marks show true family)")
    axes[1].set_ylabel("Merge distance")
    figure.suptitle("Pendant-perturbation recovery with exact arboreal GH distance")
    figure.savefig(output / "overview.png", dpi=180)
    plt.close(figure)


def run(config: BenchmarkConfig, *, output: Path, workers: int, skip_plot: bool) -> None:
    if output.exists():
        raise ValueError("output already exists; choose a new --output path: {}".format(output))
    if config.family_count < 2:
        raise ValueError("family_count must be at least 2")
    if config.variants_per_family < 2:
        raise ValueError("variants_per_family must be at least 2")
    if config.candidate_pool_size < config.family_count:
        raise ValueError("candidate_pool_size must be at least family_count")
    if config.pendant_count_min < 1:
        raise ValueError("pendant_count_min must be positive")
    if config.pendant_count_max < config.pendant_count_min:
        raise ValueError("pendant_count_max must be at least pendant_count_min")
    if config.pendant_min <= 0:
        raise ValueError("pendant_min must be positive")
    if config.pendant_max < config.pendant_min:
        raise ValueError("pendant_max must be at least pendant_min")

    total_started = perf_counter()
    candidates = generate_candidate_cores(config)
    candidate_started = perf_counter()
    candidate_matrix = pairwise_exact_matrix(
        candidates, workers=workers, progress_label="candidate cores"
    )
    candidate_seconds = perf_counter() - candidate_started
    selected_indices = farthest_point_indices(candidate_matrix, config.family_count)
    cores = [candidates[index] for index in selected_indices]

    core_matrix = [
        [candidate_matrix[i][j] for j in selected_indices]
        for i in selected_indices
    ]
    core_distances = [
        core_matrix[i][j]
        for i in range(config.family_count)
        for j in range(i + 1, config.family_count)
    ]
    variants, records = generate_variants(cores, config)

    matrix_started = perf_counter()
    matrix = pairwise_exact_matrix(
        variants, workers=workers, progress_label="variant matrix"
    )
    matrix_seconds = perf_counter() - matrix_started

    own_core_distances = [
        distance(tree, cores[record.family - 1])
        for tree, record in zip(variants, records)
    ]
    coordinates, eigenvalues, mds_metrics = classical_mds(matrix)
    floating = np.asarray([[float(value) for value in row] for row in matrix])
    linkage_matrix = linkage(
        squareform(floating, checks=True), method="single", optimal_ordering=True
    )
    cluster_labels = exact_k_cluster_labels(
        linkage_matrix, len(variants), config.family_count
    )
    truth = [record.family for record in records]
    recovery = clustering_metrics(matrix, truth, cluster_labels)

    core_min = min(core_distances)
    perturbation_max = max(own_core_distances)
    total_seconds = perf_counter() - total_started
    metrics: Dict[str, object] = {
        "tree_count": len(variants),
        "pair_count": len(variants) * (len(variants) - 1) // 2,
        "family_count": config.family_count,
        "variants_per_family": config.variants_per_family,
        "core_min_distance_exact": _fraction_text(core_min),
        "core_min_distance": float(core_min),
        "max_distance_to_own_core_exact": _fraction_text(perturbation_max),
        "max_distance_to_own_core": float(perturbation_max),
        "triangle_inequality_margin_exact": _fraction_text(
            core_min - 2 * perturbation_max
        ),
        "triangle_inequality_margin": float(core_min - 2 * perturbation_max),
        **recovery,
        **mds_metrics,
        "candidate_matrix_seconds": candidate_seconds,
        "variant_matrix_seconds": matrix_seconds,
        "total_seconds": total_seconds,
        "workers": workers,
    }

    _write_outputs(
        output,
        config,
        selected_indices,
        cores,
        variants,
        records,
        matrix,
        coordinates,
        eigenvalues,
        linkage_matrix,
        cluster_labels,
        metrics,
    )
    if not skip_plot:
        _write_static_plot(output, records, coordinates, linkage_matrix)

    summary = """# Pendant-perturbation clustering benchmark

- Trees: {tree_count} ({family_count} core families × {variants} variants)
- Exact pairwise distances: {pair_count}
- Core minimum separation: {core_min:.6g} ({core_min_exact})
- Maximum observed perturbation radius: {radius:.6g} ({radius_exact})
- Strict within/between pairwise gap: {gap:.6g}
- 1-nearest-neighbor accuracy: {nn:.1%}
- SLHC adjusted Rand index at k={family_count}: {ari:.6f}
- SLHC purity: {purity:.1%}
- Mean silhouette using the exact distance matrix: {silhouette:.6f}
- cMDS top-two share of positive spectrum: {cmds:.1%}
- cMDS negative-eigenvalue mass share: {negative:.1%}
- Variant matrix time: {matrix_seconds:.3f} s with {workers} worker(s)

SLHC is computed directly from the distance matrix, not from the two-dimensional
cMDS embedding.  Core diameters were normalized before selection, so scale alone
cannot reveal the family.  Because the cores were deliberately selected by
maximin separation under the same metric, this is a controlled stability and
recovery benchmark rather than an unbiased natural-data classification test.
""".format(
        tree_count=metrics["tree_count"],
        family_count=config.family_count,
        variants=config.variants_per_family,
        pair_count=metrics["pair_count"],
        core_min=metrics["core_min_distance"],
        core_min_exact=metrics["core_min_distance_exact"],
        radius=metrics["max_distance_to_own_core"],
        radius_exact=metrics["max_distance_to_own_core_exact"],
        gap=metrics["strict_pairwise_gap"],
        nn=metrics["one_nearest_neighbor_accuracy"],
        ari=metrics["adjusted_rand_index"],
        purity=metrics["cluster_purity"],
        silhouette=metrics["mean_silhouette"],
        cmds=metrics["top_2_positive_share"],
        negative=metrics["negative_eigenvalue_mass_share"],
        matrix_seconds=metrics["variant_matrix_seconds"],
        workers=workers,
    )
    (output / "SUMMARY.md").write_text(summary, encoding="utf-8")
    print(summary)
    print("results written to {}".format(output.resolve()))


def parse_fraction(text: str) -> Fraction:
    try:
        return Fraction(text)
    except (ValueError, ZeroDivisionError) as exc:
        raise argparse.ArgumentTypeError("expected an exact rational value") from exc


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    parser.add_argument("--families", type=int, default=10)
    parser.add_argument("--variants", type=int, default=10)
    parser.add_argument("--candidate-pool", type=int, default=30)
    parser.add_argument("--leaves", type=int, default=7)
    parser.add_argument("--core-diameter", type=parse_fraction, default=Fraction(12))
    parser.add_argument("--pendant-count-min", type=int, default=1)
    parser.add_argument("--pendant-count-max", type=int, default=3)
    parser.add_argument("--pendant-min", type=parse_fraction, default=Fraction(1, 5))
    parser.add_argument("--pendant-max", type=parse_fraction, default=Fraction(3, 5))
    parser.add_argument(
        "--workers", type=int, default=min(4, os.cpu_count() or 1)
    )
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT, help="new directory for this run")
    parser.add_argument("--skip-plot", action="store_true")
    return parser


def main(argv: Optional[Sequence[str]] = None) -> None:
    arguments = build_parser().parse_args(argv)
    if arguments.workers < 1:
        raise SystemExit("--workers must be positive")
    config = BenchmarkConfig(
        seed=arguments.seed,
        family_count=arguments.families,
        variants_per_family=arguments.variants,
        candidate_pool_size=arguments.candidate_pool,
        leaves_per_core=arguments.leaves,
        core_diameter=arguments.core_diameter,
        pendant_count_min=arguments.pendant_count_min,
        pendant_count_max=arguments.pendant_count_max,
        pendant_min=arguments.pendant_min,
        pendant_max=arguments.pendant_max,
    )
    try:
        run(
            config,
            output=arguments.output,
            workers=arguments.workers,
            skip_plot=arguments.skip_plot,
        )
    except (ValueError, FileExistsError) as exc:
        raise SystemExit(str(exc)) from exc


if __name__ == "__main__":
    main(sys.argv[1:])
