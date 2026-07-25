# BESS Diagnostics

Physics-based diagnostics for a home battery storage (BESS) system — no ML,
no training data. Every number on screen is either a closed-form physics/math
result or a recursive estimator (Kalman filter, coulomb counting, Arrhenius
aging, rainflow + Miner's rule, a Wiener-process RUL model, EWMA control
charts) running against telemetry, parameterized from datasheet constants or
the system's own live data.

Two independently-deployable modules, one contract between them:

| Module | What it is | |
|---|---|---|
| [`bess-simulator/`](bess-simulator/) | Physics-based telemetry simulator — Python, FastAPI, REST + WebSocket + CLI | [README](bess-simulator/README.md) |
| [`bess-mobile/`](bess-mobile/) | Field/homeowner app — React Native + Expo, ported from a web mockup | [README](bess-mobile/README.md) |

The simulator stands in for a real Victron-based install (battery monitor,
MPPT, inverter-charger, grid meter) so the app can be built and demoed
without real hardware. Swapping it for a real telemetry backend later is a
drop-in — the mobile app only ever talks to the documented REST/WebSocket
contract below, never to simulator internals.

## Architecture

```mermaid
flowchart LR
    A["bess-mobile\nReact Native + Expo"] <-->|REST + WebSocket| B["bess-simulator\nFastAPI"]
    B --> C["registers.py\nsimulated telemetry"]
    C --> D["algorithms/\nKalman · coulomb · Arrhenius\nrainflow · Wiener RUL · SPC"]
    D --> B
    B -. optional .-> E["Claude API\nclaude-sonnet-5"]
```

`POST /api/ask` always returns a grounded answer from live telemetry —
pattern-matched by default, upgraded to a Claude API call only if
`ANTHROPIC_API_KEY` is set on the simulator. The mobile app calls one
endpoint either way; it never needs to know which one answered.

## The 9 diagnostic methods

| ID | Method | What it measures |
|---|---|---|
| M1 | Cell Health | State of health — ECM + Kalman filter |
| M2 | Capacity | Usable capacity / fade — coulomb counting |
| M3 | Thermal Aging | Temperature-accelerated aging — Arrhenius model |
| M4 | Pack Temperature | Thermal margin to the safety limit — lumped RC model |
| M5 | Internal Resistance | DC resistance drift — regression on load transients |
| M6 | Cycle Life | Cumulative wear — rainflow counting + Miner's rule |
| M7 | Remaining Life | RUL with uncertainty — Wiener-process degradation model |
| M8 | Cell Balance | Cell-voltage spread — EWMA/SPC control chart |
| M9 | Solar Performance | PV performance ratio vs. irradiance |

These roll up into a single 0–100 **BESS Health Score** (see `docs/BESS_Diagnostics_App_Spec_FINAL.md` §3 for the weighted formula and banding).

## Quickstart

```bash
# terminal 1 — simulator
cd bess-simulator
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\Activate.ps1
pip install -e ".[dev]"
simulator start --scenario cell-imbalance

# terminal 2 — mobile app
cd bess-mobile
npm install
cp .env.example .env   # point EXPO_PUBLIC_API_BASE_URL at the simulator
npx expo start
```

Full setup (Windows/PowerShell specifics, running without a physical phone,
troubleshooting) is in each module's own README — that's the source of
truth, not this file.

## Status

All three build days (per `docs/BESS_App_3Day_Development_Plan.md`) are
complete: simulator + 5 scenarios (Day 1), Home/Details/Trends live over
REST+WS (Day 2), Settings/scenario-switcher/AI Assistant/disconnect handling
(Day 3). Each module's `ISSUES.md` is the running log of what was found,
fixed, and deliberately deferred — including a few real gaps that are
documented rather than papered over (e.g. no `GET /api/health-score/history`
endpoint yet, so Trends shows an honest empty state instead of fabricated
data).

## Design docs

The original planning documents, kept in the repo since both module
READMEs cite them by section (`FINAL spec §5.2`, `dev plan §Day 3 AM`, etc.):

- [`docs/BESS_Diagnostics_App_Spec_FINAL.md`](docs/BESS_Diagnostics_App_Spec_FINAL.md) — the authoritative product spec: information architecture, Health Score formula, page-by-page UI spec
- [`docs/BESS_App_3Day_Development_Plan.md`](docs/BESS_App_3Day_Development_Plan.md) — the build plan: tech-stack decisions, the REST/WS module contract, day-by-day schedule
- [`docs/Home_BESS_Physics_Diagnostics_Spec.md`](docs/Home_BESS_Physics_Diagnostics_Spec.md) — the original technician-first spec, superseded by FINAL (kept for history; FINAL spec's own intro explains what changed and why)
- [`docs/HomeApp.jsx`](docs/HomeApp.jsx) — the original React web mockup `bess-mobile` was ported from (theme tokens, component structure)
