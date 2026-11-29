# Pendant-perturbation clustering benchmark

- Trees: 100 (10 core families × 10 variants)
- Exact pairwise distances: 4950
- Core minimum separation: 3.65904 (1760/481)
- Maximum observed perturbation radius: 1.5 (3/2)
- Strict within/between pairwise gap: 2.15904
- 1-nearest-neighbor accuracy: 100.0%
- SLHC adjusted Rand index at k=10: 1.000000
- SLHC purity: 100.0%
- Mean silhouette using the exact distance matrix: 0.652235
- cMDS top-two share of positive spectrum: 30.9%
- cMDS negative-eigenvalue mass share: 0.1%
- Variant matrix time: 1195.703 s with 4 worker(s)

SLHC is computed directly from the distance matrix, not from the two-dimensional
cMDS embedding.  Core diameters were normalized before selection, so scale alone
cannot reveal the family.  Because the cores were deliberately selected by
maximin separation under the same metric, this is a controlled stability and
recovery benchmark rather than an unbiased natural-data classification test.
