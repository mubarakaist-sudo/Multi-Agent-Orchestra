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

export async function fetchLiveness(): Promise<HealthResult<LivenessResponse>> {
  const start = performance.now();
  try {
    const response = await fetch(`${BACKEND_URL}/health`);
    const latencyMs = Math.round(performance.now() - start);
    const json = await response.json();
    return {
      data: json,
      statusCode: response.status,
      statusText: response.statusText || (response.ok ? "OK" : "Error"),
      latencyMs,
      error: response.ok ? null : `HTTP ${response.status}`,
      rawJson: JSON.stringify(json, null, 2),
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
    const json = await response.json();
    return {
      data: json,
      statusCode: response.status,
      statusText: response.statusText || (response.ok ? "OK" : "Service Unavailable"),
      latencyMs,
      error: response.ok ? null : (json.error || `HTTP ${response.status}`),
      rawJson: JSON.stringify(json, null, 2),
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
    const json = await response.json();
    return {
      data: json,
      statusCode: response.status,
      statusText: response.statusText || (response.ok ? "OK" : "Error"),
      latencyMs,
      error: response.ok ? null : (json.error || `HTTP ${response.status}`),
      rawJson: JSON.stringify(json, null, 2),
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
    const response = await fetch(`${BACKEND_URL}/api/v1/provider/test`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
    });
    const latencyMs = Math.round(performance.now() - start);
    const json = await response.json();
    return {
      data: json,
      statusCode: response.status,
      statusText: response.statusText || (response.ok ? "OK" : "Error"),
      latencyMs,
      error: response.ok ? null : (json.error || `HTTP ${response.status}`),
      rawJson: JSON.stringify(json, null, 2),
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
    const response = await fetch(`${BACKEND_URL}/api/v1/generate`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const latencyMs = Math.round(performance.now() - start);
    const json = await response.json();
    return {
      data: json,
      statusCode: response.status,
      statusText: response.statusText || (response.ok ? "OK" : "Error"),
      latencyMs,
      error: response.ok ? null : (json.error || `HTTP ${response.status}`),
      rawJson: JSON.stringify(json, null, 2),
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
