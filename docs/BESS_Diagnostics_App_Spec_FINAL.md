# Home BESS Diagnostics App — Final Spec

No ML, no training datasets. Every method is closed-form physics/math or a
recursive estimator parameterized from datasheet constants or the system's own
live telemetry. Built as one clean, jargon-free experience for both technician
and owner use — register-level/method-internal data is deferred to an advanced
view (§8), not shown inline. This is a reversal from the original
technician-first framing; see §5.2 and §8 for what changed and why.

*Revision note: this pass simplified Details from an always-visible diagnostic
trace to a plain-language drill-down, moved Settings from a bottom sheet to a
centered modal, relocated the display-mode toggle into Settings, and trimmed
Home's header and several in-UI captions. Sections below are updated to match
the actual build; changes are called out inline rather than silently folded in.*

---

## 1. Sensors / Data Sources

| Source (Victron object) | Parameters | Registers | Status |
|---|---|---|---|
| Battery monitor / BMS | Voltage, current, SOC, temp, alarms | 259, 261, 262, 266 | Available now |
| Battery BMS (cell-level) | Min/max cell voltage, min/max cell temp, balancer status | 1290, 1291, 318, 319, 1323 | Available now, pack-dependent |
| MPPT solar charger | PV voltage, PV current, charger state, yield | 776–785 | Available now |
| Multi/Quattro inverter-charger | AC V/I/Hz/P per phase, DC bus | vebus block | Available now |
| Grid meter | Per-phase V/I/P, import/export energy | 2600–2608 | Available now |
| System aggregator | PV/AC/grid totals, battery DC power | system block | Available now |
| Ambient temperature sensor | Enclosure/room temp | temperature service | Needs hardware add — required for M4 |
| Solar irradiance sensor (IMT) | W/m² | 3600 | Needs hardware add — required for M9 |
| Gas sensor (H2/CO/CO2) | Off-gas concentration | — | Needs hardware add — Phase 2 (M10) |

---

## 2. Diagnostic Methods — Inputs & Outputs

| ID | Method | Inputs | Output |
|---|---|---|---|
| M1 | ECM + Kalman filter | V(259), I(261), T(262); ECM params from pulse-test/datasheet | **Cell SOH (%)** with uncertainty, estimated OCV |
| M2 | Coulomb counting + capacity fade | I(261) integrated; ChargeCycles(284); ChargedEnergy(302)/DischargedEnergy(301); Capacity(309) | Usable capacity (Ah), capacity-fade (%), round-trip efficiency (%) |
| M3 | Arrhenius thermal-aging model | Pack T(262) time series; elapsed time; activation energy Ea (datasheet) | Temperature-accelerated aging multiplier k(T), projected %/yr calendar loss |
| M4 | Lumped thermal RC model | I(261); resistance (M5); ambient T; thermal resistance/mass (datasheet) | Predicted temp trajectory, residual, thermal margin to derate limit |
| M5 | DC resistance trend | Sequential (V,I) pairs at transients — V(259), I(261) | Internal resistance (mΩ), trend (%Δ/30d) |
| M6 | Rainflow counting + Miner's rule | SOC(266) series; mfr DoD-vs-cycle-life curve | Cumulative damage fraction D, cycles/time to D=1 |
| M7 | Wiener/Gamma degradation + Bayesian RUL | Degradation series from M2/M5/M6; failure threshold; priors from datasheet EOL spec | RUL distribution, point estimate, confidence interval |
| M8 | SPC (CUSUM/EWMA) on residuals | Residuals from M1, M4, M5 vs. their own baselines | Anomaly flag, onset-time estimate |
| M9 | PV performance ratio + soiling physics | Irradiance(3600); PV V/I/P(776+); panel temp coeff γ; STC rating | Expected vs. measured power, PR (%), soiling-loss estimate |
| M10 | Gas-sensing + threshold thermal-runaway warning | Gas concentration, enclosure T/pressure | **Not implemented** — Phase 2, needs hardware |

---

## 3. BESS Health Score

A single composite number (0–100) answering "how sound is this asset," distinct
from SOC ("how full is it right now"). Never share a hero slot with SOC — different
questions.

### 3.1 Formula

