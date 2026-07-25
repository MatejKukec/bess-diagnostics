# BESS App — 3-Day Modular Development Plan

Two modules, one contract. Simulator ships first because the mobile app can't
be meaningfully tested against anything else — build order follows dependency
order, not effort order.

---

## 1. Tech Stack — decided, not left open

**Simulator: Python + FastAPI.** Go was the alternative — single static
binary is genuinely appealing for a "just run it" CLI story. Python wins on a
3-day clock: FastAPI gives REST + WebSocket + auto-generated OpenAPI docs
almost for free, and numpy makes authoring five physically-plausible
degradation curves fast. Go's advantage (one binary, no runtime) doesn't pay
for itself in 3 days.

**Mobile: React Native + Expo, styled with NativeWind.** Flutter was the
alternative — different language (Dart) means throwing away every JSX
component already built and validated (Home/Details/Trends/AI Assistant all
exist as working React mockups). React Native ports that work directly:
same JSX structure, same component logic, same data model. NativeWind lets
the existing Tailwind className usage carry over almost unchanged. Expo
removes the native-build tax (no Xcode/Android Studio needed day-to-day —
live reload on a physical phone via Expo Go).

**One porting decision, called out because it's not obvious:** the web
mockups use CSS custom properties (`var(--accent)`) for theming. React
Native has no CSS variables. Port the `DARK`/`LIGHT` JS objects as-is, but
thread them as a plain `theme` object (via a small context or prop drilling)
and reference `theme.accent` etc. directly in style objects — same values,
different plumbing.

**Charts port almost for free.** `react-native-svg` exposes `Svg`, `Circle`,
`Polyline`, `Rect`, `Line`, `Text` — the exact primitives the web
`LineChart`/`BarChart`/ring components already use. Expect near-line-for-line
ports, not rewrites.

**One addition beyond the web mockup:** `@react-navigation/native-stack` for
the Details grid → drill-down. The web version faked this with a `useState`
toggle; a real app should have a real back stack (gesture support, hardware
back button on Android) for close to zero extra code.

---

## 2. Module Boundary — the API contract

This is what makes the two modules actually independent. The mobile app
should never need to know the simulator is Python, or care how a method's
number gets computed — it only knows this shape. **The `Method` JSON shape
is copied directly from the existing mobile mockup's `METHODS` array** —
`id`, `watch`, `short`, `label`, `value`, `rangeLabel`, `message`, `trend`,
`action` — so porting Details requires zero field-renaming.

### REST

| Endpoint | Returns |
|---|---|
| `GET /api/status` | `{running, scenario, uptime_s}` |
| `GET /api/scenarios` | `[{id, name, description}]` |
| `POST /api/scenario/{id}/activate` | switches the active scenario |
| `GET /api/health-score` | `{score, methodsLive, capped, updatedAt}` |
| `GET /api/methods` | `[Method, ...]` — 9 objects, exact mobile-app shape |
| `GET /api/methods/{id}` | single `Method` |
| `GET /api/methods/{id}/history?range=7d` | `{id, points: [{t, v}]}` |
| `GET /api/home-stats` | `{soc, powerFlowW, packTempC, runtimeMin}` |
| `POST /api/ask` | `{question}` → `{answer, citations}` — stretch, see §5 |

### WebSocket

`WS /ws/live` — server pushes every 3–5s:
```json
{ "type": "tick", "healthScore": 81, "homeStats": {...}, "methods": [{"id":"m8","value":"31 mV","watch":true}, ...], "ts": "..." }
```

### CLI

```
simulator start [--scenario ID] [--port 8080] [--tick-seconds 4]
simulator stop
simulator list
simulator status
```

No UI. Start spins up the FastAPI/uvicorn process and writes a pidfile; stop
reads it and kills the process; `list`/`status` query the running instance
over its own REST API.

---

## 3. Scenario Library — X = 5

Five, not more: enough to cover all four Health Score bands and stress-test
whether the alarm-fatigue discipline (one flagged tile stays legible, does it
survive *several*?) without eating into Day 1.

| ID | Story | Score | Band |
|---|---|---|---|
| `baseline` | Everything nominal | ~92 | Excellent |
| `cell-imbalance` | The canonical demo scenario — M8 watch, cell 4 drifting | ~81 | Good |
| `thermal-stress` | Pack running hot, M3/M4 degraded | ~58 | Watch |
| `capacity-fade` | M2/M7 heavily degraded, RUL collapsing | ~55 | Watch |
| `multi-fault` | Several methods flagged at once | ~38 | Fault |

Each scenario is a target trajectory per method; the simulator advances a
small random walk around that trajectory each tick so numbers move, not just
sit static — "live" without needing real hardware.

---

## 4. Day-by-Day Plan

### Day 1 — Simulator

**AM — data model + scenarios**
- `pip install fastapi uvicorn typer pydantic websockets`
- Pydantic models: `Method`, `HealthScore`, `HomeStats`, `Scenario`
- Author the 5 scenarios as data — trend trajectories + derived score inputs, same field shape as the mobile app's `METHODS`
- Tick engine: advance each active scenario's series by one step per tick

**PM — API, WebSocket, CLI**
- FastAPI routes per §2
- Async broadcast loop pushing to connected WS clients every N seconds
- Typer CLI: `start` (spawn + pidfile) / `stop` (read pidfile, kill) / `list` / `status`
- Manual test: curl every REST route; a 5-line `websockets` client to confirm streaming

**Checkpoint:** `simulator start --scenario cell-imbalance` → `curl localhost:8080/api/health-score` returns `{"score":81,...}`; a WS client sees ticks.

### Day 2 — Mobile app core

