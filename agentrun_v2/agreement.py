"""Inter-annotator agreement for two raters.

Reports raw (percent) agreement, Cohen's kappa and Gwet's AC1 together,
because kappa is unstable when one label dominates (the "high agreement but
low kappa" paradox; Feinstein & Cicchetti 1990). AC1 follows Gwet (2008),
eq. 38: pe = 1/(Q-1) * sum_q pi_q (1 - pi_q), with pi_q the mean of the two
raters' marginal proportions for category q.

Pure Python (no numpy) so it runs in the CPU-only CI.
"""

from __future__ import annotations

import random
from collections import Counter
from dataclasses import dataclass
from typing import Sequence


@dataclass(frozen=True)
class AgreementResult:
    n: int
    categories: tuple[str, ...]
    raw_agreement: float
    cohen_kappa: float | None  # None when undefined (pe == 1)
    gwet_ac1: float | None  # None when undefined (Q < 2)
    confusion: dict[tuple[str, str], int]


def _check(a: Sequence[str], b: Sequence[str]) -> None:
    if len(a) != len(b):
        raise ValueError(f"rater label lists differ in length: {len(a)} vs {len(b)}")
    if not a:
        raise ValueError("no items to compare")


def raw_agreement(a: Sequence[str], b: Sequence[str]) -> float:
    _check(a, b)
    return sum(x == y for x, y in zip(a, b)) / len(a)


def cohen_kappa(a: Sequence[str], b: Sequence[str], categories: Sequence[str] | None = None) -> float | None:
    _check(a, b)
    cats = list(categories) if categories else sorted(set(a) | set(b))
    n = len(a)
    po = raw_agreement(a, b)
    ca, cb = Counter(a), Counter(b)
    pe = sum((ca[c] / n) * (cb[c] / n) for c in cats)
    if abs(1.0 - pe) < 1e-12:
        return None
    return (po - pe) / (1.0 - pe)


def gwet_ac1(a: Sequence[str], b: Sequence[str], categories: Sequence[str] | None = None) -> float | None:
    """Gwet's AC1. `categories` should list every category in the coding
    scheme (Q), not only those observed, because Q enters pe."""
    _check(a, b)
    cats = list(categories) if categories else sorted(set(a) | set(b))
    q = len(cats)
    if q < 2:
        return None
    n = len(a)
    po = raw_agreement(a, b)
    ca, cb = Counter(a), Counter(b)
    pe = sum(((ca[c] + cb[c]) / (2 * n)) * (1 - (ca[c] + cb[c]) / (2 * n)) for c in cats) / (q - 1)
    if abs(1.0 - pe) < 1e-12:
        return None
    return (po - pe) / (1.0 - pe)


def agreement(a: Sequence[str], b: Sequence[str], categories: Sequence[str] | None = None) -> AgreementResult:
    _check(a, b)
    cats = tuple(categories) if categories else tuple(sorted(set(a) | set(b)))
    unknown = (set(a) | set(b)) - set(cats)
    if unknown:
        raise ValueError(f"labels outside the coding scheme: {sorted(unknown)}")
    conf = Counter(zip(a, b))
    return AgreementResult(
        n=len(a),
        categories=cats,
        raw_agreement=raw_agreement(a, b),
        cohen_kappa=cohen_kappa(a, b, cats),
        gwet_ac1=gwet_ac1(a, b, cats),
        confusion={(x, y): conf.get((x, y), 0) for x in cats for y in cats},
    )


def bootstrap_ci(
    a: Sequence[str],
    b: Sequence[str],
    stat: str,
    categories: Sequence[str] | None = None,
    n_boot: int = 2000,
    alpha: float = 0.05,
    seed: int = 20261015,
) -> tuple[float, float] | None:
    """Percentile bootstrap CI over items (resampling item pairs).
    Resamples on which the statistic is undefined are dropped; returns None
    if more than half are undefined."""
    _check(a, b)
    fn = {"raw": raw_agreement, "kappa": cohen_kappa, "ac1": gwet_ac1}[stat]
    cats = list(categories) if categories else sorted(set(a) | set(b))
    rng = random.Random(seed)
    n = len(a)
    vals = []
    for _ in range(n_boot):
        idx = [rng.randrange(n) for _ in range(n)]
        aa, bb = [a[i] for i in idx], [b[i] for i in idx]
        v = fn(aa, bb) if stat == "raw" else fn(aa, bb, cats)
        if v is not None:
            vals.append(v)
    if len(vals) < n_boot / 2:
        return None
    vals.sort()
    lo = vals[int((alpha / 2) * len(vals))]
    hi = vals[min(len(vals) - 1, int((1 - alpha / 2) * len(vals)))]
    return lo, hi
