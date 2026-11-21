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

const BACKEND_URL = "http://127.0.0.1:8000";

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
