const API_BASE = import.meta.env.VITE_API_BASE_URL || "/api";
const TOKEN_KEY = "perera_bioportal_tokens";

export function getTokens() {
  try {
    return JSON.parse(localStorage.getItem(TOKEN_KEY) || "{}");
  } catch {
    return {};
  }
}

export function setTokens(tokens) {
  localStorage.setItem(TOKEN_KEY, JSON.stringify(tokens));
}

export function clearTokens() {
  localStorage.removeItem(TOKEN_KEY);
}

async function refreshAccessToken() {
  const tokens = getTokens();
  if (!tokens.refresh) {
    throw new Error("No refresh token is available.");
  }
  const response = await fetch(`${API_BASE}/auth/token/refresh/`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ refresh: tokens.refresh }),
  });
  if (!response.ok) {
    clearTokens();
    throw new Error("Your session expired. Please sign in again.");
  }
  const data = await response.json();
  const nextTokens = { ...tokens, access: data.access, refresh: data.refresh || tokens.refresh };
  setTokens(nextTokens);
  return nextTokens.access;
}

export async function apiFetch(path, options = {}, retry = true) {
  const tokens = getTokens();
  const headers = new Headers(options.headers || {});
  if (!(options.body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  if (tokens.access) {
    headers.set("Authorization", `Bearer ${tokens.access}`);
  }

  const response = await fetch(`${API_BASE}${path}`, { ...options, headers });
  if (response.status === 401 && retry && tokens.refresh) {
    const access = await refreshAccessToken();
    headers.set("Authorization", `Bearer ${access}`);
    return fetch(`${API_BASE}${path}`, { ...options, headers });
  }
  return response;
}

export async function readJson(response) {
  const text = await response.text();
  let data = {};
  try {
    data = text ? JSON.parse(text) : {};
  } catch {
    const serverMessage = text.replace(/<[^>]+>/g, " ").replace(/\s+/g, " ").trim();
    const status = response.status ? `Server returned ${response.status} ${response.statusText || ""}`.trim() : "Server returned a non-JSON response";
    throw new Error(serverMessage ? `${status}: ${serverMessage}` : status);
  }
  if (!response.ok) {
    const detail = data.detail || data.non_field_errors?.join(" ") || JSON.stringify(data);
    throw new Error(detail);
  }
  return data;
}

export async function login(email, password) {
  const response = await fetch(`${API_BASE}/auth/login/`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, password }),
  });
  const data = await readJson(response);
  setTokens({ access: data.access, refresh: data.refresh });
  return data.user;
}

export async function logout() {
  const tokens = getTokens();
  if (tokens.refresh) {
    await apiFetch("/auth/logout/", {
      method: "POST",
      body: JSON.stringify({ refresh: tokens.refresh }),
    }).catch(() => null);
  }
  clearTokens();
}

export async function getMe() {
  const response = await apiFetch("/auth/me/");
  return readJson(response);
}

export async function register(payload) {
  const response = await fetch(`${API_BASE}/auth/register/`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return readJson(response);
}

export async function confirmEmail(token) {
  const response = await fetch(`${API_BASE}/auth/confirm-email/`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ token }),
  });
  return readJson(response);
}

export async function requestPasswordReset(email) {
  const response = await fetch(`${API_BASE}/auth/password-reset/request/`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email }),
  });
  return readJson(response);
}

export async function resetPassword(token, newPassword) {
  const response = await fetch(`${API_BASE}/auth/password-reset/confirm/`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ token, new_password: newPassword }),
  });
  return readJson(response);
}

export async function listTools() {
  const response = await apiFetch("/tools/");
  return readJson(response);
}

export async function getTool(toolKey) {
  const response = await apiFetch(`/tools/${toolKey}/`);
  return readJson(response);
}

export async function getFunction(toolKey, functionKey) {
  const response = await apiFetch(`/tools/${toolKey}/functions/${functionKey}/`);
  return readJson(response);
}

export async function uploadFileChunked(file, expectedKind, onProgress) {
  const initResponse = await apiFetch("/uploads/init/", {
    method: "POST",
    body: JSON.stringify({
      filename: file.name,
      expected_kind: expectedKind,
      size_bytes: file.size,
      chunk_size: 16 * 1024 * 1024,
    }),
  });
  const upload = await readJson(initResponse);
  const chunkSize = upload.chunk_size;
  const totalChunks = upload.total_chunks;

  for (let chunkIndex = 0; chunkIndex < totalChunks; chunkIndex += 1) {
    const start = chunkIndex * chunkSize;
    const end = Math.min(start + chunkSize, file.size);
    const formData = new FormData();
    formData.append("chunk_index", String(chunkIndex));
    formData.append("chunk", file.slice(start, end), file.name);
    const response = await apiFetch(`/uploads/${upload.id}/chunk/`, {
      method: "POST",
      body: formData,
      headers: {},
    });
    await readJson(response);
    onProgress?.(Math.round(((chunkIndex + 1) / totalChunks) * 95));
  }

  const completeResponse = await apiFetch(`/uploads/${upload.id}/complete/`, {
    method: "POST",
    body: JSON.stringify({}),
  });
  const completed = await readJson(completeResponse);
  onProgress?.(100);
  return completed;
}

export async function submitJob(payload) {
  const response = await apiFetch("/jobs/", {
    method: "POST",
    body: JSON.stringify(payload),
  });
  return readJson(response);
}

export async function getJob(jobId) {
  const response = await apiFetch(`/jobs/${jobId}/`);
  return readJson(response);
}

export async function listJobs() {
  const response = await apiFetch("/jobs/");
  return readJson(response);
}

export function outputDownloadUrl(jobId, outputId) {
  const base = API_BASE.endsWith("/api") ? API_BASE : `${API_BASE}`;
  return `${base}/jobs/${jobId}/outputs/${outputId}/download/`;
}

export async function downloadOutput(jobId, output) {
  const response = await apiFetch(`/jobs/${jobId}/outputs/${output.id}/download/`, {
    method: "GET",
    headers: {},
  });
  if (!response.ok) {
    throw new Error("Output download failed.");
  }
  const blob = await response.blob();
  const url = window.URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = output.file_name;
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  window.URL.revokeObjectURL(url);
}

export async function downloadJobBundle(job) {
  const response = await apiFetch(`/jobs/${job.id}/download-all/`, {
    method: "GET",
    headers: {},
  });
  if (!response.ok) {
    throw new Error("Result bundle download failed.");
  }
  const blob = await response.blob();
  const url = window.URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = `${(job.name || `${job.tool_key}-${job.function_key}`).replace(/[^A-Za-z0-9._-]+/g, "_")}_all_results.zip`;
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  window.URL.revokeObjectURL(url);
}

export async function fetchOutputBlob(jobId, output) {
  const response = await apiFetch(`/jobs/${jobId}/outputs/${output.id}/download/`, {
    method: "GET",
    headers: {},
  });
  if (!response.ok) {
    throw new Error("Output preview failed.");
  }
  return response.blob();
}
