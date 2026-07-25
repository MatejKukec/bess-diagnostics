# Project Issue Tracker

## Open Issues
| # | Date | Issue | Attempt | Status | Notes |
|---|------|-------|---------|--------|-------|
| 10 | 2026-07-25 | Running bare `pytest` (no path) from the repo root also collects `scripts/ws_smoke_test.py` as a test module — it has a module-level `asyncio.run(main())` that tries to connect to a live simulator, so collection fails with `ConnectionRefusedError` when nothing's running. | None — didn't add a `pyproject.toml` `[tool.pytest.ini_options] testpaths` restriction, since that's an unrelated pre-existing repo config gap, not something Day 3 touched. | Open | Run `pytest tests/` (as the README's "Testing" section already shows), not bare `pytest`. One-line fix if this keeps tripping people: add `testpaths = ["tests"]` under `[tool.pytest.ini_options]` in `pyproject.toml`. |

## Scope notes (not bugs — Day 3 additions)

- **`POST /api/ask`** (dev plan §Day 3 AM stretch): built. Pattern-matched
  grounding is always on; the Claude API leg only activates if
  `ANTHROPIC_API_KEY` is set, and falls back silently on any failure. See
  README "AI Assistant grounding". The Claude-API leg itself wasn't
  exercised against a real key in this pass (no key available in the build
  environment) — `test_api.py::test_ask_returns_grounded_answer_and_citations`
  and all of `test_assistant.py` cover the pattern-matched path, which is
  also what runs by default with no configuration.
- **Dead-code audit (2026-07-25)**: `ruff check` (F401/F841 etc.) and
  `vulture` (installed temporarily, not added as a dependency) at both
  60%-confidence and 0%-confidence found nothing outside `api.py`, `cli.py`,
  and `models.py` — and everything flagged there is a framework false
  positive (FastAPI route handlers, Typer commands, and Pydantic model
  fields are all "unused" to static analysis but invoked externally via
  HTTP, the CLI, and JSON serialization respectively). One genuine borderline
  case, reviewed and kept: `cli.py`'s `SimState.started_at` is written to the
  pidfile but never read back by any command — left as-is since it's
  low-cost, human-debuggable metadata in a small state file, not code adding
  real complexity. No changes made on this side of the project.

## Resolved Issues
| # | Date Opened | Date Resolved | Issue | Fix Applied | Confirmed |
|---|-------------|---------------|-------|-------------|-----------|
| 1 | 2026-07-19 | 2026-07-19 | `ws_smoke_test.py` got `ConnectionRefusedError` on Windows | Root cause was environment-specific (background process not surviving); resolved once the diagnostics-engine-v2 rebuild replaced the affected code path | Yes — user ran it on their Windows machine, got live ticks with correct `cell-imbalance` data (healthScore 85, m8 watch=true, cell 4 register visibly offset) |
| 2 | 2026-07-19 | 2026-07-19 | Coulomb counter (M2) double-counted its first checkpoint's charge | Reset `_ah_since_checkpoint` when the first checkpoint is initialized | Yes — synthetic-capacity test in `test_algorithms.py` |
| 3 | 2026-07-19 | 2026-07-19 | Ground-truth current amplitude (0.12C) produced ~92% daily SOC swings, pinning against clip bounds | Recalibrated to 0.033C (~25% daily DoD) | Yes — direct SOC-trajectory check |
| 4 | 2026-07-19 | 2026-07-19 | M5 (resistance) falsely flagged in every scenario including `baseline` | Two compounding causes: (a) single-sample `\|Δv/Δi\|` ratio is a biased estimator once noise is comparable to signal, and (b) the same current driving the ohmic drop also moves SOC/OCV, confounding a naive Δi-only regression. Fixed with a rolling-window multivariate least-squares regression on both Δi and Δsoc | Yes — synthetic OCV-drift test in `test_algorithms.py` |
| 5 | 2026-07-19 | 2026-07-19 | M5 drifted and re-flagged during live ticking even after the above fix | Live ticks (4s) carry negligible true Δi against a 24h cycle period, so unfiltered Δi is pure sensor noise; window also transitioned through a shrinking, noise-contaminated qualifying subset before freezing. Fixed by gating M5 to coarse-grained samples only (`RESISTANCE_MIN_DT_S`) and requiring a large qualifying-sample count before trusting the regression | Yes — 500-live-tick stability check, `baseline` stays unflagged throughout |
| 6 | 2026-07-19 | 2026-07-19 | M5 still showed a consistent ~30-55% positive bias from a cold start, across 8 random seeds | `_load_step_pulse` was point-sampled and applied as if constant for the full `dt_s` step; correct at 4s live-tick spacing but corrupted ~1% of hourly warm-up steps that happened to sample inside the pulse window (an 8A/10s blip applied as if 8A/hour). Fixed by time-averaging the pulse's contribution over `[elapsed_s - dt_s, elapsed_s]` | Yes — re-ran the 8-seed sweep, errors now small and symmetric (not one-directional) |
| 7 | 2026-07-19 | 2026-07-19 | `thermal-stress` scenario's score shifted from Watch (58) to Good (75) band after the M5 fixes corrected an artificial score-suppression bug | Retuned `soh_pct` target (94.5 → 92.0) empirically against the corrected engine | Yes — engine + live-tick stability re-check |
| 8 | 2026-07-19 | 2026-07-19 | M1 (SOH) occasionally displayed >100% | Clamped `_current_soh_pct()` at 100.0 — a noisy capacity estimate can statistically overshoot nameplate | Yes |
| 9 | 2026-07-19 | 2026-07-19 | `thermal-stress` scored 47 (Fault) on the user's actual Windows run, despite passing on my machine — smoke test's own scenario-switch sequence + background WS tick timing adds variance beyond single fresh-engine testing | Systematically re-swept all 5 scenarios' targets across 20-25 seeds each (not just 1-2 spot checks) for real margin above/below their band boundaries, not just a passing mean. Retuned `baseline`, `cell-imbalance`, and `thermal-stress` — the first two had the same thin-margin problem, just not yet observed | Yes — 25-seed sweep per scenario, all bands now hold with ≥2 points of margin on the tightest boundary |
| 9 | 2026-07-19 | 2026-07-19 | `thermal-stress` landed in Fault band (score 47) instead of Watch during a live scenario-switch sequence — user's `full_smoke_test.ps1` run caught this, pytest's fixed-seed test didn't | Root cause was architectural, not a tuning problem: `activate_scenario()` reused one continuously-advancing RNG across switches, so a scenario's warmup replay depended on switch history, not just its own seed+id. Initially mitigated by retuning `soh_pct` (92→95→93) against the observed variance, but that only reduced the odds, it didn't fix the cause. Real fix: `activate_scenario()` now reseeds deterministically per `(base_seed, scenario_id)` via `crc32`, so a scenario's warmup no longer depends on what was active before it | Yes — confirmed identical scores for the same (seed, scenario_id) across multiple different switch paths, starting scenarios, and seeds (7, 42, 999). Switch order provably no longer affects the result |
