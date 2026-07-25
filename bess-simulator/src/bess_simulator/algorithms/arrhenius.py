"""M3 — temperature-accelerated aging via the Arrhenius equation.

Real, exact closed-form: k(T) = exp[(Ea/R)·(1/T_ref − 1/T)], T in Kelvin.
`Ea/R` (activation energy over the gas constant) is a single combined
datasheet-style constant, same convention the spec's own inputs table uses
("activation energy Ea (datasheet)"). Pack temperature is EWMA-smoothed
before going into the exponential so register noise doesn't get amplified.
"""

import math
from dataclasses import dataclass

T_REF_K = 298.15  # 25°C reference
EA_OVER_R_K = 5000.0  # activation-energy/gas-constant ratio, Kelvin
BASE_FADE_PCT_PER_YR = 2.0  # calendar fade rate at T_ref
EWMA_LAMBDA = 0.05


@dataclass
class ArrheniusAging:
    t_smoothed_c: float = 25.0

    def update(self, t_pack_c: float) -> tuple[float, float]:
        """Feed one temperature register sample.

        Returns:
            (aging multiplier k(T), projected %/yr calendar fade at current temp).
        """
        self.t_smoothed_c = EWMA_LAMBDA * t_pack_c + (1 - EWMA_LAMBDA) * self.t_smoothed_c
        t_k = self.t_smoothed_c + 273.15
        k = math.exp(EA_OVER_R_K * (1.0 / T_REF_K - 1.0 / t_k))
        return k, BASE_FADE_PCT_PER_YR * k
