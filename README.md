# Arboreal GH

Exact rooted and unrooted arboreal Gromov--Hausdorff distances for finite,
rationally weighted metric trees.

**[Open the hosted demo](https://ndag.github.io/dGH-T/)** ·
[See the exemplar trees](#exemplar-trees) ·
[Browse the saved experiments](benchmarks/results/EXPERIMENTS.md) ·
[Read the implementation notes](docs/implementation.md)

This repository is the software companion to *The Arboreal Gromov--Hausdorff
Distance* by **Facundo Mémoli, Saúl Rodríguez-Martín, and Zhengchao Wan**. It
implements the exact finite-tree algorithm developed in the paper's
**“Polynomial-Time Computation for Finite Trees”** section.

The core `arboreal-gh` package has no runtime dependencies and returns exact
`fractions.Fraction` values. Python 3.9 or newer is required.

## Quick start

### Install from source

```bash
git clone https://github.com/ndag/dGH-T.git
cd dGH-T
python3 -m pip install .
```

For an editable development install and the full test suite:

```bash
python3 -m pip install -e '.[benchmark]'
python3 -m unittest discover -v
```

### Command line

Tree inputs are JSON objects with an edge list and, optionally, an explicit
vertex list:

```json
{
  "vertices": ["a", "b", "c"],
  "edges": [
    ["a", "b", "3/2"],
    ["b", "c", "2"]
  ]
}
```

The vertex list is required for a singleton tree and otherwise optional.

```bash
$ arboreal-gh examples/tree_x.json examples/tree_y.json
3/2

$ arboreal-gh examples/tree_x.json examples/tree_y.json \
    --root-x '"center"' --root-y '0' --json
{"denominator": 2, "distance": "3/2", "mode": "rooted", "numerator": 3}
```

An interior root is supplied as a JSON object; its offset is measured from the
first endpoint:

```bash
arboreal-gh x.json y.json \
  --root-x '{"edge":["u","v"],"offset":"1/2"}' \
  --root-y '"root"'
```

### Python

```python
from fractions import Fraction

from arboreal_gh import EdgeRoot, WeightedTree, distance, rooted_distance

x = WeightedTree([
    ("center", "a", "3/2"),
    ("center", "b", 4),
    ("center", "c", Fraction(7, 3)),
])
y = WeightedTree([
    (0, 1, 2),
    (0, 2, 5),
])

unrooted = distance(x, y)                 # Fraction(3, 2)
pointed = rooted_distance(x, "center", y, 0)
interior_root = EdgeRoot("center", "a", "1/2")
```

Edge lengths and root offsets may be integers, `Fraction` objects, `Decimal`
objects, or exact strings such as `"3/2"` and `"0.125"`. Binary floating-point
inputs are rejected deliberately, and every edge length must be positive.

## What is implemented

The input trees remain immutable. A rooted recursive subtree is represented by
either a vertex with one excluded parent direction or an oriented edge with an
exact offset. Cancelling a common stem is therefore a constant-size state
update. At branching states, recursively computed distances form a cost matrix;
the code solves its linear bottleneck assignment by thresholding entries and
testing for a bipartite perfect matching. The unrooted calculation checks all
branch-vertex root pairs and the paper's closed-form common-segment candidate.

The public API provides:

- `distance(x, y)` for the unrooted distance;
- `rooted_distance(x, root_x, y, root_y)` for the rooted distance;
- `WeightedTree` and `EdgeRoot` for exact tree and root construction; and
- `RootedDistanceEngine` and `DistanceStats` for lower-level inspection.

See [the implementation notes](docs/implementation.md) for state invariants,
precomputed quantities, and the correspondence between the mathematics and
the code.

## Saved experiments

The repository includes two deterministic pendant-perturbation experiments.
Each begins with the same 30 candidate trees, normalizes every candidate core
to exact diameter 12, selects 10 separated cores by maximin sampling, and
creates 10 variants of each selected core. Every run therefore contains 100
trees and all 4,950 exact rational pairwise distances.

### Exemplar trees

One tree from every family, F01–F10. Each drawing shows variant V04 from the
pronounced-pendant experiment. Dark edges trace the generating core and
orange edges show the six added pendants. The diagrams are schematic.

[![Exemplar trees F01-V04 through F10-V04, with the six pendant edges highlighted for each family](docs/assets/tree-exemplars.png)](docs/assets/tree-exemplars.png)

[Explore all ten variants in each family](https://ndag.github.io/dGH-T/experiments/pronounced-pendants/).

### Results at a glance

The second experiment makes the perturbations visibly harder by increasing
both the number and length of the added pendants.

| Metric | Short pendants | Pronounced pendants |
|:--|--:|--:|
| Seed | `20260829` | `20260829` |
| Pendant schedule | 1--3, lengths `1/5`--`3/5` | 3--6, lengths `2/3`--`3/2` |
| Trees / core families | 100 / 10 | 100 / 10 |
| Exact pairwise distances | 4,950 | 4,950 |
| Core minimum separation | `1760/481` ≈ 3.6590 | `1760/481` ≈ 3.6590 |
| Maximum distance to own core | `3/5` = 0.6 | `3/2` = 1.5 |
| **Exact core-distance preservation** | **4,470 / 4,500 (99.3%)** | **3,959 / 4,500 (88.0%)** |
| Mean / maximum within-family distance | 0.5046 / 0.6000 | 1.3778 / 1.5000 |
| Mean / minimum between-family distance | 4.1885 / 3.6590 | 4.2122 / 3.6590 |
| Between/within mean ratio | 8.3004 | 3.0572 |
| Strict pairwise gap | 3.0590 | 2.1590 |
| 1-nearest-neighbor accuracy | 100% | 100% |
| Single-linkage ARI at 10 clusters | 1.000 | 1.000 |
| Single-linkage cluster purity | 100% | 100% |
| Exact-distance silhouette | 0.8721 | 0.6522 |
| cMDS top-two share of positive spectrum | 33.6% | 30.9% |
| cMDS negative-eigenvalue mass share | 0.0022% | 0.1379% |
| Total recorded run time (4 workers) | 421.9 s | 1,227.6 s |

**Exact core-distance preservation** counts cross-family variant pairs whose
exact distance equals the exact distance between their two generating cores.
There are 4,500 such pairs in each experiment. The counts above were verified
directly from each checked-in `dataset.json` and `distances_exact.csv`.

### Static previews

Click either preview for the full-resolution PNG.

<table>
  <thead>
    <tr>
      <th>Short pendants</th>
      <th>Pronounced pendants</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td>
        <a href="benchmarks/results/pendant_clusters_seed_20260829/overview.png">
          <img src="benchmarks/results/pendant_clusters_seed_20260829/overview.png" alt="cMDS and single-linkage overview for the short-pendant experiment" width="560">
        </a>
      </td>
      <td>
        <a href="benchmarks/results/experiment_02_pronounced_pendants_seed_20260829/overview.png">
          <img src="benchmarks/results/experiment_02_pronounced_pendants_seed_20260829/overview.png" alt="cMDS and single-linkage overview for the pronounced-pendant experiment" width="560">
        </a>
      </td>
    </tr>
  </tbody>
</table>

The cMDS panels are two-dimensional visualizations only. Clustering, nearest
neighbors, and silhouettes are computed from the full distance matrix.

### Result artifacts

Every checked-in result file is linked below. Start with each `SUMMARY.md` for
a human-readable record or `metrics.json` for the machine-readable metrics.

| Artifact | Short pendants | Pronounced pendants |
|:--|:--|:--|
| Human-readable summary | [`SUMMARY.md`](benchmarks/results/pendant_clusters_seed_20260829/SUMMARY.md) | [`SUMMARY.md`](benchmarks/results/experiment_02_pronounced_pendants_seed_20260829/SUMMARY.md) |
| Configuration, cores, and all generated trees | [`dataset.json`](benchmarks/results/pendant_clusters_seed_20260829/dataset.json) | [`dataset.json`](benchmarks/results/experiment_02_pronounced_pendants_seed_20260829/dataset.json) |
| Authoritative exact rational distance matrix | [`distances_exact.csv`](benchmarks/results/pendant_clusters_seed_20260829/distances_exact.csv) | [`distances_exact.csv`](benchmarks/results/experiment_02_pronounced_pendants_seed_20260829/distances_exact.csv) |
| Floating-point distance matrix | [`distances_float.csv`](benchmarks/results/pendant_clusters_seed_20260829/distances_float.csv) | [`distances_float.csv`](benchmarks/results/experiment_02_pronounced_pendants_seed_20260829/distances_float.csv) |
| cMDS coordinates and cluster assignments | [`embedding.csv`](benchmarks/results/pendant_clusters_seed_20260829/embedding.csv) | [`embedding.csv`](benchmarks/results/experiment_02_pronounced_pendants_seed_20260829/embedding.csv) |
| Single-linkage hierarchy | [`linkage.csv`](benchmarks/results/pendant_clusters_seed_20260829/linkage.csv) | [`linkage.csv`](benchmarks/results/experiment_02_pronounced_pendants_seed_20260829/linkage.csv) |
| Recovery, spectrum, and timing metrics | [`metrics.json`](benchmarks/results/pendant_clusters_seed_20260829/metrics.json) | [`metrics.json`](benchmarks/results/experiment_02_pronounced_pendants_seed_20260829/metrics.json) |
| Full cMDS spectrum | [`eigenvalues.json`](benchmarks/results/pendant_clusters_seed_20260829/eigenvalues.json) | [`eigenvalues.json`](benchmarks/results/experiment_02_pronounced_pendants_seed_20260829/eigenvalues.json) |
| Compact browser-visualization data | [`visualization.json`](benchmarks/results/pendant_clusters_seed_20260829/visualization.json) | [`visualization.json`](benchmarks/results/experiment_02_pronounced_pendants_seed_20260829/visualization.json) |
| Static cMDS + dendrogram overview | [`overview.png`](benchmarks/results/pendant_clusters_seed_20260829/overview.png) | [`overview.png`](benchmarks/results/experiment_02_pronounced_pendants_seed_20260829/overview.png) |
| Hosted interactive report | [Open short-pendant report](https://ndag.github.io/dGH-T/experiments/short-pendants/) | [Open pronounced-pendant report](https://ndag.github.io/dGH-T/experiments/pronounced-pendants/) |
| Standalone interactive report | — | [`interactive_report.html`](benchmarks/results/experiment_02_pronounced_pendants_seed_20260829/interactive_report.html) |

The [experiment index](benchmarks/results/EXPERIMENTS.md) and
[benchmark design notes](docs/clustering-benchmark.md) provide additional
context.

### Reproduce the benchmark

Install the benchmark dependencies and run both archived configurations:

```bash
python3 -m pip install -e '.[benchmark]'

# Experiment 1: short pendants
python3 -m benchmarks.cluster_benchmark --seed 20260829 --workers 4 \
  --output build/experiments/short-pendants

# Experiment 2: pronounced pendants
python3 -m benchmarks.cluster_benchmark --seed 20260829 --workers 4 \
  --pendant-count-min 3 --pendant-count-max 6 \
  --pendant-min 2/3 --pendant-max 3/2 \
  --output build/experiments/pronounced-pendants
```

Process workers accelerate independent tree pairs; environments that disallow
process semaphores fall back to one worker. Matrix entries remain exact either
way. Floating-point conversion begins only after the matrix is complete, for
cMDS and clustering. See the [benchmark documentation](docs/clustering-benchmark.md)
for the recorded verification environment and reproducibility details.

### Build the demo locally

The static site is generated entirely from the archived result artifacts; it
does not recompute tree distances. Build it into `_site` and serve it locally:

```bash
python3 benchmarks/build_report_data.py --build-site _site
python3 -m http.server --directory _site
```

Regenerate the exemplar gallery with `python3 -m benchmarks.plot_tree_exemplars`
after installing the benchmark dependencies.

Then open <http://localhost:8000/>.

## Scope and caveats

- The implementation compares finite, unlabeled metric trees. It does not
  reconstruct a tree from a distance matrix, compare cyclic graphs, preserve
  leaf labels, or approximate arbitrary compact real trees.
- The paper's polynomial bounds use a unit-cost real-arithmetic model. Exact
  rational numerators and denominators can grow, so wall-clock cost also
  depends on bit complexity and tree shape.
- The experiments are controlled stability and recovery tests, not natural-data
  classification benchmarks. Their cores were deliberately selected by
  maximin separation under the same distance being evaluated.
- Single-linkage recovery is computed directly from the complete distance
  matrix. The two-dimensional cMDS view can omit substantial positive-spectrum
  variation, and small negative eigenvalues confirm that the distances need
  not embed perfectly in Euclidean space.
- Recorded timings describe these saved runs and should not be treated as
  cross-machine performance benchmarks.

For a small core-only timing harness, run:

```bash
PYTHONPATH=src python3 benchmarks/benchmark.py --size 50
```

## Citation

If you use the implementation or experiments, cite the software using
[CITATION.cff](CITATION.cff) and credit the companion paper,
*The Arboreal Gromov--Hausdorff Distance*.
