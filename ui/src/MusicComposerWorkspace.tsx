import { useState } from "react";
import { Music2, Loader2 } from "lucide-react";

export default function MusicComposerWorkspace() {
  const [genre, setGenre] = useState("ambient");
  const [duration, setDuration] = useState(30);
  const [volume, setVolume] = useState(-20);
  const [fadeIn, setFadeIn] = useState(2);
  const [fadeOut, setFadeOut] = useState(3);
  const [audioUrl, setAudioUrl] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const compose = async () => {
    setLoading(true); setError(""); setAudioUrl(null);
    try {
      const r = await fetch("/v1/music/compose", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ duration_seconds: duration, genre, volume_db: volume, fade_in_s: fadeIn, fade_out_s: fadeOut }),
      });
      if (!r.ok) { const d = await r.json(); throw new Error(d?.detail?.message ?? "שגיאה"); }
      const blob = await r.blob();
      setAudioUrl(URL.createObjectURL(blob));
    } catch (e) {
      setError(e instanceof Error ? e.message : "שגיאה");
    } finally {
      setLoading(false);
    }
  };

  const genres = [
    { id: "ambient", label: "Ambient" },
    { id: "podcast", label: "פודקאסט" },
    { id: "drama", label: "דרמה" },
    { id: "news", label: "חדשות" },
    { id: "meditation", label: "מדיטציה" },
    { id: "advertisement", label: "פרסומת" },
  ];

  return (
    <div className="workspace-panel">
      <div className="section-heading"><div><div className="section-kicker">MUSIC COMPOSER</div><h2>יצירת מוזיקת רקע</h2></div></div>
      <p className="workspace-desc">יוצר מוזיקת רקע פרוצדורלית מ-FFmpeg — ללא API חיצוני.</p>

      <div className="form-card">
        <div className="genre-grid" style={{ display: "grid", gridTemplateColumns: "repeat(3, 1fr)", gap: 8, marginBottom: 16 }}>
          {genres.map(g => (
            <button key={g.id} className={`genre-btn ${genre === g.id ? "active" : ""}`}
              style={{ padding: "10px 8px", borderRadius: 8, border: "1px solid", borderColor: genre === g.id ? "#7b5ea7" : "rgba(255,255,255,0.1)", background: genre === g.id ? "#7b5ea722" : "transparent", color: "inherit", cursor: "pointer", fontSize: 13 }}
              onClick={() => setGenre(g.id)}>
              {g.label}
            </button>
          ))}
        </div>

        <div className="slider-row" style={{ marginBottom: 10 }}>
          <label>משך: {duration} שניות</label>
          <input type="range" min={5} max={300} value={duration} onChange={e => setDuration(Number(e.target.value))} style={{ width: "100%" }} />
        </div>
        <div className="slider-row" style={{ marginBottom: 10 }}>
          <label>עוצמה: {volume} dB</label>
          <input type="range" min={-40} max={0} value={volume} onChange={e => setVolume(Number(e.target.value))} style={{ width: "100%" }} />
        </div>
        <div className="form-row" style={{ gap: 12 }}>
          <div style={{ flex: 1 }}>
            <label style={{ display: "block", fontSize: 12, opacity: 0.6, marginBottom: 4 }}>Fade in (שניות)</label>
            <input className="text-input" type="number" min={0} max={10} value={fadeIn} onChange={e => setFadeIn(Number(e.target.value))} />
          </div>
          <div style={{ flex: 1 }}>
            <label style={{ display: "block", fontSize: 12, opacity: 0.6, marginBottom: 4 }}>Fade out (שניות)</label>
            <input className="text-input" type="number" min={0} max={10} value={fadeOut} onChange={e => setFadeOut(Number(e.target.value))} />
          </div>
        </div>

        <button className="btn-primary" style={{ marginTop: 14 }} onClick={compose} disabled={loading}>
          {loading ? <><Loader2 size={15} className="spin" /> מלחין...</> : <><Music2 size={15} /> לחן</>}
        </button>
        {error && <p className="error-msg">{error}</p>}
      </div>

      {audioUrl && (
        <div className="form-card" style={{ marginTop: 16 }}>
          <strong>מוזיקה מוכנה</strong>
          <audio controls src={audioUrl} style={{ width: "100%", marginTop: 10 }} />
          <a href={audioUrl} download="alpha-music.mp3" className="btn-secondary" style={{ display: "inline-flex", marginTop: 10 }}>הורד MP3</a>
        </div>
      )}
    </div>
  );
}
