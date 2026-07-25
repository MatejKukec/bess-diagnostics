# Diagnostics Engine v2 — Registers → Real Algorithms → Results

Status: **built and shipped**. Supersedes the Day-1 authored-target engine
for 7 of 9 methods (M4, M9 unchanged — see below). Approach: **A —
simplified-but-real** (closed-form/recursive algorithms, not textbook-rigor
EKF/rainflow/etc.), per the spec's own bar: "closed-form physics/math or a
recursive estimator."

M4 and M9 stay exactly as Day 1 (authored target ± noise) — their real
inputs (ambient temp, irradiance) are explicitly hardware-gated even in the
real system, so there's nothing to derive them from. Scores are approximate,
not pinned exactly — see `tests/test_engine.py::SCENARIO_BANDS`.

**Deviations from this doc's original proposal, found during implementation:**
- **No `scipy` dependency.** §4 originally proposed `scipy.stats.invgauss`
  for M7's confidence interval. Implemented instead: the Wiener
  first-passage-time distribution's exact closed-form mean and variance
  (`mean = a/μ`, `variance = a·σ²/μ³`), with the confidence interval as a
  normal approximation using a hardcoded z-value — avoids depending on
  getting scipy's `invgauss` mu/scale parameterization exactly right from
  memory, at the cost of an approximate (not exact-quantile) CI. Zero new
  dependencies beyond what Day 1 already had.
- **M8's residual sources**, narrowed on purpose. The lower-level spec
  defines M8 as residuals from M1/M4/M5. Since M4 isn't register-derived in
  this design, M8 is scoped to the cell-voltage-spread signal only — which
  is also what the product-level docs (dev plan's own WS example, the
  `cell-imbalance` scenario story) consistently anchor M8 to.
