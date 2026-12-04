import type {
  AvailabilityRoom,
  DashboardData,
  EventRow,
  ScenarioRecord,
  ScenarioResult,
} from "./types";

async function request<T>(url: string, init?: RequestInit): Promise<T> {
  const response = await fetch(url, {
    ...init,
    headers: { "Content-Type": "application/json", ...init?.headers },
  });
  const payload = await response.json();
  if (!response.ok) {
    throw new Error(payload.detail ?? `Request failed (${response.status})`);
  }
  return payload as T;
}

export const getDashboard = () => request<DashboardData>("/api/dashboard");
export const getScenarios = () => request<ScenarioRecord[]>("/api/scenarios");
export const searchEvents = (query: string) =>
  request<EventRow[]>(`/api/search?q=${encodeURIComponent(query)}`);

export function getAvailability(filters: {
  day: string;
  hour: number;
  duration: number;
  wing: string;
  query: string;
}) {
  const params = new URLSearchParams({
    day: filters.day,
    hour: String(filters.hour),
    duration: String(filters.duration),
    wing: filters.wing,
    q: filters.query,
  });
  return request<AvailabilityRoom[]>(`/api/room-availability?${params}`);
}

export function saveScenario(input: {
  event_id: string;
  day: string;
  hour: number;
  room: string;
}) {
  return request<{
    result: ScenarioResult;
    scenario: ScenarioRecord;
    history: ScenarioRecord[];
  }>("/api/scenarios", {
    method: "POST",
    body: JSON.stringify(input),
  });
}

export const runPipeline = () =>
  request<{ status: string; log: string }>("/api/run-pipeline", { method: "POST" });
