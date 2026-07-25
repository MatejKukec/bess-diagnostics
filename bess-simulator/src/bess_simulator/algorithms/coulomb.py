"""M2 — usable capacity via coulomb counting, seeded from a commissioning estimate.

Real technique: integrate current between two SOC checkpoints; the Ah moved
divided by the SOC delta is an estimate of total usable capacity. `capacity_est_ah`
starts from `initial_capacity_ah` (a stand-in for "last known capacity at
commissioning," same idea as the spec's "priors from datasheet EOL spec") and
is refined by EWMA as real checkpoints are observed — it isn't discovered from
nothing, same as a real BMS wouldn't assume a fresh pack on every boot.
"""

from dataclasses import dataclass, field

CHECKPOINT_SOC_DELTA = 8.0  # %, record a capacity sample every this much SOC swing
EWMA_LAMBDA = 0.1


@dataclass
class CoulombCounter:
    nameplate_ah: float
    initial_capacity_ah: float
    capacity_est_ah: float = field(init=False)
    _last_checkpoint_soc: float | None = None
    _ah_since_checkpoint: float = 0.0

    def __post_init__(self) -> None:
        self.capacity_est_ah = self.initial_capacity_ah

    def update(self, i: float, soc: float, dt_s: float) -> float:
        """Feed one register sample. Returns the current smoothed capacity estimate (Ah)."""
        self._ah_since_checkpoint += i * dt_s / 3600.0

        if self._last_checkpoint_soc is None:
            self._last_checkpoint_soc = soc
            self._ah_since_checkpoint = 0.0
            return self.capacity_est_ah

        d_soc = abs(soc - self._last_checkpoint_soc)
        if d_soc >= CHECKPOINT_SOC_DELTA:
            capacity_sample = abs(self._ah_since_checkpoint) / (d_soc / 100.0)
            self.capacity_est_ah = EWMA_LAMBDA * capacity_sample + (1 - EWMA_LAMBDA) * self.capacity_est_ah
            self._last_checkpoint_soc = soc
            self._ah_since_checkpoint = 0.0
        return self.capacity_est_ah

    @property
    def fade_pct(self) -> float:
        return max(0.0, 100.0 * (1 - self.capacity_est_ah / self.nameplate_ah))
