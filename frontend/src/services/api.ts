import { getAuthHeaders } from "./authHeaders";

export interface LivenessResponse {
  status: string;
  service: string;
  environment: string;
}

export interface ReadinessResponse {
  status: string;
  database: string;
  database_name: string;
  error?: string;
}

export interface HealthResult<T> {
  data: T | null;
  statusCode: number | null;
  statusText: string;
  latencyMs: number;
  error: string | null;
  rawJson: string;
}

export interface ProviderHealthResponse {
  provider: string;
  is_ready: boolean;
  configured_model: string;
  mode: string;
  details: string;
}

export interface ConnectionTestResponse {
  connected: boolean;
  provider?: string;
  model?: string;
  display_name?: string;
  latency_ms?: number;
  error?: string;
}

export interface PromptRequest {
  prompt: string;
  system_instruction?: string;
  temperature?: number;
  max_output_tokens?: number;
  top_p?: number;
}

export interface PromptResponse {
  content: string;
  provider: string;
  model: string;
  usage?: {
    prompt_tokens: number;
    candidate_tokens: number;
    total_tokens: number;
  };
  finish_reason?: string;
  latency_ms: number;
  error?: string;
}

const BACKEND_URL = import.meta.env.VITE_BACKEND_URL || "";

async function parseJsonSafe<T = any>(
  response: Response
): Promise<{ data: T | null; rawText: string; isJson: boolean }> {
  const rawText = await response.text();
  if (!rawText) {
    return { data: null, rawText: "", isJson: false };
  }
  try {
    return { data: JSON.parse(rawText) as T, rawText, isJson: true };
  } catch {
    return { data: null, rawText, isJson: false };
  }
}

function buildApiError(
  response: Response,
  parsed: any,
  rawText: string,
  isJson: boolean
): string | null {
  if (response.ok) {
    return isJson ? null : `Unexpected non-JSON response (HTTP ${response.status})`;
  }
  if (isJson && parsed) {
    const msg = parsed.error || parsed.detail || parsed.message;
    if (typeof msg === "string" && msg.trim()) {
      return msg;
    }
  }
  const snippet = rawText && !rawText.trim().startsWith("<") ? `: ${rawText.slice(0, 160)}` : "";
  return `HTTP ${response.status}${response.statusText ? ` ${response.statusText}` : ""}${snippet}`;
}

export async function fetchLiveness(): Promise<HealthResult<LivenessResponse>> {
  const start = performance.now();
  try {
    const response = await fetch(`${BACKEND_URL}/health`);
    const latencyMs = Math.round(performance.now() - start);
    const { data, rawText, isJson } = await parseJsonSafe<LivenessResponse>(response);
    return {
      data: isJson ? data : null,
      statusCode: response.status,
      statusText: response.statusText || (response.ok ? "OK" : "Error"),
      latencyMs,
      error: buildApiError(response, data, rawText, isJson),
      rawJson: isJson
        ? JSON.stringify(data, null, 2)
        : JSON.stringify({ status: response.status, raw: rawText.slice(0, 300) }, null, 2),
    };
  } catch (err) {
    const latencyMs = Math.round(performance.now() - start);
    const msg = err instanceof Error ? err.message : String(err);
    return {
      data: null,
      statusCode: null,
      statusText: "Connection Failed",
      latencyMs,
      error: msg,
      rawJson: JSON.stringify({ error: msg }, null, 2),
    };
  }
}

export async function fetchReadiness(): Promise<HealthResult<ReadinessResponse>> {
  const start = performance.now();
  try {
    const response = await fetch(`${BACKEND_URL}/health/ready`);
    const latencyMs = Math.round(performance.now() - start);
    const { data, rawText, isJson } = await parseJsonSafe<ReadinessResponse>(response);
    return {
      data: isJson ? data : null,
      statusCode: response.status,
      statusText: response.statusText || (response.ok ? "OK" : "Service Unavailable"),
      latencyMs,
      error: buildApiError(response, data, rawText, isJson),
      rawJson: isJson
        ? JSON.stringify(data, null, 2)
        : JSON.stringify({ status: response.status, raw: rawText.slice(0, 300) }, null, 2),
    };
  } catch (err) {
    const latencyMs = Math.round(performance.now() - start);
    const msg = err instanceof Error ? err.message : String(err);
    return {
      data: null,
      statusCode: null,
      statusText: "Connection Failed",
      latencyMs,
      error: msg,
      rawJson: JSON.stringify({ error: msg }, null, 2),
    };
  }
}

