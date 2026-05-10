import type {
  AppConfig,
  CredentialsPayload,
  CredentialsStatus,
  Digest,
  DigestIndex,
  DigestSummary,
  RunStatus,
} from "./types";

async function request<T>(input: string, init?: RequestInit): Promise<T> {
  const res = await fetch(input, {
    headers: { "Content-Type": "application/json" },
    ...init,
  });
  if (!res.ok) {
    let detail = `${res.status} ${res.statusText}`;
    try {
      const body = await res.json();
      if (body?.detail) detail = body.detail;
    } catch {
      // ignore
    }
    throw new Error(detail);
  }
  return res.json() as Promise<T>;
}

export const api = {
  fetchDigestIndex: () => request<DigestIndex>("/api/digests"),
  fetchDigest: (date: string) => request<Digest>(`/api/digests/${date}`),
  fetchCredentials: () => request<CredentialsStatus>("/api/credentials"),
  saveCredentials: (payload: CredentialsPayload) =>
    request<{ ok: boolean; identity: Record<string, string>; status: CredentialsStatus }>(
      "/api/credentials",
      { method: "POST", body: JSON.stringify(payload) },
    ),
  deleteCredentials: () =>
    request<{ ok: boolean; status: CredentialsStatus }>("/api/credentials", { method: "DELETE" }),
  triggerRun: (dry_run = false, date: string | null = null) =>
    request<{ run_id: string; status: string }>("/api/run", {
      method: "POST",
      body: JSON.stringify({ dry_run, date }),
    }),
  fetchRun: (id: string) => request<RunStatus>(`/api/run/${id}`),
  fetchConfig: () => request<AppConfig>("/api/config"),
  saveConfig: (payload: AppConfig) =>
    request<AppConfig>("/api/config", { method: "PUT", body: JSON.stringify(payload) }),
  fetchSummary: (date: string) => request<DigestSummary>(`/api/digests/${date}/summary`),
  generateSummary: (date: string) =>
    request<DigestSummary>(`/api/digests/${date}/summarize`, { method: "POST" }),
};
