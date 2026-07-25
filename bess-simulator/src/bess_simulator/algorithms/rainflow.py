"""M6 — rainflow cycle counting (simplified 4-point method) + Miner's rule.

Real technique, standard and verifiable:
1. Reduce the SOC series to turning points (local peaks/valleys) — flat runs
   and monotonic segments carry no cycle information.
2. Standard 4-point rainflow counting over those turning points: a cycle is
   counted between the middle two of any four consecutive points whenever the
   middle range is no larger than either neighboring range.
3. Miner's rule: each counted cycle's depth-of-discharge (DoD) maps to a
   cycles-to-failure `N(DoD)` via an empirical inverse power-law curve
   (a real, standard form for DoD-vs-cycle-life; the spec calls this the
   "mfr DoD-vs-cycle-life curve"). Damage accumulates as `D = Σ(1/N_i)`.

Ranges below `MIN_COUNTABLE_RANGE_PCT` are dropped — a small-signal gate,
standard practice so sensor noise doesn't get counted as cycling.

Recomputes from the full series each call rather than counting incrementally.
Simpler and provably correct (rainflow genuinely needs the whole turning-point
sequence), and cheap enough at this data volume (~10^4 points) — the caller
is responsible for not calling this on every single sample during a long
warm-up replay; see `engine.py`.
"""

from dataclasses import dataclass

DOD_CURVE_A = 6000.0  # cycles-to-failure at 100% DoD — datasheet-style empirical constant
DOD_CURVE_B = 1.5  # empirical exponent
MIN_COUNTABLE_RANGE_PCT = 0.5  # gate out sub-noise-floor "cycles"


def cycles_to_failure(dod_pct: float) -> float:
    """N(DoD) = A · DoD^-b — empirical DoD-vs-cycle-life curve."""
    dod_fraction = max(dod_pct, 1.0) / 100.0
    return float(DOD_CURVE_A * dod_fraction ** (-DOD_CURVE_B))


def extract_turning_points(series: list[float]) -> list[float]:
    """Keep only local peaks/valleys — monotonic runs collapse to their endpoints."""
    if len(series) < 3:
        return list(series)
    points = [series[0]]
    for prev, cur, nxt in zip(series, series[1:], series[2:], strict=False):
        if (cur - prev) * (nxt - cur) < 0:  # direction changed at `cur`
            points.append(cur)
    points.append(series[-1])
    return points


def rainflow_count(series: list[float]) -> list[float]:
    """Standard simplified 4-point rainflow counting. Returns counted cycle ranges."""
    points = extract_turning_points(series)
    ranges: list[float] = []
    stack: list[float] = []
    for p in points:
        stack.append(p)
        while len(stack) >= 4:
            s1 = abs(stack[-4] - stack[-3])
            s2 = abs(stack[-3] - stack[-2])
            s3 = abs(stack[-2] - stack[-1])
            if s2 <= s1 and s2 <= s3:
                ranges.append(s2)
                del stack[-3:-1]
            else:
                break
    # Leftover stack = unclosed residual half-cycles; count them too (simplification —
    # a full ASTM-E1049 pass would carry these to the next analysis window instead).
    ranges.extend(abs(b - a) for a, b in zip(stack, stack[1:], strict=False))
    return ranges


@dataclass
class RainflowDamageTracker:
    """Runs rainflow + Miner's rule over a growing SOC series."""

    initial_damage_fraction: float = 0.0
    damage_fraction: float = 0.0

    def update(self, soc_history: list[float]) -> float:
        """Recompute damage fraction from the full SOC series. Returns the current D."""
        ranges = [r for r in rainflow_count(soc_history) if r >= MIN_COUNTABLE_RANGE_PCT]
        live_damage = sum(1.0 / cycles_to_failure(r) for r in ranges)
        self.damage_fraction = min(1.0, self.initial_damage_fraction + live_damage)
        return self.damage_fraction
