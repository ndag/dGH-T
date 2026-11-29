#!/usr/bin/env python3
"""Render the ten pronounced-pendant V04 exemplars as a schematic gallery.

The archived edge lengths are intentionally not used as drawing lengths.  An
equal-leaf radial layout preserves the exact graph topology while guaranteeing
that every edge remains visible, including edges whose rational metric length
is very small.
"""

from __future__ import annotations

import argparse
import json
import os
import tempfile
from collections import defaultdict
from pathlib import Path
from typing import Dict, Iterable, List, Mapping, MutableMapping, Optional, Sequence, Set, Tuple


REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DATASET = (
    REPOSITORY_ROOT
    / "benchmarks"
    / "results"
    / "experiment_02_pronounced_pendants_seed_20260829"
    / "dataset.json"
)
DEFAULT_OUTPUT = REPOSITORY_ROOT / "docs" / "assets" / "tree-exemplars.png"

CORE_COLOR = "#3F4850"
ACCENT_COLOR = "#D65332"
NODE_FILL = "#FCFCFA"
PANEL_COLOR = "#FFFFFF"
DIVIDER_COLOR = "#E7E9E7"


Vertex = int
Edge = Tuple[Vertex, Vertex, str]
Point = Tuple[float, float]


def _configure_matplotlib() -> None:
    cache_directory = Path(tempfile.gettempdir()) / "dgh-t-matplotlib"
    cache_directory.mkdir(parents=True, exist_ok=True)
    os.environ.setdefault("MPLCONFIGDIR", str(cache_directory))


def _adjacency(edges: Iterable[Edge]) -> Dict[Vertex, List[Vertex]]:
    adjacency: MutableMapping[Vertex, List[Vertex]] = defaultdict(list)
    for left, right, _ in edges:
        adjacency[left].append(right)
        adjacency[right].append(left)
    return {vertex: sorted(neighbors) for vertex, neighbors in adjacency.items()}


def _tree_center(adjacency: Mapping[Vertex, Sequence[Vertex]]) -> Vertex:
    """Return a deterministic graph center by iteratively peeling leaves."""

    remaining = set(adjacency)
    degree = {vertex: len(neighbors) for vertex, neighbors in adjacency.items()}
    frontier = sorted(vertex for vertex, value in degree.items() if value <= 1)
    while len(remaining) > 2:
        next_frontier: Set[Vertex] = set()
        for leaf in frontier:
            if leaf not in remaining:
                continue
            remaining.remove(leaf)
            for neighbor in adjacency[leaf]:
                if neighbor in remaining:
                    degree[neighbor] -= 1
                    if degree[neighbor] == 1:
                        next_frontier.add(neighbor)
        frontier = sorted(next_frontier)
    if not remaining:
        raise ValueError("tree has no center")
    return min(remaining)


def _rooted_children(
    adjacency: Mapping[Vertex, Sequence[Vertex]],
    root: Vertex,
) -> Dict[Vertex, List[Vertex]]:
    children: Dict[Vertex, List[Vertex]] = {vertex: [] for vertex in adjacency}

    def visit(vertex: Vertex, parent: Optional[Vertex]) -> None:
        for neighbor in adjacency[vertex]:
            if neighbor == parent:
                continue
            children[vertex].append(neighbor)
            visit(neighbor, vertex)

    visit(root, None)

    minimum_leaf: Dict[Vertex, Vertex] = {}

    def descendant_minimum(vertex: Vertex) -> Vertex:
        if not children[vertex]:
            minimum_leaf[vertex] = vertex
        else:
            minimum_leaf[vertex] = min(descendant_minimum(child) for child in children[vertex])
            children[vertex].sort(key=lambda child: (minimum_leaf[child], child))
        return minimum_leaf[vertex]

    descendant_minimum(root)
    return children


def schematic_layout(edges: Sequence[Edge]) -> Dict[Vertex, Point]:
    """Lay out an unrooted tree radially with all leaves on the perimeter."""

    import math

    adjacency = _adjacency(edges)
    root = _tree_center(adjacency)
    children = _rooted_children(adjacency, root)

    leaf_order: List[Vertex] = []

    def collect_leaves(vertex: Vertex) -> None:
        if not children[vertex]:
            leaf_order.append(vertex)
            return
        for child in children[vertex]:
            collect_leaves(child)

    collect_leaves(root)
    leaf_index = {vertex: index for index, vertex in enumerate(leaf_order)}
    height: Dict[Vertex, int] = {}
    mean_index: Dict[Vertex, float] = {}
    leaf_count: Dict[Vertex, int] = {}

    def summarize(vertex: Vertex) -> None:
        if not children[vertex]:
            height[vertex] = 0
            mean_index[vertex] = float(leaf_index[vertex])
            leaf_count[vertex] = 1
            return
        for child in children[vertex]:
            summarize(child)
        height[vertex] = 1 + max(height[child] for child in children[vertex])
        leaf_count[vertex] = sum(leaf_count[child] for child in children[vertex])
        mean_index[vertex] = sum(
            mean_index[child] * leaf_count[child] for child in children[vertex]
        ) / leaf_count[vertex]

    summarize(root)
    tree_height = max(1, height[root])
    leaf_total = len(leaf_order)
    points: Dict[Vertex, Point] = {}
    for vertex in adjacency:
        if vertex == root:
            points[vertex] = (0.0, 0.0)
            continue
        angle = 2.0 * math.pi * (mean_index[vertex] + 0.5) / leaf_total + math.pi / 2.0
        radius = 1.0 - height[vertex] / tree_height
        points[vertex] = (radius * math.cos(angle), radius * math.sin(angle))
    return points


