import { getApiBase, getBearerToken } from "./settings";

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
    readonly body?: unknown,
  ) {
    super(message);
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const base = getApiBase();
  const headers: Record<string, string> = {
    Accept: "application/json",
    ...(init?.headers as Record<string, string> | undefined),
  };
  const token = getBearerToken();
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }
  const res = await fetch(`${base}${path}`, { ...init, headers });
  const text = await res.text();
  let data: unknown = null;
  if (text) {
    try {
      data = JSON.parse(text) as unknown;
    } catch {
      data = text;
    }
  }
  if (!res.ok) {
    throw new ApiError(`API ${res.status}`, res.status, data);
  }
  return data as T;
}

export const api = {
  health: () => request<{ status: string }>("/v1/health"),
  status: () => request<Record<string, unknown>>("/v1/status"),
  capabilities: () => request<Record<string, unknown>>("/v1/studio/capabilities"),
  topics: (channel: string) =>
    request<{ channel: string; pending: string[]; exhausted: boolean }>(
      `/v1/topics?channel=${encodeURIComponent(channel)}`,
    ),
  startShortsRun: (channel: string, topic?: string) =>
    request<Record<string, unknown>>("/v1/runs", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ channel, topic, from_file: !topic }),
    }),
  getRun: (runId: string) => request<Record<string, unknown>>(`/v1/runs/${runId}`),
  publishCatalogStats: () =>
    request<{ publish_runs: number; generations: number; blobs: number }>(
      "/v1/publish/catalog/stats",
    ),
  cinemaCatalogStats: () =>
    request<{ cinema_universes: number; cinema_runs: number; cinema_generations: number }>(
      "/v1/cinema/catalog/stats",
    ),
  listCinemaUniverses: () => request<{ universes: string[] }>("/v1/cinema/universes"),
  approveMovie: (universeId: string, runId: string, stage: string, note = "") =>
    request<{ approvals: Record<string, unknown> }>(
      `/v1/movie/runs/${encodeURIComponent(universeId)}/${encodeURIComponent(runId)}/approve`,
      {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ stage, note, rejected: false }),
      },
    ),
};