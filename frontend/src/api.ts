import type { ChatTurn, DocumentRecord, SourceReference } from "./types";

export function fetchHealth() {
  return request<{ status: string; gemini_configured: boolean }>("/api/health");
}

async function request<T>(url: string, options?: RequestInit): Promise<T> {
  const response = await fetch(url, options);
  if (!response.ok) {
    const body = await response.json().catch(() => null);
    throw new Error(body?.detail ?? `Request failed (${response.status})`);
  }
  return response.json() as Promise<T>;
}

export function fetchDocuments() {
  return request<DocumentRecord[]>("/api/documents");
}

export function uploadDocument(file: File) {
  const data = new FormData();
  data.append("file", file);
  return request<DocumentRecord>("/api/documents", { method: "POST", body: data });
}

export function removeDocument(id: string) {
  return request<{ deleted: boolean }>(`/api/documents/${encodeURIComponent(id)}`, {
    method: "DELETE",
  });
}

export async function askQuestion(
  question: string,
  documentIds: string[],
  history: ChatTurn[],
): Promise<{ answer: string; sources: SourceReference[] }> {
  return request("/api/chat", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      question,
      document_ids: documentIds,
      history: history.slice(-10).map(({ role, content }) => ({ role, content })),
    }),
  });
}