- **`registers.py` picked up a load-step current pulse** (§2's table below
  doesn't mention it) specifically so M5 has a genuine sharp transient to
  key off at live-tick spacing, not just the smooth daily sine. See the
  README's "Real bugs found" section — getting this pulse's time-integration
  right (not point-sampling it) was one of three real bugs this surfaced.
- **Three scenarios' ground-truth targets were retuned** from this doc's
  original numbers, empirically, after the resistance-estimator bugs were
  fixed and the real (not authored) values shifted each scenario's actual
  score. Final values are whatever's in `scenarios.py` — this doc's original
  numbers were a starting point, not the shipped ones.

## 1. What's new: a ground-truth physics layer

Today, scenarios author *method outputs* directly ("M1 = 96.2%"). That goes
away for the 7 in-scope methods. Instead, scenarios author **ground-truth
physical parameters** — the thing that's actually, physically true about the
battery — and the engine:

1. evolves ground truth each tick (same mean-reversion mechanic as today,
   just aimed at physical params instead of display values)
2. samples **noisy registers** from that ground truth (this is new — the
   register values become the thing exposed over the API)
3. runs each method's **real algorithm** on the register stream to *estimate*
   the method's output — with the estimation error that implies

Ground truth per scenario:
- `true_soh_pct`, `true_resistance_mohm`, `true_cell4_offset_mv`,
  `true_pack_temp_c` — trend targets, same authoring style as now
- a shared cycling current profile (solar-charge / evening-discharge shape)
  driving SOC swings, so there's something for coulomb counting and rainflow
  counting to actually count

## 2. Registers (new — exposed over the API)

| Register | Spec ref | Simulated as |
|---|---|---|
| `v` — pack voltage | V(259) | OCV(soc) − i·R/1000 + sensor noise |
| `i` — pack current | I(261) | cycling profile + noise (+ = charging) |
| `t` — pack temp | T(262) | `true_pack_temp_c` + sensor noise |
| `soc` | SOC(266) | coulomb integral of `i` over effective capacity |
| `cellV[4]` | 1290/1291 | `v`/4 ± small spread, cell[3] += `true_cell4_offset_mv` |
| `chargeCycles` | ChargeCycles(284) | monotonic, += \|i\|·dt / (2·nameplate_Ah) |
| `chargedEnergyWh` | ChargedEnergy(302) | monotonic, += v·i·dt/3600 when charging |
| `dischargedEnergyWh` | DischargedEnergy(301) | monotonic, += v·\|i\|·dt/3600 when discharging |
| `nameplateAh` | Capacity(309) | constant (datasheet) |

Ambient temp and irradiance registers are **not** added (M4/M9 unaffected).

## 3. Algorithms — inputs → real formula → output

| Method | Algorithm | Formula | Inputs |
|---|---|---|---|
| **M5** Resistance | Transient regression | On each Δi "step," `R = \|Δv/Δi\|·1000` (mΩ), EWMA-smoothed | v, i |
| **M2** Capacity | Coulomb counting | Between SOC checkpoints: `capacity_est = ΔAh / (ΔSOC/100)`, EWMA-smoothed; `fade% = 100·(1 − capacity_est/nameplateAh)`; `efficiency% = dischargedWh/chargedWh·100` | i, soc, chargedEnergyWh, dischargedEnergyWh |
| **M1** SOC/SOH | OCV + scalar Kalman filter | `OCV_est = v + i·R̂/1000` → invert OCV–SOC curve → raw SOC measurement → 1D KF (state=SOC, tiny process noise) → filtered SOC + variance. `SOH = 100·(M2's capacity_est / nameplateAh)` | v, i, R̂ (from M5), OCV–SOC table |
| **M3** Thermal aging | Arrhenius | `k(T) = exp[(Ea/R)·(1/T_ref − 1/T_pack)]`, T in Kelvin, T_ref=298.15K; `%/yr = base_rate · k(T)` | t (EWMA-smoothed) |
| **M6** Cycle life | Rainflow + Miner's rule | 4-point rainflow pass over the SOC history extracts closed DoD cycles; `N(DoD) = A·DoD^-b`; `D = Σ(1/N_i)` | soc history |
| **M7** RUL | Wiener process, closed-form first-passage-time | Degradation path = `100 − SOH(t)` (from M1). Fit drift μ (regression slope) + diffusion σ (residual variance). First-passage to threshold L=20 is Inverse Gaussian: `median RUL = (L−x0)/μ`, CI from the IG quantile function | SOH history (M1), scipy.stats.invgauss |
| **M8** Cell balance | EWMA control chart | `spread = max(cellV) − min(cellV)` (mV); `z_t = λ·spread + (1−λ)·z_{t-1}`; watch when `z_t` crosses the 15mV control limit | cellV[4] |
| M4 Pack temp | *(unchanged — authored target ± noise)* | — | — |
| M9 Solar | *(unchanged — authored target ± noise)* | — | — |

Sequencing per tick (order matters — later ones consume earlier outputs):
registers → **M5** → **M2** → **M1** → **M3** → **M6** → **M7** → **M8**.

Health-score margin formulas (§3.1 of the spec, already built) are unchanged.
Only 4 of their 5 inputs (M1, M5, M6, M7) now come from real estimation
instead of authored targets; M4 keeps its existing authored value.

## 4. New dependency

`scipy` — for `scipy.stats.invgauss` (M7's RUL confidence interval). Everything
else uses stdlib + numpy already in the project.

## 5. API changes

- **New:** `GET /api/registers` → current snapshot (all fields in §2)
- **New:** `GET /api/registers/history?range=` → time series, bundled per field
- **WS tick:** add a `registers` field alongside the existing `homeStats`/`methods`
- **Unchanged:** `Method`/`HealthScore`/`HomeStats` JSON shapes — same contract,
  different source for the numbers

## 6. What changes in testing

- Exact score assertions (`score == 81`) become range/band assertions
  (e.g. `75 <= score <= 87` and `band == "Good"` and `capped is True`).
- New algorithm-level unit tests, independent of scenario stories — e.g.
  feed the Kalman filter a known synthetic OCV sequence and assert it
  converges near truth; feed Arrhenius a known T and check `k(T)` against a
  hand-computed value; feed rainflow a known synthetic SOC waveform with a
  known cycle count.
- Scenario activation still backfills ~1 year of history (existing
  mechanism) — reused here as an **estimator warm-up pass**: registers +
  algorithms get replayed across the backfill so recursive estimators
  (Kalman, EWMA, coulomb accumulator) have already converged by the time
  `simulator start` returns, not just a raw data backfill like today.

## 7. New/changed files

```
src/bess_simulator/
├── registers.py        # RegisterSnapshot model + ground-truth generator
├── algorithms/
│   ├── kalman.py        # M1
│   ├── coulomb.py        # M2
│   ├── arrhenius.py       # M3
│   ├── resistance.py       # M5
│   ├── rainflow.py          # M6
│   ├── rul.py                 # M7
│   └── spc.py                   # M8
├── scenarios.py         # ground-truth params replace method targets (M1/2/3/5/6/7/8); M4/M9 unchanged
├── engine.py            # tick loop rewritten: registers → algorithms → Method/HealthScore
├── models.py            # + RegisterSnapshot, RegisterTick
└── api.py               # + /api/registers, /api/registers/history
```

## 8. Suggested build order

One algorithm module at a time, each with its own unit tests before wiring
into the engine: `registers.py` (foundation) → M5 → M2 → M1 → M3 → M6 → M7 →
M8 → wire into `engine.py` → update API/tests/README.
