import { useState, useEffect, useRef } from "react";
import { useToast } from "./Toast";

interface Job {
  id: string;
  type: string;
  status: string;
  progress: number;
  created_at: string;
  error?: string;
}

function ProgressBar({ value }: { value: number }) {
  return (
    <div style={{ background: "var(--surface-elevated)", borderRadius: "var(--radius-full)",
      height: 6, overflow: "hidden", marginTop: 6 }}>
      <div style={{ height: "100%", width: `${value}%`,
        background: "linear-gradient(90deg, var(--accent-emerald), var(--accent-gold))",
        borderRadius: "var(--radius-full)", transition: "width 0.3s ease" }} />
    </div>
  );
}

function JobCard({ job, onCancel }: { job: Job; onCancel: (id: string) => void }) {
  const [liveProgress, setLiveProgress] = useState(job.progress);
  const [liveStatus, setLiveStatus] = useState(job.status);
  const esRef = useRef<EventSource | null>(null);

  useEffect(() => {
    if (job.status === "running" || job.status === "pending") {
      const token = localStorage.getItem("alpha_token") || "";
      const es = new EventSource(`/v1/jobs/${job.id}/stream?token=${encodeURIComponent(token)}`);
      esRef.current = es;
      es.onmessage = (e) => {
        const d = JSON.parse(e.data);
        setLiveProgress(d.progress || 0);
        setLiveStatus(d.status || job.status);
      };
      es.addEventListener("done", (e: MessageEvent) => {
        const d = JSON.parse(e.data);
        setLiveStatus(d.status);
        setLiveProgress(100);
        es.close();
      });
      es.onerror = () => es.close();
      return () => es.close();
    }
  }, [job.id, job.status]);

  const statusColor = {
    completed: "var(--accent-emerald)",
    failed: "#ef4444",
    running: "var(--accent-gold)",
    pending: "var(--text-muted)",
    cancelled: "var(--text-muted)",
  }[liveStatus] || "var(--text-muted)";

  return (
    <div className="card" style={{ padding: "var(--space-3)" }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
        <div>
          <span style={{ fontWeight: 600, fontSize: "var(--text-sm)" }}>{job.type}</span>
          <span style={{ marginInlineStart: 8, fontSize: "var(--text-xs)",
            color: statusColor, fontWeight: 600 }}>
            {liveStatus.toUpperCase()}
          </span>
          {(liveStatus === "running" || liveStatus === "pending") && (
            <span style={{ marginInlineStart: 6, fontSize: "var(--text-xs)", color: "var(--text-muted)" }}>
              {liveProgress}%
            </span>
          )}
        </div>
        <div style={{ display: "flex", gap: "var(--space-2)", alignItems: "center" }}>
          <span style={{ fontSize: "var(--text-xs)", color: "var(--text-muted)" }}>
            {new Date(job.created_at).toLocaleTimeString("he-IL")}
          </span>
          {(liveStatus === "running" || liveStatus === "pending") && (
            <button className="btn btn-danger" style={{ fontSize: "var(--text-xs)", padding: "2px 8px" }}
              onClick={() => onCancel(job.id)}>Cancel</button>
          )}
        </div>
      </div>

      {(liveStatus === "running" || liveStatus === "pending") && (
        <ProgressBar value={liveProgress} />
      )}

      {job.error && (
        <div style={{ marginTop: 6, fontSize: "var(--text-xs)", color: "#ef4444",
          background: "rgba(239,68,68,0.1)", borderRadius: "var(--radius-sm)", padding: "4px 8px" }}>
          {job.error}
        </div>
      )}
    </div>
  );
}

export default function JobsPanel() {
  const [jobs, setJobs] = useState<Job[]>([]);
  const [loading, setLoading] = useState(false);
  const [filter, setFilter] = useState("all");
  const { add: addToast } = useToast();
  const headers = { Authorization: `Bearer ${localStorage.getItem("alpha_token") || ""}` };

  const load = async () => {
    setLoading(true);
    try {
      const r = await fetch("/v1/jobs?limit=50", { headers });
      const d = await r.json();
      setJobs(d.jobs || []);
    } catch {
      addToast({title: "Failed to load jobs", type: "error"});
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { load(); const t = setInterval(load, 5000); return () => clearInterval(t); }, []);

  const cancel = async (id: string) => {
    await fetch(`/v1/jobs/${id}/cancel`, { method: "POST", headers });
    addToast({title: "Job cancelled", type: "info"});
    load();
  };

  const filtered = jobs.filter(j => filter === "all" || j.status === filter);

  const counts = jobs.reduce((acc, j) => {
    acc[j.status] = (acc[j.status] || 0) + 1; return acc;
  }, {} as Record<string, number>);

  return (
    <div className="workspace">
      <div className="workspace-header">
        <h2>Jobs Monitor</h2>
        <button className="btn btn-secondary" onClick={load}>Refresh</button>
      </div>

      {/* Stats row */}
      <div style={{ display: "flex", gap: "var(--space-3)", marginBottom: "var(--space-4)", flexWrap: "wrap" }}>
        {[["all", "All"], ["running", "Running"], ["pending", "Pending"], ["completed", "Done"], ["failed", "Failed"]].map(([k, l]) => (
          <button key={k} className={`btn ${filter === k ? "btn-primary" : "btn-secondary"}`}
            style={{ fontSize: "var(--text-xs)" }} onClick={() => setFilter(k)}>
            {l} {k === "all" ? `(${jobs.length})` : counts[k] ? `(${counts[k]})` : ""}
          </button>
        ))}
      </div>

      {loading && filtered.length === 0 ? (
        <div style={{ textAlign: "center", padding: "var(--space-8)", color: "var(--text-muted)" }}>Loading...</div>
      ) : filtered.length === 0 ? (
        <div style={{ textAlign: "center", padding: "var(--space-8)", color: "var(--text-muted)" }}>
          No jobs {filter !== "all" ? `with status "${filter}"` : "yet"}
        </div>
      ) : (
        <div style={{ display: "grid", gap: "var(--space-2)" }}>
          {filtered.map(job => <JobCard key={job.id} job={job} onCancel={cancel} />)}
        </div>
      )}
    </div>
  );
}
