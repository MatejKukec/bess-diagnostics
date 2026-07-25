"""M1 — SOC via OCV inversion + a scalar Kalman filter.

Real technique: `OCV_est = v - i*R/1000` (invert the terminal-voltage relation
using the current resistance estimate), then invert the OCV-SOC curve to get a
noisy raw SOC measurement, then a standard scalar Kalman filter (state=SOC,
tiny process noise since SOC barely changes tick-to-tick) denoises it.

SOH is not computed here — it's cross-referenced from M2's coulomb-counted
capacity estimate (`100 * capacity_est_ah / nameplate_ah`), since SOH is
fundamentally a slow, cycle-averaged quantity, not something a single OCV
reading can reveal. That cross-reference happens in the engine, not this file.
"""

from dataclasses import dataclass

from ..registers import N_CELLS, soc_from_ocv

PROCESS_VARIANCE = 0.02  # SOC assumed to barely change between ticks
MEASUREMENT_VARIANCE = 6.0  # OCV-derived SOC measurement is noisy


@dataclass
class SocKalmanFilter:
    """Standard scalar Kalman filter: state = SOC (%), measurement = OCV-inverted SOC."""

    soc_est: float = 55.0
    variance: float = 25.0

    def update(self, v: float, i: float, r_hat_mohm: float) -> tuple[float, float]:
        """Feed one register sample + the current resistance estimate.

        Returns:
            (filtered SOC estimate %, estimate variance).
        """
        predicted_variance = self.variance + PROCESS_VARIANCE

        ocv_est_per_cell = (v - i * r_hat_mohm / 1000.0) / N_CELLS
        z = soc_from_ocv(ocv_est_per_cell)

        kalman_gain = predicted_variance / (predicted_variance + MEASUREMENT_VARIANCE)
        self.soc_est = self.soc_est + kalman_gain * (z - self.soc_est)
        self.variance = (1 - kalman_gain) * predicted_variance
        return self.soc_est, self.variance
