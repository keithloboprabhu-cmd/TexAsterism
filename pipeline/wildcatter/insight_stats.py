"""The statistics behind the insight gates. Pure functions on numbers; no database, no text.

Exact where an exact answer exists (two counts, two proportions), resampling where it does not
(medians and dollar totals). Every random draw comes from a seeded generator, so a run repeats.
"""
from __future__ import annotations

import math

import numpy as np

SEED = 20261228


def rng(*salt) -> np.random.Generator:
    """A generator that depends only on the salt, so each candidate's draws are its own and repeatable."""
    h = 2166136261
    for b in "|".join(str(s) for s in salt).encode():
        h = ((h ^ b) * 16777619) & 0xFFFFFFFF
    return np.random.default_rng([SEED, h])


# ---- exact binomial -------------------------------------------------------------------------------
def _log_pmf(k: int, n: int, p: float) -> float:
    if p <= 0:
        return 0.0 if k == 0 else -math.inf
    if p >= 1:
        return 0.0 if k == n else -math.inf
    return math.lgamma(n + 1) - math.lgamma(k + 1) - math.lgamma(n - k + 1) + k * math.log(p) + (n - k) * math.log1p(-p)


def binom_cdf(k: int, n: int, p: float) -> float:
    """P(X <= k) for X ~ Binomial(n, p)."""
    if k < 0:
        return 0.0
    if k >= n:
        return 1.0
    return min(1.0, sum(math.exp(_log_pmf(i, n, p)) for i in range(0, k + 1)))


def binom_two_sided_p(k: int, n: int, p: float = 0.5) -> float:
    """Exact two-sided p-value: the total chance of outcomes no more likely than the one seen."""
    if n == 0:
        return 1.0
    seen = _log_pmf(k, n, p)
    return min(1.0, sum(math.exp(lp) for lp in (_log_pmf(i, n, p) for i in range(n + 1)) if lp <= seen + 1e-9))


def clopper_pearson(k: int, n: int, level: float = 0.95) -> tuple[float, float]:
    """Exact interval for a binomial proportion, found by bisection on the binomial tail."""
    if n == 0:
        return 0.0, 1.0
    a = (1 - level) / 2

    def solve(f, want_lower):
        lo, hi = 0.0, 1.0
        for _ in range(60):
            mid = (lo + hi) / 2
            if f(mid) == want_lower:
                lo = mid
            else:
                hi = mid
        return (lo + hi) / 2

    lower = 0.0 if k == 0 else solve(lambda p: 1 - binom_cdf(k - 1, n, p) < a, True)     # P(X >= k | p) = a
    upper = 1.0 if k == n else solve(lambda p: binom_cdf(k, n, p) > a, True)              # P(X <= k | p) = a
    return lower, upper


def count_ratio(a: int, b: int, level: float = 0.95) -> dict:
    """Two counts over equal exposure. Given their total, `a` is binomial; the ratio a/b follows from its share.
    Returns the ratio, an exact interval for it, and an exact two-sided p-value against a ratio of 1."""
    n = a + b
    lo, hi = clopper_pearson(a, n, level)
    r = lambda p: math.inf if p >= 1 else p / (1 - p)  # noqa: E731
    return {"effect": (a / b) if b else math.inf, "low": r(lo), "high": r(hi), "p": binom_two_sided_p(a, n, 0.5), "null": 1.0}


# ---- two proportions --------------------------------------------------------------------------------
def fisher_p(x1: int, n1: int, x2: int, n2: int) -> float:
    """Fisher's exact two-sided p-value for x1 of n1 against x2 of n2."""
    k, N, K = x1, n1 + n2, x1 + x2
    if N == 0 or n1 == 0 or n2 == 0:
        return 1.0

    def lp(i):
        return (math.lgamma(K + 1) - math.lgamma(i + 1) - math.lgamma(K - i + 1) + math.lgamma(N - K + 1) - math.lgamma(n1 - i + 1)
                - math.lgamma(N - K - n1 + i + 1) - (math.lgamma(N + 1) - math.lgamma(n1 + 1) - math.lgamma(N - n1 + 1)))

    lo, hi = max(0, n1 - (N - K)), min(K, n1)
    seen = lp(k)
    return min(1.0, sum(math.exp(v) for v in (lp(i) for i in range(lo, hi + 1)) if v <= seen + 1e-9))


def proportion_diff(x1: int, n1: int, x2: int, n2: int, level: float = 0.95, salt="", draws: int = 20000) -> dict:
    """Difference of two shares in percentage points, with a bootstrap interval and Fisher's exact p-value."""
    if not n1 or not n2:
        return {"effect": float("nan"), "low": float("nan"), "high": float("nan"), "p": 1.0, "null": 0.0}
    g = rng("prop", salt, x1, n1, x2, n2)
    d = g.binomial(n1, x1 / n1, draws) / n1 - g.binomial(n2, x2 / n2, draws) / n2
    a = (1 - level) / 2
    lo, hi = np.quantile(d, [a, 1 - a])
    return {"effect": 100 * (x1 / n1 - x2 / n2), "low": 100 * float(lo), "high": 100 * float(hi), "p": fisher_p(x1, n1, x2, n2), "null": 0.0}


# ---- medians and totals (resampling) ---------------------------------------------------------------
CHUNK = 2_000_000      # numbers held in memory at once while resampling


