# Home BESS Physics Diagnostics — Project Spec

No ML, no training datasets. Every method below is closed-form physics/math or a
recursive estimator parameterized from datasheet constants or the system's own
live telemetry — never a pre-trained model.

---

## 1. Sensors / Data Sources

| Source (Victron object) | Parameters | Registers | Status |
|---|---|---|---|
| Battery monitor / BMS | Voltage, current, SOC, temp, alarms | 259, 261, 262, 266 | Available now |
| Battery BMS (cell-level, if compatible pack) | Min/max cell voltage, min/max cell temp, balancer status | 1290, 1291, 318, 319, 1323 | Available now, pack-dependent |
| MPPT solar charger | PV voltage, PV current, charger state, yield | 776–785 | Available now |
| Multi/Quattro inverter-charger | AC V/I/Hz/P per phase, DC bus | vebus block | Available now |
| Grid meter | Per-phase V/I/P, import/export energy | 2600–2608 | Available now |
| System aggregator | PV/AC/grid totals, battery DC power | system block | Available now |
| Ambient temperature sensor | Enclosure/room temp | temperature service | **Needs hardware add** — required for thermal RC model |
| Solar irradiance sensor (IMT) | W/m² | 3600 | **Needs hardware add** — required for PV performance-ratio check |
| Gas sensor (H2/CO/CO2) | Off-gas concentration | — | **Needs hardware add** — Phase 2, thermal-runaway early warning |

---

## 2. Diagnostic Methods

| ID | Method | What it does |
|---|---|---|
| M1 | ECM + Kalman Filter (EKF/UKF) | Recursive SOC/SOH state estimation against an equivalent-circuit model |
| M2 | Coulomb counting + capacity-fade tracking | Integrates current over full cycles to track usable capacity vs. nameplate |
| M3 | Arrhenius thermal-aging model | Closed-form temperature-accelerated aging rate |
| M4 | Lumped thermal RC model | Predicts pack temperature from heat generation + dissipation |
| M5 | DC resistance trend | Regresses V/I transients to estimate internal resistance drift |
| M6 | Rainflow counting + Miner's-rule cumulative damage | DoD-weighted cycle-life consumption |
| M7 | Wiener/Gamma stochastic degradation + Bayesian RUL | First-passage-time RUL with uncertainty, updated online |
| M8 | Statistical process control (CUSUM/EWMA) on residuals | Flags drift in model-vs-measured deltas, self-baselined |
| M9 | PV performance ratio + soiling physics | Expected-vs-measured PV output via irradiance equation |
| M10 | Gas-sensing + threshold thermal-runaway warning | **Future / hardware-dependent** — not buildable from current register set |

---

## 3. Method Inputs

| ID | Inputs |
|---|---|
| M1 | Battery V(259), I(261), T(262); ECM params R0/R1/C1 from pulse-test or datasheet |
| M2 | I(261) integrated; ChargeCycles(284); ChargedEnergy(302)/DischargedEnergy(301); nameplate Capacity(309) |
| M3 | Pack T(262) time series; elapsed calendar time; activation energy Ea (cell datasheet) |
| M4 | I(261); resistance estimate (from M5); ambient T (external sensor); thermal resistance/mass (datasheet or identified) |
| M5 | Sequential (V,I) pairs at charge/discharge transitions — V(259), I(261) |
| M6 | SOC(266) time series; manufacturer DoD-vs-cycle-life curve |
| M7 | Degradation indicator series from M2/M5/M6; failure threshold (e.g. 80% SOH); priors for drift μ, diffusion σ (datasheet EOL spec) |
| M8 | Residuals from M1 (SOC estimate vs. BMS-reported), M4 (predicted vs. measured temp), M5 (resistance trend) |
| M9 | Irradiance(3600); PV voltage/current/power(776+); panel temp coefficient γ; STC rated power |
| M10 | Gas concentration, enclosure temp/pressure — **not available yet** |

---

## 4. Method Outputs

| ID | Outputs |
|---|---|
| M1 | SOC (%) with uncertainty, SOH (%), estimated OCV |
| M2 | Usable capacity (Ah), capacity-fade (%), round-trip efficiency (%), fade-rate curve |
| M3 | Temperature-accelerated aging multiplier k(T), projected %/year capacity loss at operating temp |
| M4 | Predicted pack temp trajectory, residual vs. measured, thermal margin to max-rated temp |
| M5 | Internal resistance (mΩ), resistance trend (%Δ / 30 days) |
| M6 | Cumulative damage fraction D = Σ(nᵢ/Nᵢ), estimated cycles/time to D = 1 |
| M7 | RUL probability distribution, point estimate (median), confidence interval |
| M8 | CUSUM/EWMA statistic, anomaly flag, estimated onset time of drift |
| M9 | Expected vs. measured power, PR (%), soiling-loss estimate (%) |
| M10 | Staged thermal-runaway precursor alert — **not implemented** |

---

## 5. Field-Technician Mobile View

**Persona:** on-site tech, gloved, outdoors/enclosure, time-pressured, needs to act — not browse.
This is a different context than a homeowner dashboard, so the design departs from it in two ways:

- **Light/high-contrast mode, not dark.** Outdoor glare washes out dark UI; positive polarity improves acuity in direct sun. Homeowner app stays dark-themed (indoor, ambient use); field app defaults light.
- **Bigger targets, less navigation.** Gloves + one-handed use while climbing/kneeling → oversized touch targets, forgiving hit areas, no precision drag. One triage screen, not four tabs — Hick's Law says reduce options when the user is under time pressure.

### What's visible, and why

| Parameter | Level | Why field-useful | Neuro principle |
|---|---|---|---|
| System status chip (OK / Watch / Fault) | 1 — Overview | Instant triage before touching anything | Pre-attentive color+size, one dominant cue |
| Active diagnostic list, by component ID ("Cell 4", "MPPT 2") | 2 — Area | Tells tech *where* to look, not just "battery" | ISA-101 Area/Unit level; recognition > recall |
| Current value + threshold + trend Δ per flagged item | 2 | Judge severity without opening a laptop | Dual-coding (number + trend arrow) |
| Method that flagged it + confidence | 2/3 | Tech can sanity-check against a physical reading — builds trust instead of demanding blind faith | Explainability; trust-calibration (avoid over-reliance) |
| Recommended action, plain text | 2 | Converts a number into a task | Recognition > recall |
| Raw register value + Unit-ID + address | 3 — Detail | Tech cross-checks against VictronConnect or a multimeter on-site — needs the real register, not an abstracted % | Progressive disclosure — hidden until asked for |
| Trend graph, 7–30 days, for the flagged metric | 3 | Gradual drift vs. step-change implies different repairs | Dual-coding; change-blindness mitigation |
| RUL estimate + confidence interval | 2/3 | Decides fix-now vs. next scheduled visit | Honest uncertainty, not false precision |

### Deliberately left out (vs. the homeowner app)
Decorative SOC ring animation, conversational "Ask AI" chat framing, marketing copy, multi-tab exploration. A technician wants one dense triage screen with a drill-down, not a browsing experience — clutter here is extraneous cognitive load, not delight.
