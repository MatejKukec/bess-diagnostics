# BESS Diagnostics — Mobile (Day 3)

React Native + Expo port of the Home / Details / Trends / AI Assistant pages,
wired live against `bess-simulator` over REST + WebSocket. This pass adds
Settings (display mode + scenario switcher), the "Not connected" banner, and
the AI Assistant chat screen — see "What's built (Day 3)" below and
`ISSUES.md` for the exact boundary.

## Setup (Windows / PowerShell)

```powershell
cd bess-mobile
npm install
copy .env.example .env
```

Edit `.env` — see "Connecting to the simulator" below for what
`EXPO_PUBLIC_API_BASE_URL` should be for your setup.

```powershell
npx expo start
```

Scan the QR code in Expo Go (physical device), or press `i` / `a` for an iOS
Simulator / Android Emulator if you have one installed.

## Running without a phone

Two options, both real, with different tradeoffs:

**Android Emulator** (heavier one-time setup, no extra caveats). Install
Android Studio, create a virtual device, then:

```powershell
npx expo start
```

press `a`. `EXPO_PUBLIC_API_BASE_URL=http://10.0.2.2:8080` (per the table
above) — the emulator uses real native networking, so nothing else needed.

**Web browser** (lightest setup, one real caveat — CORS):

```powershell
npx expo start --web
```

