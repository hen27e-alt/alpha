import { useState } from "react";
import { Film, Loader2 } from "lucide-react";

export default function VideoFactoryWorkspace() {
  const [mode, setMode] = useState<"visualizer" | "slideshow">("visualizer");
  const [audioFile, setAudioFile] = useState<File | null>(null);
  const [imageFiles, setImageFiles] = useState<File[]>([]);
  const [imageDuration, setImageDuration] = useState(5);
  const [videoUrl, setVideoUrl] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const buildVisualizer = async () => {
    if (!audioFile) return;
    setLoading(true); setError(""); setVideoUrl(null);
    try {
      const fd = new FormData();
      fd.append("file", audioFile);
      const r = await fetch("/v1/video/visualizer", { method: "POST", body: fd });
      if (!r.ok) { const d = await r.json(); throw new Error(d?.detail?.message ?? "שגיאה"); }
      setVideoUrl(URL.createObjectURL(await r.blob()));
    } catch (e) { setError(e instanceof Error ? e.message : "שגיאה"); }
    finally { setLoading(false); }
  };

  const buildSlideshow = async () => {
    if (!audioFile) return;
    setLoading(true); setError(""); setVideoUrl(null);
    try {
      const fd = new FormData();
      fd.append("audio_file", audioFile);
      imageFiles.forEach(img => fd.append("images", img));
      fd.append("image_duration_s", String(imageDuration));
      const r = await fetch("/v1/video/assemble", { method: "POST", body: fd });
      if (!r.ok) { const d = await r.json(); throw new Error(d?.detail?.message ?? "שגיאה"); }
      setVideoUrl(URL.createObjectURL(await r.blob()));
    } catch (e) { setError(e instanceof Error ? e.message : "שגיאה"); }
    finally { setLoading(false); }
  };

  return (
    <div className="workspace-panel">
      <div className="section-heading"><div><div className="section-kicker">VIDEO FACTORY</div><h2>מפעל וידאו</h2></div></div>

      <div className="tab-row" style={{ display: "flex", gap: 8, marginBottom: 16 }}>
        {[{ id: "visualizer", label: "ויזואליזר גלי קול" }, { id: "slideshow", label: "סלייד שואו" }].map(t => (
          <button key={t.id} className={mode === t.id ? "tab-btn active" : "tab-btn"}
            style={{ padding: "8px 16px", borderRadius: 6, border: "1px solid", borderColor: mode === t.id ? "#7b5ea7" : "rgba(255,255,255,0.1)", background: mode === t.id ? "#7b5ea722" : "transparent", color: "inherit", cursor: "pointer" }}
            onClick={() => setMode(t.id as typeof mode)}>
            {t.label}
          </button>
        ))}
      </div>

      <div className="form-card">
        <label style={{ display: "block", marginBottom: 6, fontSize: 12, opacity: 0.6 }}>קובץ אודיו *</label>
        <input type="file" accept="audio/*" onChange={e => setAudioFile(e.target.files?.[0] ?? null)} style={{ color: "inherit" }} />

        {mode === "slideshow" && (
          <>
            <label style={{ display: "block", marginTop: 12, marginBottom: 6, fontSize: 12, opacity: 0.6 }}>תמונות (אופציונלי)</label>
            <input type="file" accept="image/*" multiple onChange={e => setImageFiles(Array.from(e.target.files ?? []))} style={{ color: "inherit" }} />
            {imageFiles.length > 0 && <span style={{ fontSize: 11, opacity: 0.5 }}>{imageFiles.length} תמונות</span>}
            <div style={{ marginTop: 10 }}>
              <label style={{ fontSize: 12, opacity: 0.6 }}>משך לכל תמונה: {imageDuration} שניות</label>
              <input type="range" min={1} max={30} value={imageDuration} onChange={e => setImageDuration(Number(e.target.value))} style={{ width: "100%", marginTop: 4 }} />
            </div>
          </>
        )}

        <button className="btn-primary" style={{ marginTop: 14 }} disabled={loading || !audioFile}
          onClick={mode === "visualizer" ? buildVisualizer : buildSlideshow}>
          {loading ? <><Loader2 size={15} className="spin" /> מייצר וידאו...</> : <><Film size={15} /> צור וידאו</>}
        </button>
        {error && <p className="error-msg">{error}</p>}
      </div>

      {videoUrl && (
        <div className="form-card" style={{ marginTop: 16 }}>
          <strong>וידאו מוכן</strong>
          <video controls src={videoUrl} style={{ width: "100%", marginTop: 10, borderRadius: 8 }} />
          <a href={videoUrl} download="alpha-video.mp4" className="btn-secondary" style={{ display: "inline-flex", marginTop: 10 }}>הורד MP4</a>
        </div>
      )}
    </div>
  );
}
