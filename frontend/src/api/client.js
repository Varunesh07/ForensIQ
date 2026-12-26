const DEFAULT_BASE_URL = "http://127.0.0.1:8000/api/v1";

export function getApiBaseUrl() {
  const configured = import.meta?.env?.VITE_API_BASE_URL;
  return (configured && String(configured).trim().replace(/\/+$/, "")) || DEFAULT_BASE_URL;
}

export class ApiError extends Error {
  constructor(message, { status = 0, code = "network_error" } = {}) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
  }
}

export function buildQueryString(params = {}) {
  const qs = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value === undefined || value === null || value === "") continue;
    qs.set(key, String(value));
  }
  const encoded = qs.toString();
  return encoded ? `?${encoded}` : "";
}

export async function apiRequest(path, { params, method = "GET", body, signal } = {}) {
  const url = `${getApiBaseUrl()}${path}${buildQueryString(params)}`;
  let response;
  try {
    response = await fetch(url, {
      method,
      signal,
      headers: {
        Accept: "application/json",
        ...(body !== undefined ? { "Content-Type": "application/json" } : {}),
      },
      body: body !== undefined ? JSON.stringify(body) : undefined,
    });
  } catch (err) {
    if (err?.name === "AbortError") throw err;
    throw new ApiError("Unable to reach the ForensIQ backend API. Confirm Uvicorn is running on 127.0.0.1:8000.", {
      status: 0,
      code: "backend_unreachable",
    });
  }

  let payload = null;
  try {
    payload = await response.json();
  } catch {
    payload = null;
  }

  if (!response.ok) {
    const errObj = payload?.error;
    const message = errObj?.message || payload?.detail || `Request failed with HTTP ${response.status}.`;
    throw new ApiError(message, {
      status: response.status,
      code: errObj?.code || `http_${response.status}`,
    });
  }
  return payload;
}

export const api = {
  ready: (signal) => apiRequest("/ready", { signal }),
  metadata: (signal) => apiRequest("/metadata", { signal }),
  overview: (signal) => apiRequest("/overview", { signal }),
  overviewTrends: (signal) => apiRequest("/overview/trends", { signal }),
  overviewDistributions: (signal) => apiRequest("/overview/distributions", { signal }),
  companies: (params, signal) => apiRequest("/companies", { params, signal }),
  companyDetail: (id, signal) => apiRequest(`/companies/${encodeURIComponent(id)}`, { signal }),
  companyHistory: (id, signal) => apiRequest(`/companies/${encodeURIComponent(id)}/history`, { signal }),
  companyObservations: (id, params, signal) =>
    apiRequest(`/companies/${encodeURIComponent(id)}/observations`, { params, signal }),
  companyPeers: (id, params, signal) =>
    apiRequest(`/companies/${encodeURIComponent(id)}/peers`, { params, signal }),
  anomalies: (params, signal) => apiRequest("/anomalies", { params, signal }),
  anomalyDetail: (id, signal) => apiRequest(`/anomalies/${encodeURIComponent(id)}`, { signal }),
  anomalyExplanations: (id, params, signal) =>
    apiRequest(`/anomalies/${encodeURIComponent(id)}/explanations`, { params, signal }),
  anomalyModels: (id, signal) => apiRequest(`/anomalies/${encodeURIComponent(id)}/models`, { signal }),
  anomalyQuestions: (id, signal) => apiRequest(`/anomalies/${encodeURIComponent(id)}/questions`, { signal }),
  observationEvidence: (id, params, signal) =>
    apiRequest(`/observations/${encodeURIComponent(id)}/evidence`, { params, signal }),
  dataQualitySummary: (signal) => apiRequest("/data-quality", { signal }),
  dataQualityObservations: (params, signal) => apiRequest("/data-quality/observations", { params, signal }),
  dataQualityObservationDetail: (id, signal) =>
    apiRequest(`/data-quality/observations/${encodeURIComponent(id)}`, { signal }),
  dataQualityCorrections: (signal) => apiRequest("/data-quality/corrections", { signal }),
  cases: (params, signal) => apiRequest("/cases", { params, signal }),
  caseDetail: (id, signal) => apiRequest(`/cases/${encodeURIComponent(id)}`, { signal }),
  researchSummary: (signal) => apiRequest("/research/summary", { signal }),
  researchModels: (params, signal) => apiRequest("/research/models", { params, signal }),
  researchExperiments: (params, signal) => apiRequest("/research/experiments", { params, signal }),
  researchLimitations: (signal) => apiRequest("/research/limitations", { signal }),
  investigations: (params, signal) => apiRequest("/investigations", { params, signal }),
  investigationDetail: (id, signal) => apiRequest(`/investigations/${encodeURIComponent(id)}`, { signal }),
  createInvestigation: (body) => apiRequest("/investigations", { method: "POST", body }),
  updateInvestigation: (id, body) =>
    apiRequest(`/investigations/${encodeURIComponent(id)}`, { method: "PATCH", body }),
  archiveInvestigation: (id) =>
    apiRequest(`/investigations/${encodeURIComponent(id)}`, { method: "DELETE" }),
  investigationNotes: (id, signal) =>
    apiRequest(`/investigations/${encodeURIComponent(id)}/notes`, { signal }),
  createNote: (id, body) =>
    apiRequest(`/investigations/${encodeURIComponent(id)}/notes`, { method: "POST", body }),
  updateNote: (id, noteId, body) =>
    apiRequest(`/investigations/${encodeURIComponent(id)}/notes/${encodeURIComponent(noteId)}`, {
      method: "PATCH",
      body,
    }),
  deleteNote: (id, noteId) =>
    apiRequest(`/investigations/${encodeURIComponent(id)}/notes/${encodeURIComponent(noteId)}`, {
      method: "DELETE",
    }),
  investigationActivity: (id, signal) =>
    apiRequest(`/investigations/${encodeURIComponent(id)}/activity`, { signal }),
};
