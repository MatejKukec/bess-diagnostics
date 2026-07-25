import { createContext, useContext, useEffect, useRef, useState, type ReactNode } from "react";
import { createElement } from "react";
import { api, WS_URL } from "./client";
import type { HealthScore, HomeStats, Method, MethodTick, TickMessage } from "../types";

export interface SimulatorState {
  healthScore: HealthScore | null;
  methods: Method[];
  homeStats: HomeStats | null;
  connected: boolean;
  loading: boolean;
  error: string | null;
}

const initialState: SimulatorState = {
  healthScore: null,
  methods: [],
  homeStats: null,
  connected: false,
  loading: true,
  error: null,
};

function mergeMethodTicks(methods: Method[], ticks: MethodTick[]): Method[] {
  const byId = new Map(ticks.map((t) => [t.id, t]));
  return methods.map((m) => {
    const t = byId.get(m.id);
    return t ? { ...m, value: t.value, watch: t.watch } : m;
  });
}

const SimulatorContext = createContext<SimulatorState | null>(null);

const WS_RETRY_MS = 3000;

export function SimulatorProvider({ children }: { children: ReactNode }) {
  const [state, setState] = useState<SimulatorState>(initialState);
  const retryTimer = useRef<ReturnType<typeof setTimeout> | null>(null);

  // REST bootstrap — runs once. WS ticks (below) keep values fresh after this.
  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const [healthScore, methods, homeStats] = await Promise.all([
          api.healthScore(),
          api.methods(),
          api.homeStats(),
        ]);
        if (!cancelled) {
          setState((s) => ({ ...s, healthScore, methods, homeStats, loading: false, error: null }));
        }
      } catch (e) {
        if (!cancelled) {
          setState((s) => ({ ...s, loading: false, error: e instanceof Error ? e.message : "Failed to reach simulator" }));
        }
      }
    })();
    return () => {
      cancelled = true;
    };
  }, []);

  // WS subscription — one socket for the whole app, fixed-interval reconnect
  // on drop. `connected` reflects live socket state for a future "Not
  // connected" banner (full stale-data treatment is Day 3 per the dev plan's
  // cut list — this hook exposes what that UI will need).
  useEffect(() => {
    let cancelled = false;
    let ws: WebSocket | null = null;

    function connect() {
      if (cancelled) return;
      ws = new WebSocket(WS_URL);

      ws.onopen = () => setState((s) => ({ ...s, connected: true }));

      ws.onmessage = (event: MessageEvent<string>) => {
        try {
          const msg = JSON.parse(event.data) as TickMessage;
          setState((s) => ({
            ...s,
            healthScore: s.healthScore ? { ...s.healthScore, score: msg.healthScore } : s.healthScore,
            homeStats: msg.homeStats,
            methods: mergeMethodTicks(s.methods, msg.methods),
            loading: false,
          }));
        } catch {
          // lean: one malformed tick isn't worth surfacing — the next tick (few seconds away) self-corrects.
        }
      };

      ws.onclose = () => {
        setState((s) => ({ ...s, connected: false }));
        if (!cancelled) retryTimer.current = setTimeout(connect, WS_RETRY_MS);
      };

      ws.onerror = () => ws?.close();
    }

    connect();

    return () => {
      cancelled = true;
      if (retryTimer.current) clearTimeout(retryTimer.current);
      ws?.close();
    };
  }, []);

  return createElement(SimulatorContext.Provider, { value: state }, children);
}

/** {healthScore, methods, homeStats, connected} — per dev-plan §Day 2 AM. */
export function useSimulator(): SimulatorState {
  const ctx = useContext(SimulatorContext);
  if (!ctx) throw new Error("useSimulator() must be used inside <SimulatorProvider>");
  return ctx;
}
