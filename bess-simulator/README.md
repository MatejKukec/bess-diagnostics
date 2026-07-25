# BESS Diagnostics Simulator

Physics-based BESS telemetry simulator: REST + WebSocket API + CLI. No ML —
every number is either a real algorithm's output (Kalman filter, coulomb
counting, Arrhenius, rainflow+Miner's, a Wiener-process RUL model, EWMA
control charts) run against simulated register data, or — for the two
methods whose real inputs are hardware-gated even on the real system — a
directly authored value.

Two build passes are in this repo:
- **Day 1** (original scope): simulator authors each method's *output*
  directly per scenario.
- **v2** (this pass): the simulator authors *ground-truth battery physics*
  per scenario, samples *noisy registers* from it, and runs *real algorithms*
  over those registers to derive each method's output. See
  `docs/day1b-diagnostics-engine-design.md` for the design and
  `docs/day1b-diagnostics-engine-design.md`'s status note at the top for what
  actually shipped vs. what was originally proposed.

This is the simulator module only. The mobile app (Day 2) lives in a sibling
`bess-mobile` repo. `POST /api/ask` (Day 3 stretch) is built here — see
"AI Assistant grounding" below.

## Setup (Windows / PowerShell)

```powershell
cd bess-simulator
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
```

If PowerShell blocks the activation script, run this once as yourself (not
admin) and retry: `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`.

## Run it

```powershell
simulator start --scenario cell-imbalance --port 8080 --tick-seconds 4
simulator status
simulator list
simulator stop
```

`start` spawns the API as a detached background process and writes a pidfile
to `~\.bess-simulator\simulator.json` (log at `simulator.log` in the same
folder). On activation (or `simulator start`), the engine replays a full
simulated year of hourly ground-truth + register + algorithm ticks in well
under a second, so every estimator is already converged by the time the
command returns — not starting from zero.

## Verify it's working

```powershell
simulator start --scenario cell-imbalance
curl.exe http://localhost:8080/api/health-score
```

Expect something like `{"score":85,"methodsLive":5,"capped":true,...}` — a
score in the mid-70s to high-80s, Good band, `capped:true` (M8's cell-balance
flag is active). Scores are **not pinned exactly** in v2 — they come from
real, noisy estimation, so they land in a band, not on one integer. See
"Scenario bands" below for what each scenario should land in.

Confirm the WebSocket stream separately:

```powershell
python scripts/ws_smoke_test.py
```

Prints 3 live ticks, 4 seconds apart, with `healthScore`, `homeStats`,
`registers`, and all 9 methods' `{id, value, watch}`.

Or run everything at once:

```powershell
.\scripts\full_smoke_test.ps1
```

If Windows refuses to run it ("is not digitally signed" / `UnauthorizedAccess`)
— normal for a `.ps1` extracted from a downloaded zip, which gets flagged
separately from your execution policy setting:

```powershell
Unblock-File -Path .\scripts\full_smoke_test.ps1
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```

or, without changing any persistent setting: `powershell -ExecutionPolicy Bypass -File .\scripts\full_smoke_test.ps1`.

## What's simulated at the register level

`GET /api/registers` exposes the noisy register reads the algorithms
actually consume — not authored values:

| Register | Spec ref | Simulated as |
|---|---|---|
| `v` — pack voltage | V(259) | OCV(soc) + i·R/1000 + sensor noise |
| `i` — pack current | I(261) | daily solar-charge/discharge sine + a brief load-step pulse every ~15 min + sensor noise |
| `t` — pack temp | T(262) | ground-truth trend + sensor noise |
| `soc` | SOC(266) | coulomb integral of `i` over effective capacity |
| `cellV[4]` | 1290/1291 | `v`/4 ± natural spread, cell 4 offset by the scenario's imbalance target |
| `chargeCycles` | ChargeCycles(284) | monotonic, from throughput |
| `chargedEnergyWh` / `dischargedEnergyWh` | ChargedEnergy(302)/DischargedEnergy(301) | monotonic, from `v·i·dt` |
| `nameplateAh` | Capacity(309) | constant (200 Ah) |

The load-step pulse exists specifically so M5 (a transient-response
technique) has a genuine, sharp Δi to key off — the smooth daily sine alone
has no fast current changes at any sampling rate.

## Algorithms (real, per method)

