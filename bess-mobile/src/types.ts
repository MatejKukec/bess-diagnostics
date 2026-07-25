// Mirrors src/bess_simulator/models.py field-for-field (camelCase, per CamelModel).
// This file IS the module boundary (dev-plan §2) — change it only if the
// simulator's wire shape changes.

export interface Method {
  id: string;
  watch: boolean;
  short: string;
  label: string;
  value: string;
  rangeLabel: string;
  message: string;
  trend: "up" | "down" | "flat";
  action: string;
}

export interface MethodTick {
  id: string;
  value: string;
  watch: boolean;
}

export interface HealthScore {
  score: number;
  methodsLive: number;
  capped: boolean;
  updatedAt: string;
}

export interface HomeStats {
  soc: number;
  powerFlowW: number;
  packTempC: number;
  runtimeMin: number;
}

export interface Scenario {
  id: string;
  name: string;
  description: string;
}

export interface StatusResponse {
  running: boolean;
  scenario: string;
  uptime_s: number;
}

export interface HistoryPoint {
  t: string;
  v: number;
}

export interface MethodHistory {
  id: string;
  points: HistoryPoint[];
}

// Sent on every WS tick but not rendered — the raw-register Advanced view is
// deferred (FINAL spec §8). Typed anyway so parsing the tick never breaks.
export interface RegisterTick {
  v: number;
  i: number;
  t: number;
  soc: number;
  cellV: number[];
}

export interface TickMessage {
  type: "tick";
  healthScore: number;
  homeStats: HomeStats;
  methods: MethodTick[];
  registers: RegisterTick;
  ts: string;
}

export type HistoryRange = "7d" | "30d" | "90d" | "1yr";

export interface AskResponse {
  answer: string;
  citations: string[];
}
