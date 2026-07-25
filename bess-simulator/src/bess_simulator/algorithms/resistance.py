"""M5 — internal resistance via direct OCV correction + linear regression on current.

Real technique, and a genuine redesign from an earlier attempt: rather than
jointly estimating the resistance-driven voltage drop *and* the OCV-vs-SOC
relationship from noisy sample-to-sample deltas, this uses the known OCV-SOC
curve directly -- `v_corrected = v - N_CELLS·ocv_from_soc(soc)` removes the
OCV baseline explicitly (consistent with the spec's own framing: "ECM params
from pulse-test/datasheet" implies the OCV curve *is* a known input, not
something to jointly estimate). What's left, `v_corrected ≈ i·R/1000 + noise`,
is a simple linear relationship in `i` alone.

Why not fit both jointly (regress Δv on Δi and Δsoc together)? That was the
first attempt here, and it turned out to be poorly conditioned: for a
smoothly-cycling current, Δi and Δsoc are correlated enough (both driven by
the same underlying current) that a joint linear fit is unstable — direction
and magnitude of the resulting bias varied with the specific noise draws,
sometimes overshooting by 4x, sometimes undershooting by 25%. Subtracting the
*known* OCV curve directly sidesteps needing to fit it at all.

Filters to samples with meaningfully non-zero current — resistance reveals
itself in the load-dependent voltage drop, so near-zero-current samples carry
essentially no information about it regardless of noise level. And because
this uses each sample independently (no differencing between consecutive
reads), it doesn't care how closely spaced samples are — unlike a
differencing approach, warm-up's hourly cadence and live ticking's few-second
cadence both work the same way.
"""

from collections import deque
from dataclasses import dataclass, field

import numpy as np

from ..registers import N_CELLS, ocv_from_soc

WINDOW_SIZE = 300  # rolling window of (i, v_corrected) samples the regression fits over
MIN_ABS_I_A = 0.3  # drop near-zero-current samples — no resistance information in them
MIN_QUALIFYING_SAMPLES = 20


@dataclass
class ResistanceEstimator:
    """Rolling-window least-squares resistance estimator, OCV-corrected."""

    r_hat_mohm: float = 1.0
    _i_buf: deque[float] = field(default_factory=lambda: deque(maxlen=WINDOW_SIZE))
    _vcorr_buf: deque[float] = field(default_factory=lambda: deque(maxlen=WINDOW_SIZE))

    def update(self, v: float, i: float, soc: float) -> float:
        """Feed one (v, i, soc) register sample. Returns the current R estimate (mΩ)."""
        v_corrected = v - N_CELLS * ocv_from_soc(soc)
        self._i_buf.append(i)
        self._vcorr_buf.append(v_corrected)

        i_arr = np.array(self._i_buf, dtype=float)
        mask = np.abs(i_arr) >= MIN_ABS_I_A
        if int(mask.sum()) >= MIN_QUALIFYING_SAMPLES:
            vcorr_arr = np.array(self._vcorr_buf, dtype=float)
            design = np.column_stack([i_arr[mask], np.ones(int(mask.sum()))])
            coeffs, *_ = np.linalg.lstsq(design, vcorr_arr[mask], rcond=None)
            self.r_hat_mohm = max(0.1, abs(float(coeffs[0])) * 1000.0)
        # else: not enough non-trivial-current samples in the window yet -- hold steady
        return self.r_hat_mohm