```
margin_i = clip((current_i − EOL_threshold_i) / (nominal_i − EOL_threshold_i), 0, 1)

Inputs (asset-condition methods only):
  M1  SOH margin              w = 0.25
  M5  resistance margin       w = 0.20   (1 − resistance growth toward EOL threshold)
  M4  thermal margin          w = 0.15   (headroom to derate limit ÷ design headroom)
  M6  cycle-life margin       w = 0.15   (1 − Miner's-rule damage fraction D)
  M7  RUL margin              w = 0.25   (RUL ÷ design life)

BaseScore = 100 × Σ(w_i × margin_i)

DisplayScore = BaseScore, capped:
  ≤ 85 if any monitored method is in Watch state (M8 flag)
  ≤ 60 if any monitored method is in Fault state
```

M3 excluded — already feeds M7's projection; including it again double-weights
thermal aging. M9 excluded — plant/PV-level, not a BESS asset-condition term.

### 3.2 Bands

| Score | Band |
|---|---|
| 90–100 | Excellent |
| 70–89 | Good |
| 50–69 | Watch |
| <50 | Fault |

### 3.3 Worked example

margins: M1=0.81, M5=0.95, M4=0.85, M6=0.88, M7=0.62

```
BaseScore = 100 × (0.25×0.81 + 0.20×0.95 + 0.15×0.85 + 0.15×0.88 + 0.25×0.62)
          = 100 × (0.2025 + 0.19 + 0.1275 + 0.132 + 0.155)
          = 80.7 ≈ 81
```

M8 has an active Watch flag (cell-4 voltage spread) → cap is 85, doesn't bind
here (81 < 85). **DisplayScore = 81, band = Good**, with 1 issue flagged — the
number and the flag can disagree, and that's correct: overall condition is
good, one thing needs attention.

### 3.4 Stale-data handling

If a method's input hasn't refreshed within its expected window (5 min for
fast terms — M1, M5; 30 min for slow terms — M4, M6, M7), exclude that term
from the sum and **renormalize remaining weights proportionally**. Surface a
confidence tag: `Score confidence: 4/5 methods live`. Never compute silently
on stale data and present it as current.

---

## 4. Information Architecture

**4 pages.** No more, no fewer — Hick's Law, and a near-empty 5th tab (Alerts)
wastes a nav slot most of the time.

| # | Page | Job |
|---|---|---|
| 1 | Home | Perceive — one score, one glance, entry point |
| 2 | Details | Comprehend, per-method — all 9 methods, drill-down |
| 3 | Trends | Comprehend, cross-method/over-time |
| 4 | AI Assistant | Query layer, grounded in the same data |

**1 sheet + 1 modal, not pages** (opened from icons, not nav):
- **Issues sheet** (bottom sheet) — from Home's bell. Filtered list of Watch/Fault methods, links into Details.
- **Settings modal** (centered popup, not a bottom sheet) — from Home's gear. Display mode (light/dark), site & register mapping, notification thresholds, user profile, data sources.

---

## 5. Page Specs

### 5.1 Home

1. Header — page title + gear icon only. Site name, sync-freshness, and live-method-count were cut for a cleaner top bar. **Open item:** freshness now has no home anywhere in the app — revisit before shipping if stale-data trust matters (§3.4, §6 both still assume it exists somewhere).
2. **BESS Health Score** hero — number + `/100` inside the ring, nothing else. Band label and "weighted across N methods" caption both removed; the ring's fill color still carries the state signal (success/warning/danger), so nothing is lost, just untextualized.
3. Four stat tiles, 2×2 grid, each icon + label + number: state of charge, power flow, pack temperature, runtime remaining. Same tier as SOC — operational glance, not a diagnostic method output, so it doesn't compete with Details.
4. Issue strip inside the Health Score card (bell icon + count) → Issues sheet. **Empty state:** "All systems normal," calm check, not blank.

### 5.2 Details

**Grid, not a list.** 3×3, one tile per method. Each tile shows exactly three
things — status indicator, short name, one number — and nothing else. Color is
reserved for the flagged tile only; calm tiles use a muted neutral check, not
green, so color stays a genuine abnormal-state signal rather than decoration
repeated nine times.

Tap a tile → full-page drill-down (back arrow, not an accordion/sheet):

1. Value, large
2. Plain-language range context ("Healthy: above 80%") — replaces the old raw threshold number
3. One direct sentence, plain language — **no method names, no M-codes, no jargon**
4. 7-day trend chart, in context
5. Recommended action — even calm methods say "No action needed"

**Removed this pass, not forgotten:** method tag ("M1 · ECM + Kalman filter"),
confidence/last-updated timestamp, raw register + Unit-ID. This is a genuine
reversal of the original technician-verification requirement (cross-checking a
value against a multimeter on-site) — see §8 for where that requirement goes if
it's still needed.