| Method | Algorithm | Registers used |
|---|---|---|
| M1 | OCV inversion (per the OCV-SOC curve) + scalar Kalman filter for SOC; SOH cross-referenced from M2's fitted capacity | v, i, soc |
| M2 | Coulomb counting between SOC checkpoints, EWMA-smoothed | i, soc, v |
| M3 | Arrhenius: `k(T) = exp[(Ea/R)(1/T_ref − 1/T)]` | t |
| M5 | Multivariate least-squares regression of Δv on **both** Δi and Δsoc (separates the ohmic drop from the OCV/SOC confound) | v, i, soc |
| M6 | Simplified 4-point rainflow counting + Miner's rule (`D = Σ 1/N(DoD)`) | soc history |
| M7 | Wiener-process degradation model; closed-form first-passage-time mean/variance (Inverse Gaussian) | fitted SOH trend |
| M8 | EWMA control chart on cell-voltage spread | cellV |
| M4, M9 | Unchanged from Day 1 — authored target ± noise. Their real inputs (ambient temp, solar irradiance) are hardware-gated even on the real system. | — |

`docs/day1b-diagnostics-engine-design.md` has the full design and the
per-algorithm formulas. `tests/test_algorithms.py` verifies each one against
a hand-computable synthetic case, independent of any scenario story.

## Scenario bands

