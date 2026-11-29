# Pendant-perturbation clustering benchmark

## Question

If several finite metric trees share a common core and differ only by short
pendant additions, does the exact arboreal Gromov--Hausdorff distance keep those
trees together and separate them from variants of structurally different
cores?

The benchmark is a controlled stability and recovery experiment. It is not a
claim about classification on natural data: the cores are deliberately chosen
to be separated under the same metric being evaluated.

## Construction

The default run is deterministic (`--seed 20260829`) and has these blocks:

1. Generate 30 reduced rational binary metric trees with seven leaves. A tree
   is built by repeatedly splitting an edge and adding a leaf, so its vertices
   have degree one or three.
2. Rescale every candidate to exact diameter 12. This prevents overall scale
   from acting as a family label.
3. Compute candidate distances and select 10 cores by farthest-point sampling,
   initialized with the most distant pair.
4. For each core, generate 10 variants. Each variant adds one, two, or three
   pendants of length between `1/5` and `3/5`. Attachments split exact rational
   interior points of core edges. New pendants are not eligible as later
   attachment sites, so every variant contains an isometric copy of its core.
5. Compute all 4,950 distinct entries of the exact 100 by 100 distance matrix.

The variant-to-core distance is at most the longest added pendant. The run also
computes the observed perturbation radius and compares twice that radius with
the minimum core separation. A positive triangle-inequality margin is a useful
pre-analysis check, but does not by itself imply perfect pairwise separation.

## Analysis

Classical multidimensional scaling is applied to the squared distance matrix.
The two-dimensional plot is only a visualization. Since the distance need not
be Euclidean, the output reports both the fraction of the positive spectrum
captured by the first two axes and the mass of negative eigenvalues.

Single-linkage hierarchical clustering is performed directly on the full
distance matrix, never on the cMDS coordinates. The dendrogram is cut after the
first 90 merges to obtain exactly 10 clusters. Reported recovery measures are:

- adjusted Rand index and cluster purity at 10 clusters;
- leave-one-out 1-nearest-neighbor family accuracy;
- the silhouette computed from the original distance matrix;
- within-family and between-family means and extrema;
- the strict gap `minimum between - maximum within`.

Single linkage is sensitive to chaining, so it is a useful stringent test. A
single near-neighbor bridge can merge two families early even when the cMDS
view looks visually clean.

## Run and outputs

Install the benchmark dependencies from the repository root:

```bash
python3 -m pip install -e '.[benchmark]'
```

Reproduce both archived configurations in fresh output directories:

```bash
python3 -m benchmarks.cluster_benchmark --seed 20260829 --workers 4 \
  --output build/experiments/short-pendants

python3 -m benchmarks.cluster_benchmark --seed 20260829 --workers 4 \
  --pendant-count-min 3 --pendant-count-max 6 \
  --pendant-min 2/3 --pendant-max 3/2 \
  --output build/experiments/pronounced-pendants
```

Both commands use the same ten core trees and the same family labels. The
archived variants and exact matrices are the authoritative inputs and outputs
for comparing runs. Each run requires a fresh output directory. Without an
explicit `--output`, the script writes to `build/experiments/pendant_clusters`.
Local verification used Python 3.9.6, NumPy 2.0.2,
SciPy 1.13.1, and Matplotlib 3.9.4. The original run metadata records the seed,
parameters, and timing. Floating-point cMDS coordinates, linkage tie ordering,
figures, and timings can vary across environments.

Each results directory contains:

- `dataset.json`: exact core and variant tree definitions;
- `distances_exact.csv`: authoritative rational distance matrix;
- `distances_float.csv`: convenient numerical copy;
- `embedding.csv`: cMDS coordinates and the 10-cluster SLHC assignment;
- `linkage.csv`: SciPy linkage rows;
- `metrics.json` and `SUMMARY.md`: recovery and timing results;
- `eigenvalues.json`: the full cMDS spectrum;
- `visualization.json`: compact data for interactive plots;
- `overview.png`: static cMDS and dendrogram view.

Completed runs are indexed in
[`benchmarks/results/EXPERIMENTS.md`](../benchmarks/results/EXPERIMENTS.md).

Process workers accelerate the independent tree pairs. Restricted environments
that disallow process semaphores fall back automatically to a single worker.
The matrix values remain exact in either mode; NumPy floating-point conversion
occurs only after the matrix has been completed, for cMDS and clustering.

## Extensions

The next useful experiment is a difficulty curve: rerun the same cores while
increasing the maximum pendant length, and graph ARI, nearest-neighbor accuracy,
and the strict separation gap against perturbation scale. A second, less
favorable benchmark should choose cores independently of their arboreal GH
separation. Those additions distinguish local stability from performance on a
more natural, potentially overlapping population.