The row-naming fix from the previous pass still holds, trivially: "Cell Health"
can't collide with the page-level Health Score anymore since method codes
aren't shown at all.

### 5.3 Trends

Different job from Details — cross-method, over-time — or it's a redundant tab.

1. **Health Score history** — the composite over time. Doesn't exist anywhere else; single most valuable chart on this page.
2. Time range: 7d / 30d / 90d / 1yr
3. Overlay picker — plot 2–3 methods together (e.g. resistance vs. temperature) to eyeball correlation
4. DoD cycle histogram — what M6's rainflow counter actually consumed
5. *(v2, named not built)* environmental overlay (ambient temp/irradiance) + service-visit annotations on the timeline

In-UI captions that named methods directly ("Feeds M6 · Rainflow + Miner's
rule," "Normalized per method — shape comparison, not absolute scale") were
trimmed from the chart cards for a cleaner read. The underlying mapping is
unchanged and still documented in §2 — this is a presentation cut, not a wiring
change. Charts also picked up a real polish pass: subtle gridlines, a soft area
fill + end-point dot on the Health Score line, and value labels on the
histogram bars.

### 5.4 AI Assistant

1. Chat interface. **Suggested prompts cut this pass** — cleaner first screen, just the input, no chip row.
2. RAG over the project's own docs — register CSVs, this spec, vendor Modbus docs
3. Tool-calling into the live engine — live telemetry, not just static docs
4. **Citations per answer** — which method/register backed the claim. Biggest trust lever available. Still shown, as small tags under the one built exchange.
5. Deep-link entry — "Ask about this" button on a Details row opens AI Assistant pre-loaded with that method's context — not built yet
6. Report/note drafting — "Draft report" button is present in the UI, not wired to a real flow yet
7. Scope line, always visible — "Grounded in this system's telemetry + docs" — built, stays pinned at the top
8. **Escalation affordance cut this pass.** Open risk, not resolved: there's currently no fallback path when the assistant should express low confidence. Worth reintroducing before this handles real questions instead of a scripted demo exchange.

---

## 6. Empty / Error States

| Situation | Behavior |
|---|---|
| Zero issues | Home bell shows calm "All systems normal" confirmation, not blank |
| Sensor dropout mid-calculation | Hold last-known-good value for that term; flag **Stale** past its refresh window; exclude from Health Score once stale, renormalize weights |
| Method ran on incomplete input | Diagnostic trace shows reduced confidence, not a hidden caveat |
| AI Assistant low confidence | **Unresolved.** Escalation affordance was cut from the UI this pass — no current fallback for a low-confidence answer. Flagged, not solved. |

---

## 7. Design System Notes

- **Aura tokens** used exactly (accent `#4AC3FF`, state colors, Instrument Sans) — never substituted.
- **Light default, dark toggle — now lives in Settings, not the header.** Outdoor readability still wins by default. Moving the toggle out of the top bar is what let the header shrink to page title + gear only. Light mode reuses Aura's own tokens role-swapped (bg↔text), with one derived exception: `--text2` needs a darker neutral than Aura's `#A6A9B1` to hit 4.5:1 on white.
- **Alarm-fatigue discipline, tightened.** Only the genuinely flagged item gets color at all now — calm items use a muted neutral icon, not green. The first pass used green for every OK state; this pass reserves color strictly for the abnormal case, which is closer to Aura's own "color is functional" principle than the original build was.
- **Touch targets** sized above standard 44px consumer minimums (48–56px) across nav, rows, and modals.
- **Progressive disclosure** — Overview→Area→Unit→Detail (ISA-101-style) still governs every page, but Detail (§5.2) no longer means "raw registers" — it means one plain-language explanation. Register-level depth is deferred; see §8.

---

## 8. Advanced / Technician View (deferred, not built)

This section inverted from the previous pass. It used to describe filtering
*down* from a technician-grade default to a simpler owner view. That's now
backwards: the simplified, jargon-free Details view (§5.2) is the only build,
not a filtered variant of something more detailed.

Raw register + Unit-ID, method names/codes, and confidence/staleness traces —
all real requirements in the original spec, justified by letting a technician
cross-check a value against a multimeter on-site — currently have no home in
the UI at all.

If that verification need is still real, it comes back as an explicit
**Advanced mode**: a Settings toggle, or a long-press/expand affordance on a
Details tile — not a silent addition to the default view everyone sees. Not
built this pass. Noted so it isn't lost, same as before, just pointing the
opposite direction now.
