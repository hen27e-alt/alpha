import { useState } from "react";
import { BarChart3, Upload, LoaderCircle, Music, Zap, Activity } from "lucide-react";

interface Analysis {
  duration_seconds: number;
  sample_rate: number;
  channels: number;
  rms_db: number;
  peak_db: number;
  bpm?: number;
  bpm_confidence?: number;
  key?: string;
  key_confidence?: number;
  spectral_centroid_hz?: number;
  zero_crossing_rate?: number;
  provider: string;
}

export default function AudioAnalysisWorkspace() {
  const [file, setFile] = useState<File | null>(null);
  const [analysis, setAnalysis] = useState<Analysis | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const analyze = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!file) return;
    setBusy(true); setError(""); setAnalysis(null);
    try {
      const form = new FormData();
      form.append("file", file);
      const res = await fetch("/v1/audio/analyze", { method: "POST", body: form });
      const data = await res.json();
      if (!res.ok) throw new Error(data?.detail?.message ?? "הניתוח נכשל");
      setAnalysis(data.analysis);
    } catch (e) { setError(e instanceof Error ? e.message : "שגיאה בניתוח"); }
    finally { setBusy(false); }
  };

  const fmt = (s: number) => {
    const m = Math.floor(s / 60);
    const sec = Math.floor(s % 60);
    return `${m}:${sec.toString().padStart(2, "0")}`;
  };

  const confidenceBadge = (v?: number) =>
    v == null ? null : (
      <span style={{ fontSize: 10, opacity: 0.55, marginRight: 4 }}>
        {Math.round(v * 100)}% ביטחון
      </span>
    );

  return (
    <div className="module-view">
      <div className="module-view-head">
        <div className="module-icon large"><BarChart3 size={24} /></div>
        <div>
          <span className="section-kicker">AUDIO ANALYSIS</span>
          <h2>ניתוח אודיו</h2>
          <p>BPM, מפתח, עוצמה ומאפיינים ספקטרליים</p>
        </div>
      </div>

      <form className="audio-tool-card" onSubmit={analyze}>
        <label className="upload-zone">
          <Upload size={23} />
          <strong>{file ? file.name : "בחר קובץ אודיו לניתוח"}</strong>
          <span>{file ? `${(file.size / (1024 * 1024)).toFixed(1)} MB` : "MP3, WAV, M4A, FLAC"}</span>
          <input type="file" accept="audio/*,video/*" style={{ display: "none" }}
            onChange={e => setFile(e.target.files?.[0] ?? null)} />
        </label>

        <div className="audio-form-footer">
          <button className="btn btn-primary" type="submit" disabled={busy || !file}>
            {busy ? <LoaderCircle size={16} className="spin" /> : <Activity size={16} />}
            {busy ? "מנתח..." : "נתח"}
          </button>
        </div>

        {error && <p className="audio-error">{error}</p>}
      </form>

      {analysis && (
        <div className="audio-result">
          <div className="audio-result-head">
            <BarChart3 size={16} />
            <strong>תוצאות הניתוח</strong>
            <span style={{ fontSize: 11, opacity: 0.5 }}>{analysis.provider}</span>
          </div>

          <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fill,minmax(160px,1fr))", gap: 10, marginTop: 10 }}>
            <AnalysisTile icon={<Music size={16} />} label="אורך" value={fmt(analysis.duration_seconds)} />
            <AnalysisTile icon={<Activity size={16} />} label="קצב דגימה" value={`${analysis.sample_rate.toLocaleString()} Hz`} />
            <AnalysisTile icon={<Zap size={16} />} label="עוצמה (RMS)" value={`${analysis.rms_db.toFixed(1)} dB`} />
            <AnalysisTile icon={<Zap size={16} />} label="שיא (Peak)" value={`${analysis.peak_db.toFixed(1)} dB`} />

            {analysis.bpm != null && (
              <AnalysisTile
                icon={<Music size={16} />}
                label="קצב (BPM)"
                value={`${analysis.bpm.toFixed(1)}`}
                badge={confidenceBadge(analysis.bpm_confidence)}
              />
            )}

            {analysis.key && (
              <AnalysisTile
                icon={<Music size={16} />}
                label="מפתח"
                value={analysis.key}
                badge={confidenceBadge(analysis.key_confidence)}
              />
            )}

            {analysis.spectral_centroid_hz != null && (
              <AnalysisTile icon={<BarChart3 size={16} />} label="מרכז ספקטרלי" value={`${Math.round(analysis.spectral_centroid_hz)} Hz`} />
            )}
          </div>
        </div>
      )}
    </div>
  );
}

function AnalysisTile({ icon, label, value, badge }: {
  icon: React.ReactNode; label: string; value: string; badge?: React.ReactNode;
}) {
  return (
    <div style={{
      background: "rgba(255,255,255,.04)", border: "1px solid rgba(255,255,255,.08)",
      borderRadius: 10, padding: "10px 13px", display: "flex", flexDirection: "column", gap: 4,
    }}>
      <span style={{ display: "flex", alignItems: "center", gap: 6, opacity: 0.5, fontSize: 11 }}>
        {icon}{label}
      </span>
      <span style={{ fontWeight: 700, fontSize: 18, letterSpacing: ".02em" }}>{value}</span>
      {badge}
    </div>
  );
}