export async function fetchProviderHealth(): Promise<HealthResult<ProviderHealthResponse>> {
  const start = performance.now();
  try {
    const response = await fetch(`${BACKEND_URL}/api/v1/provider/health`);
    const latencyMs = Math.round(performance.now() - start);
    const { data, rawText, isJson } = await parseJsonSafe<ProviderHealthResponse>(response);
    return {
      data: isJson ? data : null,
      statusCode: response.status,
      statusText: response.statusText || (response.ok ? "OK" : "Error"),
      latencyMs,
      error: buildApiError(response, data, rawText, isJson),
      rawJson: isJson
        ? JSON.stringify(data, null, 2)
        : JSON.stringify({ status: response.status, raw: rawText.slice(0, 300) }, null, 2),
    };
  } catch (err) {
    const latencyMs = Math.round(performance.now() - start);
    const msg = err instanceof Error ? err.message : String(err);
    return {
      data: null,
      statusCode: null,
      statusText: "Connection Failed",
      latencyMs,
      error: msg,
      rawJson: JSON.stringify({ error: msg }, null, 2),
    };
  }
}

export async function testProviderConnection(): Promise<HealthResult<ConnectionTestResponse>> {
  const start = performance.now();
  try {
    const headers = await getAuthHeaders({ "Content-Type": "application/json" });
    const response = await fetch(`${BACKEND_URL}/api/v1/provider/test`, {
      method: "POST",
      headers,
      credentials: "include",
    });
    const latencyMs = Math.round(performance.now() - start);
    const { data, rawText, isJson } = await parseJsonSafe<ConnectionTestResponse>(response);
    return {
      data: isJson ? data : null,
      statusCode: response.status,
      statusText: response.statusText || (response.ok ? "OK" : "Error"),
      latencyMs,
      error: buildApiError(response, data, rawText, isJson),
      rawJson: isJson
        ? JSON.stringify(data, null, 2)
        : JSON.stringify({ status: response.status, raw: rawText.slice(0, 300) }, null, 2),
    };
  } catch (err) {
    const latencyMs = Math.round(performance.now() - start);
    const msg = err instanceof Error ? err.message : String(err);
    return {
      data: null,
      statusCode: null,
      statusText: "Connection Failed",
      latencyMs,
      error: msg,
      rawJson: JSON.stringify({ error: msg }, null, 2),
    };
  }
}

export async function generateCompletion(
  payload: PromptRequest
): Promise<HealthResult<PromptResponse>> {
  const start = performance.now();
  try {
    const headers = await getAuthHeaders({ "Content-Type": "application/json" });
    const response = await fetch(`${BACKEND_URL}/api/v1/generate`, {
      method: "POST",
      headers,
      credentials: "include",
      body: JSON.stringify(payload),
    });
    const latencyMs = Math.round(performance.now() - start);
    const { data, rawText, isJson } = await parseJsonSafe<PromptResponse>(response);
    return {
      data: isJson ? data : null,
      statusCode: response.status,
      statusText: response.statusText || (response.ok ? "OK" : "Error"),
      latencyMs,
      error: buildApiError(response, data, rawText, isJson),
      rawJson: isJson
        ? JSON.stringify(data, null, 2)
        : JSON.stringify({ status: response.status, raw: rawText.slice(0, 300) }, null, 2),
    };
  } catch (err) {
    const latencyMs = Math.round(performance.now() - start);
    const msg = err instanceof Error ? err.message : String(err);
    return {
      data: null,
      statusCode: null,
      statusText: "Request Failed",
      latencyMs,
      error: msg,
      rawJson: JSON.stringify({ error: msg }, null, 2),
    };
  }
}