Scores are approximate (real estimation, not authored), so these are ranges,
verified across 25 random seeds per scenario — not just one or two spot
checks. An earlier pass here had scenarios that *usually* landed in the
right band but occasionally crossed a boundary (a mean 2-3 points clear of
the line isn't enough headroom once you check more than a couple of runs) —
see `ISSUES.md` #9. See `tests/test_engine.py::SCENARIO_BANDS`.

| Scenario | Score range (25-seed min–max) | Band | Flags |
|---|---|---|---|
| `baseline` | 93–99 | Excellent | none |
| `cell-imbalance` | 76–85 | Good | M8 only |
| `thermal-stress` | 53–68 | Watch | M3, M4 (+ incidental) |
| `capacity-fade` | 52–61 | Watch | M1, M2, M7 |
| `multi-fault` | 26–35 | Fault | several |

**Every scenario is fully deterministic**, including across scenario
switches within a running session. `activate_scenario()` reseeds its RNG
per `(base_seed, scenario_id)` rather than continuing one shared stream, so
activating `thermal-stress` gives the same result whether it's the first
scenario this session or the fifth — switch order and switch history don't
affect the outcome. `pytest`'s fixed-seed checks and any live
`POST /api/scenario/{id}/activate` sequence are checking the same thing.
(This wasn't always true — see `ISSUES.md` #9 for the bug this replaced.)

## REST API

| Endpoint | Returns |
|---|---|
| `GET /api/status` | `{running, scenario, uptime_s}` |
| `GET /api/scenarios` | `[{id, name, description}]` — all 5 |
| `POST /api/scenario/{id}/activate` | switches the active scenario |
| `GET /api/health-score` | `{score, methodsLive, capped, updatedAt}` |
| `GET /api/methods` | `[Method, ...]` — all 9, exact mobile-app shape |
| `GET /api/methods/{id}` | single `Method` |
| `GET /api/methods/{id}/history?range=7d\|30d\|90d\|1yr` | `{id, points: [{t, v}]}` |
| `GET /api/home-stats` | `{soc, powerFlowW, packTempC, runtimeMin}` |
| `GET /api/registers` | current register snapshot (see table above) |
| `GET /api/registers/history?range=` | `{v, i, t, soc}`, each a `[{t, v}]` series |
| `WS /ws/live` | pushes a `tick` message every `--tick-seconds`, includes `registers` |
| `POST /api/ask` | `{question}` → `{answer, citations}` — see "AI Assistant grounding" below |

## AI Assistant grounding

`POST /api/ask` always returns a grounded `{answer, citations}` — never a raw
model response, never a 500 from the LLM leg:

1. **Pattern-matched (always available, no config).** `assistant.py` keyword-matches
   the question against the 9 methods' short names (e.g. "resistance", "capacity",
   "cell balance"); on no match it grounds in whichever method is currently
   flagged (`watch: true`); with nothing flagged, it summarizes the health
   score. Same plain-language `message`/`action` text Details already shows —
   no method codes, per FINAL spec §5.2.
2. **Claude API (optional).** Set `ANTHROPIC_API_KEY` and the same request
   instead forwards the question + a telemetry snapshot (every method's
   value/state + the health score) to `claude-sonnet-5` with a system prompt
   constraining it to that snapshot and requiring `{answer, citations}` JSON
   back. Any failure — no key, network error, timeout, malformed JSON —
   silently falls back to path 1.

```powershell
$env:ANTHROPIC_API_KEY = "sk-ant-..."   # optional; unset = pattern-matched only
simulator start --scenario cell-imbalance
curl.exe -X POST http://localhost:8080/api/ask -H "Content-Type: application/json" -d '{\"question\":\"how is my battery capacity?\"}'
```

No new dependency for the Claude API call — it's a plain `httpx` POST
(already a dependency), not the `anthropic` SDK, per the lean-mode ladder
("already-installed dep solves it").

## Testing

```powershell
pytest tests/ -v
ruff check .
ruff format --check .
mypy src/
```

52 tests: per-algorithm correctness against hand-computable synthetic cases
(`test_algorithms.py`), scenario-band + watch-flag behavior including
stability across live ticking (`test_engine.py`), every REST route's
happy + error path including the register endpoints (`test_api.py`), and
the `/api/ask` pattern-matcher's keyword/flagged-fallback/no-flags cases
(`test_assistant.py`). `ruff check`, `ruff format --check`, and
`mypy --strict` are all clean.

## Real bugs found building this (kept here on purpose)

Three genuine correctness bugs surfaced during development, not just style
nits — worth recording since they're the kind of thing that would otherwise
silently produce a demo that *looks* fine but is quietly wrong:

1. **Coulomb counter double-counted its first checkpoint's charge**, inflating
   the very first capacity estimate and everything downstream via the EWMA.
2. **M5's resistance estimate was biased toward zero** by naively regressing
   Δv on Δi alone when both carry measurement noise (errors-in-variables
   attenuation bias) — fixed by regressing on both Δi and Δsoc.
3. **A load-step pulse meant to give M5 a genuine transient was point-sampled
   instead of time-averaged** — correct at 4-second live-tick spacing, but
   at hourly warm-up spacing it occasionally applied a 10-second, 8A pulse as
   if it ran for a full hour, corrupting that step's current and SOC
   integration and biasing M5 high across every scenario, including
   `baseline` (which should never flag anything).

All three were caught by feeding each algorithm a synthetic case with a
known ground truth and checking the recovered estimate — not by eyeballing
output. `tests/test_algorithms.py` keeps that discipline as a running test,
not a one-time check.

## Security notes

No auth, no rate limiting. This binds to `127.0.0.1` for a single local demo
client — the dev plan (§7) explicitly puts cloud/ops and multi-instance
concerns out of scope for the 3-day build. If this ever serves real telemetry
beyond a local demo, add auth on the WS upgrade and REST routes before
exposing it past localhost (see the `api-secrets-management` skill, §1/§5)
rather than relying on network isolation alone.

## Project layout

```
bess-simulator/
├── src/bess_simulator/
│   ├── models.py         # Pydantic wire models (camelCase alias to match the mobile app)
│   ├── registers.py      # ground-truth physics + noisy register sampling
│   ├── algorithms/       # one real algorithm per file — M1, M2, M3, M5, M6, M7, M8
│   ├── scenarios.py      # 5 authored scenarios: ground truth (7 methods) + legacy targets (M4/M9)
│   ├── engine.py         # tick loop: registers -> algorithms -> Method/HealthScore
│   ├── config.py         # pydantic-settings — BESS_SCENARIO / BESS_TICK_SECONDS / ANTHROPIC_API_KEY
│   ├── assistant.py      # POST /api/ask grounding — pattern-matched + optional Claude API
│   ├── api.py            # FastAPI: REST routes + WS broadcast loop
│   └── cli.py             # Typer: start/stop/list/status over a pidfile
├── tests/
│   ├── test_algorithms.py  # per-algorithm correctness, synthetic ground truth
│   ├── test_engine.py       # scenario bands, watch flags, live-tick stability
│   ├── test_api.py           # every REST route
│   └── test_assistant.py      # /api/ask pattern-matcher cases
├── docs/day1b-diagnostics-engine-design.md
└── scripts/
    ├── ws_smoke_test.py
    └── full_smoke_test.ps1
```

## What's next (not built this pass)

The mobile app's Day 3 work (Settings, disconnected-state banner, the AI
Assistant screen calling this module's new `/api/ask`) lives in the sibling
`bess-mobile` repo. Nothing further is planned on the simulator side per
`BESS_App_3Day_Development_Plan.md`.
