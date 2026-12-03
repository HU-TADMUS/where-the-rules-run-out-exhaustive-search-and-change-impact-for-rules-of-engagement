"""Exact/score statistics used by analyze.py (stdlib only, Python 3.8+).

clopper_pearson(k, n): exact binomial 95% CI.
mcnemar_exact(b, c): two-sided exact McNemar p-value.
tango_ci(b, c, n): Tango (1998) asymptotic score CI for a paired difference of proportions,
    diff = (b - c) / n with b = #(x1=1, x2=0), c = #(x1=0, x2=1).
holm(pvals): Holm step-down adjusted p-values.
cohen_kappa, gwet_ac1, pabak for agreement tables.
"""
from __future__ import annotations

import math

Z975 = 1.959963984540054


def _logpmf(k, n, p):
    if p <= 0.0:
        return 0.0 if k == 0 else float("-inf")
    if p >= 1.0:
        return 0.0 if k == n else float("-inf")
    return (math.lgamma(n + 1) - math.lgamma(k + 1) - math.lgamma(n - k + 1) + k * math.log(p)
            + (n - k) * math.log(1 - p))


def binom_cdf(k, n, p):
    if k < 0:
        return 0.0
    if k >= n:
        return 1.0
    return min(1.0, sum(math.exp(_logpmf(i, n, p)) for i in range(0, k + 1)))


def binom_sf(k, n, p):
    """P(X >= k)."""
    if k <= 0:
        return 1.0
    if k > n:
        return 0.0
    return min(1.0, sum(math.exp(_logpmf(i, n, p)) for i in range(k, n + 1)))


def _bisect(f, lo, hi, it=80):
    flo = f(lo)
    for _ in range(it):
        mid = 0.5 * (lo + hi)
        fm = f(mid)
        if (fm > 0) == (flo > 0):
            lo, flo = mid, fm
        else:
            hi = mid
    return 0.5 * (lo + hi)


def clopper_pearson(k, n, alpha=0.05):
    if n == 0:
        return [None, None]
    lo = 0.0 if k == 0 else _bisect(lambda p: binom_sf(k, n, p) - alpha / 2, 0.0, 1.0)
    hi = 1.0 if k == n else _bisect(lambda p: binom_cdf(k, n, p) - alpha / 2, 0.0, 1.0)
    return [lo, hi]


def mcnemar_exact(b, c):
    m = b + c
    if m == 0:
        return 1.0
    k = min(b, c)
    return min(1.0, 2.0 * binom_cdf(k, m, 0.5))


def _tango_z(b, c, n, d):
    W = -b - c + (2 * n - b + c) * d
    disc = W * W + 8.0 * n * c * d * (1 - d)
    q21 = (math.sqrt(max(disc, 0.0)) - W) / (4.0 * n)
    var = n * (2 * q21 + d * (1 - d))
    num = b - c - n * d
    if var <= 0:
        return 0.0 if abs(num) < 1e-12 else math.copysign(float("inf"), num)
    return num / math.sqrt(var)


def tango_ci(b, c, n, z=Z975):
    if n == 0:
        return [None, None]
    est = (b - c) / float(n)
    eps = 1e-9
    f_lo = lambda d: _tango_z(b, c, n, d) - z  # noqa: E731 (decreasing in d)
    f_hi = lambda d: _tango_z(b, c, n, d) + z  # noqa: E731
    lo = -1.0 if f_lo(-1 + eps) <= 0 else _bisect(f_lo, -1 + eps, est)
    hi = 1.0 if f_hi(1 - eps) >= 0 else _bisect(f_hi, est, 1 - eps)
    return [max(-1.0, lo), min(1.0, hi)]


def holm(pvals):
    m = len(pvals)
    order = sorted(range(m), key=lambda i: pvals[i])
    adj = [None] * m
    running = 0.0
    for rank, i in enumerate(order):
        val = min(1.0, (m - rank) * pvals[i])
        running = max(running, val)
        adj[i] = running
    return adj


def cohen_kappa(pairs):
    """pairs: list of (label_a, label_b)."""
    n = len(pairs)
    if n == 0:
        return None
    cats = sorted(set(a for a, _ in pairs) | set(b for _, b in pairs), key=str)
    po = sum(1 for a, b in pairs if a == b) / float(n)
    pe = sum((sum(1 for a, _ in pairs if a == k) / float(n)) * (sum(1 for _, b in pairs if b == k) / float(n))
             for k in cats)
    return None if pe >= 1.0 else (po - pe) / (1 - pe)


def gwet_ac1(pairs):
    n = len(pairs)
    if n == 0:
        return None
    cats = sorted(set(a for a, _ in pairs) | set(b for _, b in pairs), key=str)
    q = len(cats)
    if q < 2:
        return 1.0
    po = sum(1 for a, b in pairs if a == b) / float(n)
    pis = [(sum(1 for a, _ in pairs if a == k) + sum(1 for _, b in pairs if b == k)) / (2.0 * n) for k in cats]
    pe = sum(p * (1 - p) for p in pis) / (q - 1)
    return None if pe >= 1.0 else (po - pe) / (1 - pe)


def pabak(pairs):
    n = len(pairs)
    if n == 0:
        return None
    po = sum(1 for a, b in pairs if a == b) / float(n)
    return 2 * po - 1


def pos_neg_agreement(pairs, positive=True):
    a = sum(1 for x, y in pairs if x == positive and y == positive)
    d = sum(1 for x, y in pairs if x != positive and y != positive)
    b = sum(1 for x, y in pairs if x == positive and y != positive)
    c = sum(1 for x, y in pairs if x != positive and y == positive)
    ppos = (2.0 * a / (2 * a + b + c)) if (2 * a + b + c) else None
    pneg = (2.0 * d / (2 * d + b + c)) if (2 * d + b + c) else None
    return {"both_pos": a, "both_neg": d, "a_only": b, "b_only": c, "positive_agreement": ppos,
            "negative_agreement": pneg}