**AM — scaffold + data layer**
- `npx create-expo-app`, NativeWind + Tailwind config, `react-native-svg`, `lucide-react-native`
- Port `DARK`/`LIGHT` theme objects (see §1's porting note)
- `useSimulator()` hook — REST fetch on mount + WS subscription, exposes `{healthScore, methods, homeStats, connected}`
- Port Home: score ring (react-native-svg), 2×2 stat tile grid

**PM — Details + Trends**
- Port Details: 3×3 grid + drill-down, using `@react-navigation/native-stack` for the back stack
- Port Trends: LineChart/BarChart (near-direct SVG port), range chips, overlay picker
- Wire live WS ticks into Home + Details

**Checkpoint:** app running in Expo Go against the Day-1 simulator over local WiFi; Home/Details/Trends all functional with live data.

### Day 3 — AI Assistant, Settings, integration, polish

**AM**
- AI Assistant: chat UI, scope banner, citation tags
  - **Build first (MVP):** pattern-matched responses keyed to whichever method is currently flagged in the live scenario — still genuinely grounded (reads live state), just not an LLM call
  - **Stretch, if ahead of schedule:** simulator gains `POST /api/ask`, forwards the question + a telemetry snapshot to the Claude API with a system prompt constraining it to that snapshot; mobile app just calls the one endpoint
- Settings: port display-mode toggle (now driving the RN theme object) + add scenario switcher (`POST /api/scenario/{id}/activate`) — this is what ties both modules together live in a demo

**PM — polish + packaging**
- Disconnected/stale state: WS drop or simulator down → explicit "Not connected" on Home, not frozen numbers. This closes the "no home for freshness" gap flagged in the spec doc.
- Smoke test across all 5 scenarios — confirm score/band/tile colors update, confirm `multi-fault` still reads cleanly with several tiles flagged
- README: setup for both modules, how to point the app at the simulator's IP
- 90-second demo script (see §6)

**Checkpoint:** both modules running end-to-end, demo script rehearsed once.

---

## 5. Cut List — priority order if behind schedule

Cut from the top down. Never reach the bottom line.

1. Real Claude API call in AI Assistant → keep the pattern-matched response tied to live scenario state
2. Scenario switcher in Settings → switch scenarios by restarting the CLI with a different `--scenario` flag between demo beats instead
3. Trends page → cut entirely if truly behind. Least load-bearing of the four pages.
4. Disconnected/stale-state handling → accept the open risk, note it in the README instead of building it
5. **Never cut:** Health Score card, Details grid + drill-down, live WebSocket wiring between the two modules. This is the actual thesis of the project — physics-based, grounded, real-time. Everything else is in service of it.

---

## 6. Definition of Done — 90-second demo script

1. `simulator start --scenario baseline` — Home shows ~92, Excellent, no issues
2. Switch to `cell-imbalance` (Settings, or CLI restart per §5) — Health Score drops to 81, bell shows 1 issue
3. Open Details → tap the flagged tile → plain-language message, trend, recommended action
4. Open AI Assistant → ask about it → grounded answer with citation tags
5. Switch to `multi-fault` — grid shows several flagged tiles, still legible, still calm on the unflagged ones

If this runs clean, the project is done for the 3-day budget — everything past
this is the stretch list in §5, not the definition of done.

---

## 7. Skills Reference

Which Claude Code / Cowork skills apply to this build, and why — so tooling
choices are as explicit as the tech-stack choices in §1.

**Used throughout:**

| Skill | Why |
|---|---|
| dev-standards | Applies to every coding task unconditionally, per its own trigger |
| lean-mode | Governs build + talk style for the whole project |
| backend-engineer | FastAPI + WebSocket design is the simulator's core |
| python-engineering | Simulator structure, CLI (Typer), packaging, testing |
| api-secrets-management | FastAPI endpoint validation, WS handling, env-var hygiene |
| data-pandas-numpy | numpy for the 5 scenario degradation curves (§3) |
| frontend-design | RN app layout/visual decisions |
| neuro-ui-design | Drives every screen already built (Cowan/Fitts/Hick's/alarm-fatigue) |
| aura-design-system | Brand tokens, locked in from the mobile mockups |
| react-best-practices | Hooks/re-render discipline for a UI driven by live WS ticks |
| typescript-master | RN app in TS, not plain JS — better fit for a 9-method typed contract |

**Conditional — only if a Day-3 stretch item (§5) gets built:**

| Skill | Trigger |
|---|---|
| llm-tooling | Real `/api/ask` → Claude API call, instead of the pattern-matched fallback |
| product-self-knowledge | Getting Claude API facts right when wiring that call |
| ai-ml-concepts | Only if the deferred RAG-over-docs feature (spec §5.4) gets picked back up |

**Situational:** file-reading — whenever a new file gets uploaded to read.

**Not used, and why:**

| Group | Skills | Reason |
|---|---|---|
| ML/training infra | mlflow, sagemaker, huggingface-finetuning, ml-frameworks, mlops-data-security, kafka | Project is explicitly no-ML |
| Cloud/ops | aws, kubernetes, docker, container-k8s-security, cicd, monitoring | Outside the 3-day local-demo scope; applies if this becomes a deployed product |
| Document creation | docx, pdf, pptx, xlsx, pdf-reading | No such deliverables this pass |
| industrial-ot-security | — | Simulator mocks Victron data over REST/WS, not real Modbus/MQTT/OPC-UA — would apply if it did |
| Domain mismatches | supabase, postgresql-sql, reverse-engineering, cv-neuroscience-design, linkedin-profile-optimizer, mcp-server-builder, skill-creator, code-plan-mode, cowork-plugin-management, my-skills-index, token-efficient-reasoning | No match to this project |
| digital-twin | — | Used once already for AOI/predictive-maintenance framing, not an ongoing build skill |
| brainstorming | — | Already done, via this doc and the spec doc |
