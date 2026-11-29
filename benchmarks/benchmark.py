"""Small reproducible timing harness; not part of the correctness suite."""

import argparse
from time import perf_counter

from arboreal_gh import WeightedTree, distance, rooted_distance


def comb(size):
    edges = [(index, index + 1, 1) for index in range(size)]
    edges.extend((index, size + index, 1) for index in range(1, size))
    return WeightedTree(edges)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--size", type=int, default=100)
    arguments = parser.parse_args()
    if arguments.size < 1:
        parser.error("--size must be positive")

    tree_x = comb(arguments.size)
    tree_y = comb(arguments.size + 1)

    started = perf_counter()
    rooted = rooted_distance(tree_x, 0, tree_y, 0)
    rooted_seconds = perf_counter() - started

    started = perf_counter()
    unrooted = distance(tree_x, tree_y)
    unrooted_seconds = perf_counter() - started

    print("rooted={} seconds={:.6f}".format(rooted, rooted_seconds))
    print("unrooted={} seconds={:.6f}".format(unrooted, unrooted_seconds))


if __name__ == "__main__":
    main()
