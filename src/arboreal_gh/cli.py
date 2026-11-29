"""Command-line interface for exact finite-tree distances."""

import argparse
import json
from pathlib import Path
from typing import Any, Optional, Sequence

from .distance import distance, rooted_distance
from .rational import format_fraction
from .tree import EdgeRoot, WeightedTree


def load_tree(path: str) -> WeightedTree:
    with Path(path).open("r", encoding="utf-8") as stream:
        document = json.load(stream)
    if not isinstance(document, dict):
        raise ValueError("tree JSON must be an object")
    if "edges" not in document:
        raise ValueError("tree JSON is missing the 'edges' field")
    return WeightedTree(document["edges"], vertices=document.get("vertices"))


def parse_root(text: str) -> object:
    """Parse a vertex label or ``{"edge": [u,v], "offset": q}`` root."""

    try:
        value: Any = json.loads(text)
    except json.JSONDecodeError:
        value = text
    if isinstance(value, dict):
        edge = value.get("edge")
        if not isinstance(edge, list) or len(edge) != 2 or "offset" not in value:
            raise ValueError(
                "an interior root must have the form "
                "{\"edge\": [u, v], \"offset\": \"p/q\"}"
            )
        return EdgeRoot(edge[0], edge[1], value["offset"])
    if isinstance(value, list):
        raise ValueError("a vertex root must be a scalar JSON value")
    return value


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="arboreal-gh",
        description=(
            "Compute the exact arboreal Gromov--Hausdorff distance between "
            "finite rationally weighted trees."
        ),
    )
    parser.add_argument("tree_x", help="first tree JSON file")
    parser.add_argument("tree_y", help="second tree JSON file")
    parser.add_argument("--root-x", help="JSON vertex label or interior-root object")
    parser.add_argument("--root-y", help="JSON vertex label or interior-root object")
    parser.add_argument(
        "--json",
        action="store_true",
        dest="json_output",
        help="emit a machine-readable result object",
    )
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_parser()
    arguments = parser.parse_args(argv)
    if (arguments.root_x is None) != (arguments.root_y is None):
        parser.error("--root-x and --root-y must be supplied together")
    try:
        tree_x = load_tree(arguments.tree_x)
        tree_y = load_tree(arguments.tree_y)
        if arguments.root_x is None:
            mode = "unrooted"
            value = distance(tree_x, tree_y)
        else:
            mode = "rooted"
            value = rooted_distance(
                tree_x,
                parse_root(arguments.root_x),
                tree_y,
                parse_root(arguments.root_y),
            )
    except (OSError, ValueError, TypeError, json.JSONDecodeError) as exc:
        parser.error(str(exc))

    if arguments.json_output:
        print(
            json.dumps(
                {
                    "distance": format_fraction(value),
                    "numerator": value.numerator,
                    "denominator": value.denominator,
                    "mode": mode,
                },
                sort_keys=True,
            )
        )
    else:
        print(format_fraction(value))
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