def _validate_tree(
    vertices: Sequence[Vertex],
    edges: Sequence[Edge],
    pendant_leaves: Set[Vertex],
) -> None:
    if len(edges) != len(vertices) - 1:
        raise ValueError("exemplar is not a tree: |E| != |V| - 1")
    adjacency = _adjacency(edges)
    visited: Set[Vertex] = set()
    stack = [vertices[0]]
    while stack:
        vertex = stack.pop()
        if vertex in visited:
            continue
        visited.add(vertex)
        stack.extend(adjacency[vertex])
    if visited != set(vertices):
        raise ValueError("exemplar tree is disconnected")
    if len(pendant_leaves) != 6:
        raise ValueError("V04 exemplar must contain exactly six added pendant leaves")


def _select_exemplars(dataset: Mapping[str, object]) -> List[Dict[str, object]]:
    cores = dataset["cores"]
    variants = dataset["variants"]
    core_vertices = {
        int(row["family"]): set(int(vertex) for vertex in row["tree"]["vertices"])
        for row in cores
    }
    selected = [row for row in variants if int(row["variant"]) == 4]
    selected.sort(key=lambda row: int(row["family"]))
    if [int(row["family"]) for row in selected] != list(range(1, 11)):
        raise ValueError("dataset must contain V04 for each family F01-F10")

    exemplars: List[Dict[str, object]] = []
    for row in selected:
        family = int(row["family"])
        tree = row["tree"]
        edges = [(int(left), int(right), str(length)) for left, right, length in tree["edges"]]
        adjacency = _adjacency(edges)
        added_vertices = set(int(vertex) for vertex in tree["vertices"]) - core_vertices[family]
        pendant_leaves = {
            vertex for vertex in added_vertices if len(adjacency[vertex]) == 1
        }
        _validate_tree(tree["vertices"], edges, pendant_leaves)
        exemplars.append(
            {
                "tree_id": str(row["tree_id"]),
                "vertices": [int(vertex) for vertex in tree["vertices"]],
                "edges": edges,
                "pendant_leaves": pendant_leaves,
            }
        )
    return exemplars


def render_gallery(dataset_path: Path, output_path: Path, dpi: int) -> None:
    _configure_matplotlib()
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.collections import LineCollection

    dataset = json.loads(dataset_path.read_text(encoding="utf-8"))
    exemplars = _select_exemplars(dataset)

    plt.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "font.size": 10,
            "axes.titleweight": "semibold",
            "savefig.facecolor": PANEL_COLOR,
        }
    )
    figure, axes = plt.subplots(2, 5, figsize=(15, 6.1), facecolor=PANEL_COLOR)
    figure.subplots_adjust(left=0.018, right=0.992, bottom=0.025, top=0.965, wspace=0.055, hspace=0.16)

    for axis, exemplar in zip(axes.flat, exemplars):
        edges = exemplar["edges"]
        pendant_leaves = exemplar["pendant_leaves"]
        points = schematic_layout(edges)
        accent_segments = []
        core_segments = []
        for left, right, _ in edges:
            segment = [points[left], points[right]]
            if left in pendant_leaves or right in pendant_leaves:
                accent_segments.append(segment)
            else:
                core_segments.append(segment)

        core_lines = LineCollection(
            core_segments,
            colors=CORE_COLOR,
            linewidths=1.65,
            capstyle="round",
            joinstyle="round",
            zorder=1,
        )
        accent_lines = LineCollection(
            accent_segments,
            colors=ACCENT_COLOR,
            linewidths=2.25,
            capstyle="round",
            joinstyle="round",
            zorder=2,
        )
        axis.add_collection(core_lines)
        axis.add_collection(accent_lines)

        adjacency = _adjacency(edges)
        internal = [vertex for vertex, neighbors in adjacency.items() if len(neighbors) > 1]
        core_leaves = [
            vertex
            for vertex, neighbors in adjacency.items()
            if len(neighbors) == 1 and vertex not in pendant_leaves
        ]
        axis.scatter(
            [points[vertex][0] for vertex in internal],
            [points[vertex][1] for vertex in internal],
            s=11,
            facecolors=NODE_FILL,
            edgecolors=CORE_COLOR,
            linewidths=0.8,
            zorder=3,
        )
        axis.scatter(
            [points[vertex][0] for vertex in core_leaves],
            [points[vertex][1] for vertex in core_leaves],
            s=17,
            color=CORE_COLOR,
            linewidths=0,
            zorder=3,
        )
        axis.scatter(
            [points[vertex][0] for vertex in pendant_leaves],
            [points[vertex][1] for vertex in pendant_leaves],
            s=23,
            color=ACCENT_COLOR,
            linewidths=0,
            zorder=4,
        )
        axis.set_title(exemplar["tree_id"], fontsize=16.5, color="#252A2E", pad=3)
        axis.set_xlim(-1.09, 1.09)
        axis.set_ylim(-1.09, 1.09)
        axis.set_aspect("equal", adjustable="box")
        axis.set_facecolor(PANEL_COLOR)
        axis.set_xticks([])
        axis.set_yticks([])
        for spine in axis.spines.values():
            spine.set_color(DIVIDER_COLOR)
            spine.set_linewidth(0.7)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(
        output_path,
        dpi=dpi,
        bbox_inches="tight",
        pad_inches=0.045,
        metadata={"Software": "dGH-T companion schematic tree renderer"},
    )
    plt.close(figure)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--dpi", type=int, default=180)
    arguments = parser.parse_args()
    if arguments.dpi <= 0:
        parser.error("--dpi must be positive")
    render_gallery(arguments.dataset, arguments.output, arguments.dpi)


if __name__ == "__main__":
    main()
