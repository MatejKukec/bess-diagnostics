"""M7 — remaining useful life via a Wiener degradation process.

Real, closed-form result (standard in reliability engineering — see e.g. Si
et al., "Remaining useful life estimation – A review", 2011): the first-passage
time of a Wiener process (dX = mu*dt + sigma*dW) to a fixed threshold is
Inverse-Gaussian distributed, with exact closed-form mean and variance:

    mean(T)     = a / mu
    variance(T) = a * sigma^2 / mu^3

where `a` is the remaining degradation margin to the failure threshold, `mu`
is the fitted drift (degradation/day), `sigma` the fitted diffusion. The
confidence interval below is a normal approximation to that distribution
(standard practice for reporting RUL) rather than the exact inverse-Gaussian
quantile — deliberate: it gets a demo-grade confidence band without a
numerically fragile IG-quantile inversion.

Recomputes the drift/diffusion fit from the full history each call — same
reasoning as `rainflow.py`: correct and simple beats incremental and fragile
at this data volume; caller controls call frequency during warm-up.
"""

import math
from dataclasses import dataclass

import numpy as np

FAILURE_THRESHOLD_DEGRADATION = 20.0  # SOH hits 80% -> 20 points of cumulative degradation
DESIGN_LIFE_YEARS = 10.0
MIN_HISTORY_FOR_FIT = 10
Z_90 = 1.645  # 90% CI, normal approximation
DAYS_PER_YEAR = 365.0


@dataclass
class WienerRul:
    median_years: float = DESIGN_LIFE_YEARS
    lower_years: float = DESIGN_LIFE_YEARS
    upper_years: float = DESIGN_LIFE_YEARS

    def update(self, soh_history_pct: list[float], elapsed_days_history: list[float]) -> tuple[float, float, float]:
        """Fit drift/diffusion from (elapsed_days, 100-SOH) and derive RUL.

        Recomputes and caches (`median_years`/`lower_years`/`upper_years`) —
        caller controls how often this runs; reads in between use the cache.

        Returns:
            (median_years, lower_90ci_years, upper_90ci_years) — all clamped to
            [0, DESIGN_LIFE_YEARS].
        """
        if len(soh_history_pct) < MIN_HISTORY_FOR_FIT:
            return self.median_years, self.lower_years, self.upper_years

        t = np.asarray(elapsed_days_history, dtype=float)
        x = 100.0 - np.asarray(soh_history_pct, dtype=float)  # cumulative degradation

        design = np.vstack([t, np.ones_like(t)]).T
        coeffs, *_ = np.linalg.lstsq(design, x, rcond=None)
        mu_per_day, _intercept = coeffs
        residual_std = max(float(np.std(x - design @ coeffs)), 1e-6)
        mu_per_day = max(float(mu_per_day), 1e-6)

        remaining = max(FAILURE_THRESHOLD_DEGRADATION - float(x[-1]), 0.1)
        mean_days = remaining / mu_per_day
        std_days = math.sqrt(remaining * residual_std**2 / mu_per_day**3)

        mean_years = mean_days / DAYS_PER_YEAR
        std_years = std_days / DAYS_PER_YEAR
        self.median_years = min(mean_years, DESIGN_LIFE_YEARS)
        self.lower_years = max(0.0, mean_years - Z_90 * std_years)
        self.upper_years = min(DESIGN_LIFE_YEARS, mean_years + Z_90 * std_years)
        return self.median_years, self.lower_years, self.upper_years
