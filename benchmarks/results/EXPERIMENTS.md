# Saved clustering experiments

Both experiments use seed `20260829`, the same 30 candidate trees, and the same
10 maximin-selected cores of exact diameter 12. Each experiment contains 100
trees and the complete exact rational 100 by 100 distance matrix.

## Experiment 01: short pendants

- Directory: [`pendant_clusters_seed_20260829/`](pendant_clusters_seed_20260829/)
- Pendants per variant: 1--3
- Pendant length interval: `1/5`--`3/5`
- Maximum observed distance to the generating core: `3/5`
- 1-nearest-neighbor accuracy: 100%
- SLHC adjusted Rand index at 10 clusters: 1.000
- Exact-distance silhouette: 0.872076
- Strict pairwise gap: 3.059044

## Experiment 02: pronounced pendants

- Directory: [`experiment_02_pronounced_pendants_seed_20260829/`](experiment_02_pronounced_pendants_seed_20260829/)
- Interactive report: [`interactive_report.html`](experiment_02_pronounced_pendants_seed_20260829/interactive_report.html)
- Pendants per variant: 3--6
- Pendant length interval: `2/3`--`3/2`
- Maximum observed distance to the generating core: `3/2`
- 1-nearest-neighbor accuracy: 100%
- SLHC adjusted Rand index at 10 clusters: 1.000
- Exact-distance silhouette: 0.652235
- Strict pairwise gap: 2.159044

The second experiment increases the maximum pendant count from 3 to 6 and the
maximum pendant length from `3/5` to `3/2`, while keeping the cores fixed. The
classification remains perfect, but the lower silhouette and pairwise gap show
that the within-family clouds have spread substantially.