def _chunks(draws: int, width: int):
    step = max(1, min(draws, CHUNK // max(1, width)))
    done = 0
    while done < draws:
        m = min(step, draws - done)
        yield m
        done += m


def _perm_median(a: np.ndarray, b: np.ndarray, g, draws: int) -> float:
    """Shuffle which side each record is on, keeping the two sizes. p = share of shuffles at least as far from equal."""
    pool = np.concatenate([a, b])
    seen = abs(math.log(np.median(a) / np.median(b)))
    hits = 0
    for m in _chunks(draws, len(pool)):
        mixed = pool[np.argsort(g.random((m, len(pool))), axis=1)]
        stat = np.abs(np.log(np.median(mixed[:, :len(a)], axis=1) / np.median(mixed[:, len(a):], axis=1)))
        hits += int((stat >= seen - 1e-12).sum())
    return (hits + 1) / (draws + 1)


def _perm_sum(a: np.ndarray, b: np.ndarray, g, draws: int) -> float:
    """Give each record a fair coin for its side. The two sides cover equal exposure (two windows of the same
    length), so with no real difference a record is as likely to fall in one as the other; the number on each
    side then varies as well as the amounts."""
    pool = np.concatenate([a, b])
    seen = abs(math.log(a.sum() / b.sum()))
    hits = 0
    for m in _chunks(draws, len(pool)):
        mask = g.random((m, len(pool))) < 0.5
        x = mask @ pool
        y = pool.sum() - x
        with np.errstate(divide="ignore", invalid="ignore"):
            stat = np.abs(np.log(x / y))
        hits += int((~np.isfinite(stat) | (stat >= seen - 1e-12)).sum())
    return (hits + 1) / (draws + 1)


def _boot_median(a: np.ndarray, b: np.ndarray, level: float, g, draws: int) -> tuple[float, float]:
    out = []
    for m in _chunks(draws, len(a) + len(b)):
        x = np.median(a[g.integers(0, len(a), (m, len(a)))], axis=1)
        y = np.median(b[g.integers(0, len(b), (m, len(b)))], axis=1)
        out.append(np.log(x / y))
    q = (1 - level) / 2
    lo, hi = np.quantile(np.concatenate(out), [q, 1 - q])
    return float(lo), float(hi)


def _boot_sum(a: np.ndarray, b: np.ndarray, level: float, g, draws: int) -> tuple[float, float]:
    """Each record is redrawn a Poisson(1) number of times, so each side's size varies as it would in a new sample."""
    out = []
    for m in _chunks(draws, len(a) + len(b)):
        x, y = g.poisson(1.0, (m, len(a))) @ a, g.poisson(1.0, (m, len(b))) @ b
        ok = (x > 0) & (y > 0)
        out.append(np.log(x[ok] / y[ok]))
    q = (1 - level) / 2
    lo, hi = np.quantile(np.concatenate(out), [q, 1 - q])
    return float(lo), float(hi)


def median_ratio(a, b, level: float = 0.95, salt="", draws: int = 10000, with_p: bool = True) -> dict:
    """Ratio of two medians (positive values). Permutation p-value with side sizes kept; bootstrap interval."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    if not len(a) or not len(b):
        return {"effect": float("nan"), "low": float("nan"), "high": float("nan"), "p": 1.0, "null": 1.0}
    g = rng("median", salt, len(a), len(b))
    lo, hi = _boot_median(a, b, level, g, draws)
    p = _perm_median(a, b, g, draws) if with_p else 1.0
    return {"effect": float(np.median(a) / np.median(b)), "low": math.exp(lo), "high": math.exp(hi), "p": p, "null": 1.0}


def sum_ratio(a, b, level: float = 0.95, salt="", draws: int = 10000, with_p: bool = True) -> dict:
    """Ratio of two dollar totals over equal exposure. The number of records on each side is part of the
    total, so the shuffle gives each record a coin and the bootstrap redraws each side's size."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    if not len(a) or not len(b) or not a.sum() or not b.sum():
        return {"effect": float("nan"), "low": float("nan"), "high": float("nan"), "p": 1.0, "null": 1.0}
    g = rng("sum", salt, len(a), len(b))
    lo, hi = _boot_sum(a, b, level, g, draws)
    p = _perm_sum(a, b, g, draws) if with_p else 1.0
    return {"effect": float(a.sum() / b.sum()), "low": math.exp(lo), "high": math.exp(hi), "p": p, "null": 1.0}


# ---- many comparisons --------------------------------------------------------------------------------
def benjamini_hochberg(pvalues: list[float], q: float = 0.05) -> tuple[list[bool], list[float]]:
    """Which hypotheses survive at false-discovery rate q, and each one's adjusted p-value.
    Every comparison tried goes in, including those that failed another gate."""
    m = len(pvalues)
    order = sorted(range(m), key=lambda i: pvalues[i])
    adj, running = [1.0] * m, 1.0
    for rank in range(m, 0, -1):
        i = order[rank - 1]
        running = min(running, pvalues[i] * m / rank)
        adj[i] = running
    return [a <= q for a in adj], adj


def adjusted_level(n_selected: int, n_tried: int, q: float = 0.05) -> float:
    """Confidence level for intervals reported only for the comparisons that survived selection
    (Benjamini and Yekutieli, 2005): 1 - q * selected / tried. Stricter than 95% whenever anything was dropped."""
    if not n_tried or not n_selected:
        return 1 - q
    return 1 - q * n_selected / n_tried


def excludes(low: float, high: float, null: float) -> bool:
    return not (low <= null <= high) and not (math.isnan(low) or math.isnan(high))
