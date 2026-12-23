import { useState } from "react";

export default function ExportApproval({
  investigationId,
}: {
  investigationId: string;
}) {
  const [reviewer, setReviewer] = useState("");
  const [approved, setApproved] = useState(false);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  async function exportProposal() {
    setBusy(true);
    setError("");
    setMessage("");

    try {
      const response = await fetch(
        `/api/history/${investigationId}/approve-export`,
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            approved,
            reviewer_label: reviewer.trim(),
          }),
          signal: AbortSignal.timeout(15_000),
        },
      );

      if (!response.ok) {
        throw new Error(`Export approval failed (${response.status}).`);
      }

      const artifact = await response.json();
      const blob = new Blob(
        [JSON.stringify(artifact, null, 2)],
        { type: "application/json" },
      );
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = `resolveai-proposal-${investigationId}.json`;
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.setTimeout(() => URL.revokeObjectURL(url), 1000);

      setMessage(
        "Approval recorded and download requested. No production change was applied.",
      );
    } catch (cause) {
      setError(
        cause instanceof Error ? cause.message : "Export failed.",
      );
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="panel">
      <p className="eyebrow">Human review checkpoint</p>
      <h2>Approve proposal export</h2>
      <p className="muted">
        Review the evidence before exporting. Your reviewer label is
        self-reported; this local demo does not authenticate reviewers.
        Repeat approvals return the original approved snapshot.
      </p>

      <label htmlFor="reviewer-label">Reviewer label</label>
      <input
        id="reviewer-label"
        value={reviewer}
        maxLength={100}
        disabled={busy}
        onChange={(event) => setReviewer(event.target.value)}
        placeholder="Your name"
      />

      <label className="approval-check">
        <input
          type="checkbox"
          checked={approved}
          disabled={busy}
          onChange={(event) => setApproved(event.target.checked)}
        />
        <span>
          I reviewed the evidence and approve exporting this proposal.
          This does not authorize applying it to production.
        </span>
      </label>

      <button
        disabled={busy || !approved || !reviewer.trim()}
        onClick={() => void exportProposal()}
      >
        {busy ? "Recording approval…" : "Approve & download JSON"}
      </button>

      {message && <p role="status">{message}</p>}
      {error && <p className="error" role="alert">{error}</p>}
    </section>
  );
}
