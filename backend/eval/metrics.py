"""Ranking metrics. Each takes file paths, best match first, and the set of correct paths."""

import math


def recall_at_k(ranked: list[str], expected: frozenset[str], k: int) -> float:
    """Share of the correct files that appear in the first k results."""
    return len(set(ranked[:k]) & expected) / len(expected)


def reciprocal_rank(ranked: list[str], expected: frozenset[str], k: int = 10) -> float:
    """1 for a correct first result, 1/2 for second, 1/3 for third, 0 if not in the first k."""
    return next((1 / i for i, path in enumerate(ranked[:k], 1) if path in expected), 0.0)


def ndcg_at_k(ranked: list[str], expected: frozenset[str], k: int = 10) -> float:
    """Like recall, but a correct file counts for less the lower it appears."""
    gained = sum(1 / math.log2(i + 1) for i, path in enumerate(ranked[:k], 1) if path in expected)
    best = sum(1 / math.log2(i + 1) for i in range(1, min(len(expected), k) + 1))
    return gained / best


def percentile(values: list[float], percent: float) -> float:
    """Nearest-rank percentile: the value that `percent` of the measurements don't exceed."""
    ordered = sorted(values)
    return ordered[max(0, math.ceil(percent / 100 * len(ordered)) - 1)]
