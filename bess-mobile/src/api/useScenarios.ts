import { useCallback, useEffect, useState } from "react";
import { api } from "./client";
import type { Scenario } from "../types";

interface ScenariosState {
  scenarios: Scenario[];
  activeId: string | null;
  loading: boolean;
  activatingId: string | null;
  error: string | null;
}

const initialState: ScenariosState = { scenarios: [], activeId: null, loading: true, activatingId: null, error: null };

/** Fetches the scenario list + current status whenever `visible` becomes true —
 * not on `useSimulator()`, since ticks carry no scenario id, and not just once,
 * since the scenario can also change via CLI restart (dev-plan §5 cut-list item 2)
 * while Settings stays closed. */
export function useScenarios(visible: boolean) {
  const [state, setState] = useState<ScenariosState>(initialState);

  useEffect(() => {
    if (!visible) return;
    let cancelled = false;
    setState((s) => ({ ...s, loading: true, error: null }));
    (async () => {
      try {
        const [scenarios, status] = await Promise.all([api.scenarios(), api.status()]);
        if (!cancelled) setState((s) => ({ ...s, scenarios, activeId: status.scenario, loading: false }));
      } catch (e) {
        if (!cancelled) {
          setState((s) => ({ ...s, loading: false, error: e instanceof Error ? e.message : "Failed to load scenarios" }));
        }
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [visible]);

  const activate = useCallback(async (id: string) => {
    setState((s) => ({ ...s, activatingId: id, error: null }));
    try {
      await api.activateScenario(id);
      setState((s) => ({ ...s, activeId: id, activatingId: null }));
    } catch (e) {
      setState((s) => ({ ...s, activatingId: null, error: e instanceof Error ? e.message : "Failed to switch scenario" }));
    }
  }, []);

  return { ...state, activate };
}
