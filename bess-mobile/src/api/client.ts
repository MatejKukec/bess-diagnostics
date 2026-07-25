import type {
  AskResponse,
  HealthScore,
  HistoryRange,
  HomeStats,
  Method,
  MethodHistory,
  Scenario,
  StatusResponse,
} from "../types";

const DEFAULT_BASE_URL = "http://localhost:8080";

export const API_BASE_URL = (
  process.env["EXPO_PUBLIC_API_BASE_URL"] ?? DEFAULT_BASE_URL
).replace(/\/$/, "");

export const WS_URL = `${API_BASE_URL.replace(/^http/, "ws")}/ws/live`;

export class ApiError extends Error {
  status: number | undefined;
  constructor(message: string, status?: number) {
    super(message);
    this.status = status;
  }
}

async function request<T>(path: string, method: "GET" | "POST" = "GET", body?: unknown): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`${API_BASE_URL}${path}`, {
      method,
      ...(body !== undefined ? { headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) } : {}),
    });
  } catch {
    throw new ApiError(`Can't reach the simulator at ${API_BASE_URL}. Check it's running and EXPO_PUBLIC_API_BASE_URL is reachable from this device.`);
  }
  if (!res.ok) throw new ApiError(`${path} → HTTP ${res.status}`, res.status);
  return (await res.json()) as T;
}

export const api = {
  status: () => request<StatusResponse>("/api/status"),
  scenarios: () => request<Scenario[]>("/api/scenarios"),
  activateScenario: (id: string) => request<Scenario>(`/api/scenario/${id}/activate`, "POST"),
  healthScore: () => request<HealthScore>("/api/health-score"),
  methods: () => request<Method[]>("/api/methods"),
  method: (id: string) => request<Method>(`/api/methods/${id}`),
  methodHistory: (id: string, range: HistoryRange = "7d") =>
    request<MethodHistory>(`/api/methods/${id}/history?range=${range}`),
  homeStats: () => request<HomeStats>("/api/home-stats"),
  ask: (question: string) => request<AskResponse>("/api/ask", "POST", { question }),
};
