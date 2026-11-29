# Implementation notes

This document maps the algorithm in “Polynomial-Time Computation for Finite
Trees” of *The Arboreal Gromov–Hausdorff Distance* to the reference
implementation. All lengths are exact `fractions.Fraction` values.

## Input model

`WeightedTree` validates a connected acyclic graph with positive rational edge
lengths and maps public vertex labels to dense internal indices. Degree-two
subdivision vertices are accepted directly: the distance is invariant under
their insertion, and retaining them preserves all public root labels.

`EdgeRoot(u, v, offset)` represents a distinguished point inside an edge.
Endpoint offsets normalize to full vertex roots. Reversing the edge and
replacing the offset by `length - offset` produces the same canonical state.

## Preprocessing

`TreeAnalysis` roots the combinatorial tree temporarily and performs two
iterative traversals. For every oriented edge `u -> v`, it stores:

- the greatest distance from `u` into the component beginning along `uv`;
- the number of edges in that directed component.

It also stores the two largest incident directed heights at each vertex. This
makes an excluded-parent height query constant-time. Separate iterative sweeps
find a weighted diameter path and the maximum distance from the tree to that
path, which is the segment radius used by the unrooted formula.

## Recursive state invariants

The production evaluator never constructs a recursive subtree explicitly.
`states.py` uses four immutable descriptors:

- `PointState`;
- `VertexState(v, excluded)`, retaining every direction except one;
- `DirectedState(u, v, remaining)`, retaining one edge direction;
- `TwoSidedState(u, v, offset)`, used for an initial interior root.

Normalized vertex states with zero retained directions become points. Those
with one direction become directed states. A directed state with zero remaining
edge length advances to the endpoint and becomes an excluded-parent vertex
state. Consequently, every normalized state has an unambiguous type determined
by its retained root degree.

## Rooted recurrence

`RootedDistanceEngine` implements the three cases from Algorithm 1:

1. If either state is a point, return the other state's height.
2. If both roots have degree one, subtract the shorter remaining edge piece
   from both states and continue.
3. Otherwise, decompose the higher-degree state into root branches, pad the
   lower-degree list with points, recursively fill the square cost matrix, and
   return its linear bottleneck assignment value.

State-pair results are memoized. Evaluation uses an explicit dependency stack,
not Python recursion, because a valid comb can contain more branch vertices
than Python's call-stack limit.

The bottleneck solver sorts the distinct costs and binary-searches the least
threshold whose allowed entries admit a bipartite perfect matching. The
matching search itself uses an iterative layered augmenting-path procedure.

## Unrooted reduction

`distance(X, Y)` reuses a single rooted engine for all pairs of degree-at-least
three vertices. Its second candidate is

```text
max(segment_radius(X),
    segment_radius(Y),
    abs(diameter(X) - diameter(Y)) / 2).
```

The smaller of the branch-root and common-segment candidates is returned. If
one tree has no branch vertex, only the segment candidate is needed.

## Verification strategy

`tests/naive_oracle.py` is intentionally independent of the optimized state
representation. It physically deletes every cancelled stem, creates every
branch tree, and enumerates all permutations. Random tiny rational instances
are compared against it.

The remaining suite checks analytic cases, bottleneck matrices against direct
permutation enumeration, directed preprocessing tables, symmetry, scaling,
triangle inequalities, relabeling and subdivision invariance, interior roots,
long paths, tied high-degree stars, and deep combs.

## Complexity qualification

The source paper gives unit-cost real-arithmetic estimates. This implementation
preserves the constant-size state transitions needed by that analysis, but it
does not claim a bit-complexity bound for growing rational numerators and
denominators. Runtime therefore depends on tree shape, maximum degree, and the
representation sizes of intermediate rational values.
