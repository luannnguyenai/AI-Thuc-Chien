from __future__ import annotations

from typing import Iterable, List


def cohen_kappa(a: Iterable[str], b: Iterable[str], labels: List[str]) -> float:
    a_list = list(a)
    b_list = list(b)
    total = len(a_list)
    if total == 0:
        return 0.0
    observed = sum(x == y for x, y in zip(a_list, b_list)) / total
    expected = 0.0
    for label in labels:
        pa = sum(x == label for x in a_list) / total
        pb = sum(y == label for y in b_list) / total
        expected += pa * pb
    if expected == 1.0:
        return 1.0
    return (observed - expected) / (1 - expected)