opens the app at `http://localhost:8081` (or similar) in your default
browser. `EXPO_PUBLIC_API_BASE_URL=http://localhost:8080` works for the base
URL, but **the REST calls will fail with a CORS error** — the simulator has
no `CORSMiddleware`, and a real browser (unlike Expo Go's native networking)
enforces it. This is `ISSUES.md` #5 — the fix is a few lines in
`bess-simulator/src/bess_simulator/api.py`, documented there, not applied
here since it's a Day-1 file. Live WS ticks aren't affected (WebSocket isn't
subject to CORS the same way), so the app will connect but Home/Details will
stay stuck on their loading state until the simulator's REST routes are
reachable.

There's no macOS/iOS Simulator option here since the project's `ENV.md` says
Windows — iOS Simulator is Mac-only regardless of what's installed on this
machine.

## If the Home screen crashes on `ScoreRing.tsx`

Fixed in this delivery (`ISSUES.md` #10) — a native-only react-native-svg
prop (`rotation`/`origin`) was leaking through to the raw DOM `<circle>`
element on web. Replaced with a standard, self-contained SVG
`transform="rotate(-90 76 76)"` string.

**Honest caveat**: this was verified by comparing the two versions' actual
rendered DOM output (via a real Metro-exported bundle run against a real
`jsdom` DOM) — the fix produces clean output with no stray attributes, and
the removed prop was a genuine, confirmed anomaly. But the sandboxed
environment this was built in has no real browser available, and jsdom is
known to be more lenient than real browsers about invalid SVG attributes, so
the *exact* browser-internal throw couldn't be reproduced 1:1 — only the
anomaly that most plausibly caused it. If this exact crash recurs after
updating: it isn't `rotation`/`origin` (that prop is gone from the
codebase — `grep -rn "rotation=\|origin=" src App.tsx` confirms), so check
the browser DevTools console for the actual error *message* this time (the
crash report only showed a code frame + call stack, not the message text) —
that will name the real cause directly.

## If `npm install` acts up

This project's `package.json` changed a few times over this conversation
(babel-preset-expo, reanimated/worklets, web support). If you ran
`npm install` after an earlier version and then dropped in a newer
`package.json`/`package-lock.json` on top of an existing `node_modules`,
npm does an *incremental* update ("changed N packages") instead of a clean
install — on Windows in particular this can leave the tree in a state where
some deep, unrelated-looking transitive package (`has-flag`, `has-flag`'s
`supports-color`, etc.) fails to resolve. `ISSUES.md` #9 has the full
diagnosis. Fix:

```powershell
Remove-Item -Recurse -Force node_modules
Remove-Item package-lock.json
npm install
```

That's a genuine fresh install, not an incremental one — confirmed clean
here (`expo install --check`, `tsc`, and `expo export` for all three
platforms all pass against a from-scratch `node_modules` + regenerated
lockfile).

## Connecting to the simulator

Start the Day-1 simulator first, from `bess-simulator`:

```powershell
simulator start --scenario cell-imbalance
```

Then point the mobile app at it via `EXPO_PUBLIC_API_BASE_URL` in `.env`:

| Where the app runs | `EXPO_PUBLIC_API_BASE_URL` |
|---|---|
| iOS Simulator (same PC) | `http://localhost:8080` |
| Android Emulator (same PC) | `http://10.0.2.2:8080` |
| Physical phone via Expo Go, same WiFi | `http://<your PC's LAN IP>:8080` — **see below** |

**Physical phone doesn't work out of the box.** `bess-simulator`'s CLI binds
uvicorn to `127.0.0.1` only (`cli.py`), which only accepts connections from
the same machine — a phone on the same WiFi network genuinely cannot reach
it as shipped, regardless of what you put in `.env`. This is `ISSUES.md` #3
in this app and a real gap, not a mobile-app bug. To test on a physical
device, change `cli.py`'s `"--host", "127.0.0.1"` to `"--host", "0.0.0.0"`
and restart the simulator — the simulator's own README already flags the
tradeoff (no auth, fine for a trusted home network, not for anything
further). Until then, use an iOS Simulator or Android Emulator on the same
PC as the simulator.

## What's built (Day 2 AM + PM)

- Expo + TypeScript scaffold, NativeWind v4, `react-native-svg`,
  `lucide-react-native`
- Aura theme (`src/theme/theme.ts`) — DARK/LIGHT ported 1:1 from
  `HomeApp.jsx`, threaded via context (RN has no CSS variables)
- `useSimulator()` (`src/api/useSimulator.ts`) — REST bootstrap +
  WebSocket subscription, one shared connection for the whole app (not one
  per screen), exposing `{healthScore, methods, homeStats, connected}`
- **Home** — score ring (react-native-svg), issue strip → Issues sheet,
  2×2 stat grid, all live over WS
- **Details** — 3×3 method grid + drill-down, using
  `@react-navigation/native-stack` for a real back stack (gesture + Android
  hardware back), live over WS
- **Trends** — Overlay comparison is real and live (method chips + range
  chips against `GET /api/methods/{id}/history`). Health Score history and
  the DoD histogram are honest empty states — no server endpoint backs
  either yet (`ISSUES.md` #1, #2)

## What's built (Day 3 AM + PM)

- **Settings** (`src/components/SettingsModal.tsx`) — centered modal (FINAL
  spec §4, deliberately not a bottom sheet like Issues), opened from a new
  gear icon in Home's header (`IconButton`, 48px). Two sections:
  - **Display** — Light/Dark toggle wired straight into `ThemeContext`'s
    `setMode`, which `App.tsx` already threaded through Day 2.
  - **Scenario** — lists all 5 scenarios (`GET /api/scenarios`), highlights
    the active one (`GET /api/status`), taps `POST /api/scenario/{id}/activate`.
    Refetches on every open (not just first mount) so a scenario switched
    via CLI restart between demo beats — dev plan §5's own cut-list
    fallback — still shows correctly next time Settings opens.
- **"Not connected" banner** (`src/components/ConnectionBanner.tsx`) — Home
  shows it whenever `useSimulator()`'s `connected` is `false` after the
  initial load (WS dropped or simulator went down), instead of silently
  freezing on stale numbers. `useSimulator()` already exposed `connected`
  since Day 2; this pass just renders it.
- **AI Assistant** (`src/screens/AIAssistantScreen.tsx`, replaces the Day 2
  placeholder) — chat UI, pinned scope line, no suggested-prompt chip row
  (cut per FINAL spec §5.4 item 1), citation tags (`CitationTag.tsx`) under
  each grounded answer, "Draft report" button present but unwired (shows
  "coming soon" on tap, per §5.4 item 6 — not a real flow yet). Calls the
  new `POST /api/ask` — grounding logic lives entirely in `bess-simulator`
  (pattern-matched by default, optional Claude API if the simulator has
  `ANTHROPIC_API_KEY` set), so this app never needs to know which one
  answered. See `bess-simulator/README.md` "AI Assistant grounding".

**Deliberately still not built** — real gaps, not overlooked, per the FINAL
spec's own explicit call-outs:
- RAG over project docs / tool-calling into raw registers (§5.4 items 2–3)
- "Ask about this" deep-link from a Details row (§5.4 item 5)
- Report drafting actually producing a document (§5.4 item 6 — button exists, unwired)
- Escalation affordance for a low-confidence answer (§5.4 item 8 — explicitly cut, unresolved)
- Advanced/technician view — raw registers, method codes, confidence traces (§8)
- Health Score history + DoD cycle histogram on Trends (`ISSUES.md` #1, #2 — simulator gap, not mobile's to patch around)

## Known simplifications

- `npm audit` shows 11 moderate advisories, all one root cause
  (`uuid@7.0.3`, transitive via `xcode` → `@expo/config-plugins`) inside
  Expo's dev/build tooling, not the shipped app bundle. See `ISSUES.md` #4.

## Verifying this build

This was written in a sandboxed Linux container without a device/simulator
to run Expo Go against, so full end-to-end (fonts rendering, live WS ticks
on-screen, touch interaction) hasn't been visually confirmed — same honest
caveat as Day 2. What *was* verified here, against the running Day-3
`bess-simulator` (all 5 scenario bands + `POST /api/ask`'s pattern-matched
path, via curl — see `bess-simulator/ISSUES.md`) and this app's build:

```
npm install                          # clean, zero ERESOLVE warnings
npx tsc --noEmit                     # clean, strict mode
npx expo export --platform ios       # real Metro+Babel+NativeWind bundle, 3211 modules, clean
npx expo export --platform android   # same, 3206 modules, clean
npx expo export --platform web       # same, 2848 modules, clean (produces index.html + JS + CSS)
```

Both native exports produced a working Hermes bytecode bundle end to end —
the actual code path `expo start` and Expo Go both go through.

Recommended before a live demo:

```powershell
npx expo start
```

then confirm Home/Details/Trends/AI Assistant all render against a running
`bess-simulator` instance, the gear icon opens Settings and both the
display toggle and scenario switcher work, and killing the simulator
(`simulator stop`) makes the "Not connected" banner appear on Home within
a few seconds.

## 90-second demo script (dev plan §6)

1. `simulator start --scenario baseline` — Home shows ~92-98, Excellent, no issues.
2. Open Settings (gear icon) → Scenario → tap **Cell Imbalance** — Health
   Score drops into the high-70s/low-80s, Good band, bell shows 1 issue.
3. Open Details → tap the flagged tile → plain-language message, trend,
   recommended action.
4. Open AI Assistant → ask "what needs attention?" → grounded answer citing
   Cell Balance, with a citation tag under it.
5. Back in Settings, switch to **Multi-Fault** — grid shows several flagged
   tiles, still legible, still calm on the unflagged ones.

If this runs clean, Day 3 — and the project as scoped in
`BESS_App_3Day_Development_Plan.md` — is done.
