import React, { useEffect, useState } from "react";
import {
  fetchLiveness,
  fetchReadiness,
  HealthResult,
  LivenessResponse,
  ReadinessResponse,
} from "./services/api";
import "./App.css";

export const App: React.FC = () => {
  const [liveness, setLiveness] = useState<HealthResult<LivenessResponse> | null>(null);
  const [readiness, setReadiness] = useState<HealthResult<ReadinessResponse> | null>(null);
  const [loading, setLoading] = useState<boolean>(false);
  const [lastChecked, setLastChecked] = useState<string>("");

  const checkHealth = async () => {
    setLoading(true);
    const [liveRes, readyRes] = await Promise.all([
      fetchLiveness(),
      fetchReadiness(),
    ]);
    setLiveness(liveRes);
    setReadiness(readyRes);
    setLastChecked(new Date().toLocaleTimeString());
    setLoading(false);
  };

  useEffect(() => {
    checkHealth();
  }, []);

  return (
    <div className="container">
      <header className="header">
        <div className="badge">Milestone 1 — Slice 1.1</div>
        <h1>Multi-Agent Orchestra</h1>
        <p className="subtitle">
          Walking Skeleton: Frontend &harr; FastAPI &harr; MongoDB Health Probes
        </p>
      </header>

      <div className="actions">
        <button className="refresh-btn" onClick={checkHealth} disabled={loading}>
          {loading ? "Probing Endpoints..." : "Ping Health Endpoints"}
        </button>
        {lastChecked && (
          <span className="timestamp">Last probed: {lastChecked}</span>
        )}
      </div>

      <div className="grid">
        {/* Card 1: Backend Liveness */}
        <div className="card">
          <div className="card-header">
            <div>
              <h2>Backend Liveness</h2>
              <span className="endpoint-tag">GET /health</span>
            </div>
            {liveness && (
              <span
                className={`status-pill ${
                  liveness.statusCode === 200 ? "status-ok" : "status-fail"
                }`}
              >
                {liveness.statusCode
                  ? `${liveness.statusCode} ${liveness.statusText}`
                  : "Offline"}
              </span>
            )}
          </div>
          <p className="card-desc">
            Verifies that the FastAPI application is alive and responding to HTTP
            requests. Does not depend on external services.
          </p>

          <div className="meta-row">
            <span>Latency:</span>
            <strong>{liveness ? `${liveness.latencyMs} ms` : "—"}</strong>
          </div>

          <div className="code-block">
            <span className="code-label">Raw Backend Response:</span>
            <pre>
              {liveness ? liveness.rawJson : "Waiting for response..."}
            </pre>
          </div>
        </div>

        {/* Card 2: MongoDB Readiness */}
        <div className="card">
          <div className="card-header">
            <div>
              <h2>MongoDB Readiness</h2>
              <span className="endpoint-tag">GET /health/ready</span>
            </div>
            {readiness && (
              <span
                className={`status-pill ${
                  readiness.statusCode === 200 ? "status-ok" : "status-warn"
                }`}
              >
                {readiness.statusCode
                  ? `${readiness.statusCode} ${readiness.statusText}`
                  : "Unreachable"}
              </span>
            )}
          </div>
          <p className="card-desc">
            Executes a real <code>ping</code> command against MongoDB via the
            official <code>AsyncMongoClient</code>. Returns 200 when ready, or
            503 when disconnected.
          </p>

          <div className="meta-row">
            <span>Latency:</span>
            <strong>{readiness ? `${readiness.latencyMs} ms` : "—"}</strong>
          </div>

          <div className="code-block">
            <span className="code-label">Raw Database Probe Response:</span>
            <pre>
              {readiness ? readiness.rawJson : "Waiting for response..."}
            </pre>
          </div>
        </div>
      </div>

      <footer className="footer">
        <h3>Architecture Note for Beginners</h3>
        <p>
          <strong>Liveness</strong> checks if your backend server process is alive.
          <strong> Readiness</strong> checks if your database is ready to store
          conversations and tasks. Keeping these separate ensures that if MongoDB
          is temporarily restarting, FastAPI still reports its status cleanly
          instead of crashing.
        </p>
      </footer>
    </div>
  );
};

export default App;
