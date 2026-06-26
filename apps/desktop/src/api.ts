import type {
  CreateProjectSettings,
  Diagnostics,
  ProjectDetail,
  ProjectSummary
} from "@kitsmith/contracts";

declare global {
  interface Window {
    __KITSMITH_WORKER_URL__?: string;
  }
}

export const API_BASE =
  window.__KITSMITH_WORKER_URL__ ||
  import.meta.env.VITE_KITSMITH_WORKER_URL ||
  "http://127.0.0.1:8766";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, init);
  if (!response.ok) {
    const text = await response.text();
    throw new Error(text || response.statusText);
  }
  return response.json() as Promise<T>;
}

export function fileUrl(path?: string): string | undefined {
  if (!path) return undefined;
  return path.startsWith("http") ? path : `${API_BASE}${path}`;
}

export async function getDiagnostics(): Promise<Diagnostics> {
  return request<Diagnostics>("/diagnostics");
}

export async function listProjects(): Promise<ProjectSummary[]> {
  return request<ProjectSummary[]>("/projects");
}

export async function getProject(projectId: string): Promise<ProjectDetail> {
  return request<ProjectDetail>(`/projects/${projectId}`);
}

export async function getManifest(projectId: string): Promise<Record<string, unknown>> {
  return request<Record<string, unknown>>(`/projects/${projectId}/manifest`);
}

export async function startProject(projectId: string): Promise<void> {
  await request(`/projects/${projectId}/start`, { method: "POST" });
}

export async function cancelProject(projectId: string): Promise<void> {
  await request(`/projects/${projectId}/cancel`, { method: "POST" });
}

export async function createProject(file: File, settings: CreateProjectSettings): Promise<ProjectDetail> {
  const form = new FormData();
  form.append("settings", JSON.stringify(settings));
  form.append("file", file);
  form.append("autostart", "true");
  return request<ProjectDetail>("/projects", {
    method: "POST",
    body: form
  });
}
