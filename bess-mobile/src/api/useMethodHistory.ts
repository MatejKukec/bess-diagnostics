import { useEffect, useState } from "react";
import { api } from "./client";
import type { HistoryPoint, HistoryRange } from "../types";

interface HistoryState {
  points: HistoryPoint[];
  loading: boolean;
  error: string | null;
}

export function useMethodHistory(methodId: string, range: HistoryRange): HistoryState {
  const [state, setState] = useState<HistoryState>({ points: [], loading: true, error: null });

  useEffect(() => {
    let cancelled = false;
    setState((s) => ({ ...s, loading: true }));
    api
      .methodHistory(methodId, range)
      .then((history) => {
        if (!cancelled) setState({ points: history.points, loading: false, error: null });
      })
      .catch((e: unknown) => {
        if (!cancelled) {
          setState({ points: [], loading: false, error: e instanceof Error ? e.message : "Failed to load history" });
        }
      });
    return () => {
      cancelled = true;
    };
  }, [methodId, range]);

  return state;
}
