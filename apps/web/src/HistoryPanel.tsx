import { useEffect, useState } from "react";
import type { Investigation } from "./App";

type Mode = "deterministic" | "gemini";

type HistoryItem = {
  id: string;
  created_at: string;
  mode: Mode;
  status: string;
  summary: string;
};

type Props = {
  refreshKey?: string;
  onOpen: (result: Investigation, mode: Mode) => void;
};

export default function HistoryPanel({ refreshKey, onOpen }: Props) {
  const [items, setItems] = useState<HistoryItem[]>([]);
  const [error, setError] = useState("");
  const [opening, setOpening] = useState<string | null>(null);
  const [revision, setRevision] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    let active = true;

    async function load() {
      setError("");
      try {
        const response = await fetch("/api/history", {
          cache: "no-store",
          signal: controller.signal,
        });
        if (!response.ok) {
          throw new Error(`History unavailable (${response.status}).`);
        }
        const data = await response.json();
        if (active) setItems(data.investigations);
      } catch (cause) {
        if (active) {
          setError(cause instanceof Error ? cause.message : "History failed.");
        }
      }
    }

    void load();
    return () => {
      active = false;
      controller.abort();
    };
  }, [refreshKey, revision]);

  async function openSaved(id: string) {
    setOpening(id);
    setError("");
    try {
      const response = await fetch(`/api/history/${id}`, {
        cache: "no-store",
        signal: AbortSignal.timeout(15_000),
      });
      if (!response.ok) {
        throw new Error(`Could not open saved result (${response.status}).`);
      }
      const saved = await response.json();
      onOpen(
        { ...saved.result, investigation_id: saved.id },
        saved.mode,
      );
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Could not open result.");
    } finally {
      setOpening(null);
    }
  }

  return (
    <section className="panel history-panel" aria-label="Saved investigations">
      <p className="eyebrow">Saved investigations</p>
      <h2>Reopen the evidence.</h2>
      <p className="muted">
        Opening a saved investigation does not make a model request.
      </p>
      <button
        className="history-refresh"
        onClick={() => setRevision((value) => value + 1)}
      >
        Refresh history
      </button>

      {error && <p className="error" role="alert">{error}</p>}
      {!error && items.length === 0 && (
        <p className="muted">No saved investigations loaded yet.</p>
      )}

      {items.map((item) => (
        <article className="history-row" key={item.id}>
          <span className="badge">{item.mode}</span>
          <p>{item.summary}</p>
          <p className="muted">
            {new Date(item.created_at).toLocaleString()} ·{" "}
            {item.status.replaceAll("_", " ")}
          </p>
          <button
            disabled={opening !== null}
            onClick={() => void openSaved(item.id)}
          >
            {opening === item.id ? "Opening…" : "Open saved investigation"}
          </button>
        </article>
      ))}
    </section>
  );
}
