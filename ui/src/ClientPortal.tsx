import { useState } from "react";
import { Users, Upload, FileText, Download, Package } from "lucide-react";

interface ExportForm {
  title: string;
  transcript: string;
  script: string;
  notes: string;
}

export default function ClientPortal() {
  const [form, setForm] = useState<ExportForm>({ title: "", transcript: "", script: "", notes: "" });
  const [loading, setLoading] = useState(false);
  const [msg, setMsg] = useState("");

  const exportNotebook = async () => {
    if (!form.title.trim()) return;
    setLoading(true); setMsg("");
    try {
      const r = await fetch("/v1/export/notebooklm", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          title: form.title,
          transcript: form.transcript || null,
          script: form.script || null,
          notes: form.notes,
          metadata: { generated_by: "ALPHA", date: new Date().toISOString().split("T")[0] },
        }),
      });
      if (!r.ok) throw new Error("שגיאה בייצוא");
      const blob = await r.blob();
      const filename = r.headers.get("Content-Disposition")?.match(/filename="(.+)"/)?.[1] ?? "export.zip";
      const a = document.createElement("a");
      a.href = URL.createObjectURL(blob);
      a.download = filename;
      a.click();
      setMsg(`ייצוא הושלם: ${r.headers.get("X-Summary") ?? ""}`);
    } catch (e) {
      setMsg(e instanceof Error ? e.message : "שגיאה");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="workspace-panel">
      <div className="section-heading"><div><div className="section-kicker">CLIENT PORTAL</div><h2>פורטל לקוחות</h2></div></div>

      <div className="info-banner" style={{ background: "rgba(123,94,167,0.12)", border: "1px solid rgba(123,94,167,0.3)", borderRadius: 8, padding: "12px 16px", marginBottom: 20 }}>
        <strong>NotebookLM Bridge</strong>
        <p style={{ fontSize: 13, opacity: 0.8, margin: "4px 0 0" }}>
          ייצא תמלולים ותסריטים כחבילת ZIP מוכנה ל-NotebookLM של Google.
          פתח NotebookLM ← צור מחברת חדשה ← Upload ← העלה את notebooklm_source.txt.
        </p>
      </div>

      <div className="form-card">
        <input className="text-input" placeholder="כותרת הפרויקט *" value={form.title} onChange={e => setForm(f => ({ ...f, title: e.target.value }))} />

        <label style={{ display: "block", marginTop: 12, marginBottom: 4, fontSize: 12, opacity: 0.6 }}>תמלול (אופציונלי)</label>
        <textarea className="text-input" style={{ minHeight: 80 }} placeholder="הדבק תמלול..." value={form.transcript} onChange={e => setForm(f => ({ ...f, transcript: e.target.value }))} />

        <label style={{ display: "block", marginTop: 12, marginBottom: 4, fontSize: 12, opacity: 0.6 }}>תסריט (אופציונלי)</label>
        <textarea className="text-input" style={{ minHeight: 80 }} placeholder="הדבק תסריט..." value={form.script} onChange={e => setForm(f => ({ ...f, script: e.target.value }))} />

        <label style={{ display: "block", marginTop: 12, marginBottom: 4, fontSize: 12, opacity: 0.6 }}>הערות (אופציונלי)</label>
        <textarea className="text-input" style={{ minHeight: 50 }} placeholder="הערות נוספות..." value={form.notes} onChange={e => setForm(f => ({ ...f, notes: e.target.value }))} />

        <button className="btn-primary" style={{ marginTop: 14 }} onClick={exportNotebook} disabled={loading || !form.title.trim()}>
          {loading ? "מייצא..." : <><Download size={15} /> ייצא ל-NotebookLM</>}
        </button>
        {msg && <p className="status-msg" style={{ marginTop: 8 }}>{msg}</p>}
      </div>

      <div className="section-heading" style={{ marginTop: 32 }}><div><div className="section-kicker">COMING SOON</div><h2>בקרוב</h2></div></div>
      <div className="feature-list" style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 10 }}>
        {[
          { icon: Upload, label: "העלאת חומרים ללקוחות" },
          { icon: FileText, label: "מעקב הזמנות" },
          { icon: Package, label: "חבילות שירות" },
          { icon: Users, label: "ניהול לקוחות" },
        ].map(({ icon: Icon, label }) => (
          <div key={label} style={{ padding: "12px 14px", borderRadius: 8, border: "1px solid rgba(255,255,255,0.08)", opacity: 0.5, display: "flex", gap: 8, alignItems: "center" }}>
            <Icon size={16} />
            <span style={{ fontSize: 13 }}>{label}</span>
          </div>
        ))}
      </div>
    </div>
  );
}
