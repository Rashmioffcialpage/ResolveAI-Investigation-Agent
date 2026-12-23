import { useState } from "react";
import "./App.css";
import ExportApproval from "./ExportApproval";
import HistoryPanel from "./HistoryPanel";

export type Investigation = {
  investigation_id?: string;
  customer_id: string;
  status: "verified_in_simulator" | "escalated";
  summary: string;
  evidence: { tool: string; result: Record<string, unknown> }[];
  trajectory: { tool: string; outcome: string; error_type?: string }[];
  proposed_payload: Record<string, unknown> | null;
  external_action_taken: false;
  mode?: "gemini";
  proposal?: {
    decision: "rename_field" | "escalate";
    explanation: string;
  } | null;
  usage?: {
    model?: string;
    input_tokens?: number | null;
    output_tokens?: number | null;
    total_tokens?: number | null;
  };
};

const labels: Record<string, string> = {
  read_delivery_logs: "Read incident logs",
  inspect_webhook_contract: "Inspect API contract",
  replay_original: "Reproduce the failure",
  verify_proposal: "Verify proposed correction",
  generate_proposal: "Generate Gemini proposal",
  validate_proposal: "Validate proposal boundaries",
};

export default function App() {
  const [result, setResult] = useState<Investigation | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [mode, setMode] = useState<"deterministic" | "gemini">("deterministic");

  async function investigate() {
    setBusy(true);
    setError("");
    setResult(null);

    try {
      const response = await fetch(
        mode === "gemini" ? "/api/investigations/ai" : "/api/investigations",
        {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ customer_id: "demo-logistics" }),
        signal: AbortSignal.timeout(30_000),
      });

      if (!response.ok) {
        throw new Error(`Investigation request failed (${response.status}).`);
      }

      const data: Investigation = await response.json();
      setResult(data);
    } catch (cause) {
      setError(
        cause instanceof Error ? cause.message : "Investigation failed.",
      );
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="shell">
      <header className="topbar">
        <a className="brand" href="/">ResolveAI</a>
        <span className="badge">
          {mode === "gemini"
            ? "Gemini diagnosis · Local verification"
            : "Local simulator · No LLM"}
        </span>
      </header>

      <section className="intro">
        <p className="eyebrow">Technical support investigations</p>
        <h1>Find the failure.<br />Verify the next step.</h1>
        <p className="subtitle">
          Investigate a synthetic delivery webhook incident using logs,
          the API contract, and reproducible tests.
        </p>
      </section>

      <div className="workspace">
        <aside className="panel incident">
          <p className="eyebrow">Incident / 001</p>
          <h2>Delivery webhook rejected</h2>
          <p>
            Our delivery webhook stopped accepting events after an
            integration update.
          </p>

          <dl>
            <dt>Customer</dt>
            <dd>Demo Logistics</dd>
            <dt>Endpoint</dt>
            <dd><code>POST /webhooks/delivery</code></dd>
            <dt>Reported response</dt>
            <dd>422 · Validation error</dd>
          </dl>

          <label htmlFor="investigation-mode">Select investigation mode</label>
          <select
            id="investigation-mode"
            value={mode}
            disabled={busy}
            onChange={(event) => {
              setMode(event.target.value as "deterministic" | "gemini");
              setResult(null);
              setError("");
            }}
          >
            <option value="deterministic">Deterministic · No model request</option>
            <option value="gemini">Gemini · Uses API quota</option>
          </select>

          <button onClick={investigate} disabled={busy}>
            {busy ? "Investigating…" : "Investigate incident →"}
          </button>

          <p className="muted">
            {mode === "gemini"
              ? "Clicking Investigate sends synthetic evidence to Gemini. Proposals must pass application validation and local replay."
              : "Uses an explicit field-renaming rule. Requests are replayed only against the in-process simulator."}
          </p>
          {error && <p className="error" role="alert">{error}</p>}
          <p className="sr-only" role="status">
            {busy ? "Investigation running." : result ? "Investigation complete." : ""}
          </p>
        </aside>

        <section className="results" aria-label="Investigation results">
          {!result && (
            <div className="panel empty">
              <p className="eyebrow">Investigation workspace</p>
              <h2>{busy ? "Collecting evidence…" : "Evidence before action."}</h2>
              <p className="muted">
                The investigation will reproduce the failure and test a
                supported correction. Unverified cases are escalated.
              </p>
            </div>
          )}

          {result && (
            <>
              <div className="panel">
                <span className={`badge ${result.status === "escalated" ? "warning" : ""}`}>
                  {result.status === "verified_in_simulator"
                    ? "Verified in simulator"
                    : "Human review required"}
                </span>
                <h2>Investigation outcome</h2>
                <p>{result.summary}</p>
                {result.proposal && (
                  <>
                    <h3>Model explanation</h3>
                    <p>{result.proposal.explanation}</p>
                  </>
                )}
                {result.mode === "gemini" && (
                  <p className="muted">
                    Model: {result.usage?.model ?? "Unavailable"} · Reported total
                    tokens: {result.usage?.total_tokens ?? "Unavailable"}
                  </p>
                )}
                <p className="muted">
                  No external action was taken. Simulator success does
                  not establish that a production change is safe.
                </p>
              </div>

              <div className="panel">
                <p className="eyebrow">Tool execution history</p>
                <ol className="steps">
                  {result.trajectory.map((step, index) => (
                    <li key={`${step.tool}-${index}`}>
                      <span>{labels[step.tool] || step.tool}</span>
                      <span className={step.outcome === "error" ? "failure" : "success"}>
                        {step.outcome}
                      </span>
                    </li>
                  ))}
                </ol>
                <p className="muted">
                  A successful tool call can return an HTTP failure as
                  evidence; it does not mean the webhook succeeded.
                </p>
              </div>

              {result.status === "verified_in_simulator" &&
                result.investigation_id && (
                  <ExportApproval
                    key={result.investigation_id}
                    investigationId={result.investigation_id}
                  />
                )}

              {result.proposed_payload && (
                <div className="panel">
                  <p className="eyebrow">Proposed request body</p>
                  <pre>{JSON.stringify(result.proposed_payload, null, 2)}</pre>
                  <p className="muted">Proposal only; nothing was deployed.</p>
                </div>
              )}

              <div className="panel">
                <p className="eyebrow">Evidence records</p>
                <h2>Inspect the supporting data</h2>
                {result.evidence.map((item, index) => (
                  <details key={`${item.tool}-${index}`}>
                    <summary>{labels[item.tool] || item.tool}</summary>
                    <pre>{JSON.stringify(item.result, null, 2)}</pre>
                  </details>
                ))}
              </div>
            </>
          )}
        </section>
      </div>

      <HistoryPanel
        refreshKey={result?.investigation_id}
        onOpen={(saved, savedMode) => {
          setResult(saved);
          setMode(savedMode);
          setError("");
        }}
      />

      <footer>
        Synthetic data · Deterministic investigation · No customer systems modified
      </footer>
    </main>
  );
}
