"""M8 — EWMA control chart on cell-voltage spread.

Real, standard SPC technique: `z_t = λ·x_t + (1−λ)·z_{t-1}` smooths the raw
spread signal; a watch/anomaly flag fires when the smoothed statistic crosses
a fixed control limit. Matches the product spec's own framing of M8 as
monitoring cell balance directly (the lower-level physics spec frames M8's
residual sources more broadly as M1/M4/M5 deviations — cell-voltage spread is
the one of those most directly tied to "cell 4 drifting," so that's the
signal implemented here).
"""

from dataclasses import dataclass

EWMA_LAMBDA = 0.2
CONTROL_LIMIT_MV = 15.0  # matches the existing "Healthy: under 15 mV spread" range label


@dataclass
class CellBalanceMonitor:
    z_mv: float = 0.0
    _initialized: bool = False

    def update(self, cell_voltages: list[float]) -> tuple[float, bool]:
        """Feed one cell-voltage register sample.

        Returns:
            (EWMA-smoothed spread in mV, watch flag).
        """
        spread_mv = (max(cell_voltages) - min(cell_voltages)) * 1000.0
        if not self._initialized:
            self.z_mv = spread_mv
            self._initialized = True
        else:
            self.z_mv = EWMA_LAMBDA * spread_mv + (1 - EWMA_LAMBDA) * self.z_mv
        return self.z_mv, self.z_mv > CONTROL_LIMIT_MV
