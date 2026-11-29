"""Exact arboreal Gromov--Hausdorff distance for finite metric trees."""

from .rational import as_fraction, format_fraction
from .tree import EdgeRoot, WeightedTree
from .distance import DistanceStats, RootedDistanceEngine, distance, rooted_distance

__all__ = [
    "EdgeRoot",
    "DistanceStats",
    "RootedDistanceEngine",
    "WeightedTree",
    "as_fraction",
    "distance",
    "format_fraction",
    "rooted_distance",
]

__version__ = "0.1.0"
