import { useState } from "react";
import { Download, LoaderCircle, Play, Sparkles, Wand2 } from "lucide-react";

const GENRES = [
  { id: "drama", label: "דרמה" },
  { id: "comedy", label: "קומדיה" },
  { id: "horror", label: "מתח ואימה" },
  { id: "documentary", label: "דוקומנטרי" },
  { id: "kids", label: "ילדים" },
  { id: "romance", label: "רומנטיקה" },
];

export default function StoryDayWorkspace() {
  const [premise, setPremise] = useState("");
  const [genre, setGenre] = useState("drama");
  const [duration, setDuration] = useState(5);
  const [language, setLanguage] = useState("he");
  const [subtitles, setSubtitles] = useState<"none" | "srt" | "vtt">("none");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [audioUrl, setAudioUrl] = useState<string | null>(null);
  const [subtitleUrl, setSubtitleUrl] = useState<string | null>(null);
  const [title, setTitle] = useState("");

  const produce = async () => {
    if (!premise.trim()) return;
    setBusy(true); setError(""); setNotice("");
    setAudioUrl(null); setSubtitleUrl(null); setTitle("");
    try {
      const body: Record<string, unknown> = { premise, genre, duration_minutes: duration, language };
      if (subtitles !== "none") body.subtitle_format = subtitles;
      const response = await fetch("/v1/story/produce", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });
      if (!response.ok) {
        const payload = await response.json().catch(() => ({}));
        const msg = payload?.detail?.message ?? "ההפקה נכשלה";
        if (msg.includes("ffmpeg") || payload?.detail?.code === "ffmpeg_unavailable") {
          throw new Error("FFmpeg לא מותקן על השרת. נדרש להפקת STORY DAY.");
        }
        if (payload?.detail?.code === "openai_unavailable") {
          throw new Error("נדרש OPENAI_API_KEY להפקת STORY DAY.");
        }
        throw new Error(msg);
      }
      const blob = await response.blob();
      setAudioUrl(URL.createObjectURL(blob));
      const storyTitle = response.headers.get("X-Script-Title") ?? "סיפור";
      setTitle(storyTitle);
      const subB64 = response.headers.get("X-Subtitles-B64");
      const subFmt = response.headers.get("X-Subtitle-Format") ?? "srt";
      if (subB64) {
        const subBlob = new Blob([atob(subB64)], { type: "text/plain" });
        setSubtitleUrl(URL.createObjectURL(subBlob));
      }
      setNotice(`ההפקה הושלמה · ${storyTitle}`);
    } catch (e) {
      setError(e instanceof Error ? e.message : "שגיאה בהפקה");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="audio-workspace" dir="rtl">
      <div className="audio-engine-status">
        <div className="engine-status-icon"><Wand2 size={19} /></div>
        <div>
          <strong>STORY DAY — הפקה מלאה</strong>
          <span>רעיון → תסריט AI → קריינות → עיבוד → תוצר מוכן</span>
        </div>
        <span className="engine-pill ready">AI PRODUCTION</span>
      </div>

      <div className="audio-tool-card">
        <div className="audio-tool-heading">
          <div className="module-icon"><Sparkles size={19} /></div>
          <div>
            <span className="section-kicker">STORY DAY PIPELINE</span>
            <h2>הפקת סיפור אודיו</h2>
            <p>תן רעיון — ALPHA יכתוב תסריט, יקריין, ינקה ויחזיר קובץ אודיו מוכן.</p>
          </div>
        </div>

        <label className="audio-label">
          רעיון הסיפור
          <textarea
            value={premise}
            onChange={e => setPremise(e.target.value)}
            maxLength={600}
            rows={4}
            placeholder="לדוגמה: ילדה מגלה מנהרה סודית מתחת לביתה שמובילה לעולם שבו כל הספרים חיים"
          />
        </label>

        <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr 1fr", gap: 10, marginBottom: 14 }}>
          {GENRES.map(g => (
            <label key={g.id} style={{
              display: "flex", alignItems: "center", gap: 8, padding: "8px 12px",
              background: genre === g.id ? "rgba(16,185,129,.12)" : "var(--panel2)",
              border: `1px solid ${genre === g.id ? "rgba(16,185,129,.5)" : "var(--border)"}`,
              borderRadius: 8, cursor: "pointer", fontSize: 13, transition: "all .15s"
            }}>
              <input type="radio" name="genre" value={g.id} checked={genre === g.id}
                onChange={() => setGenre(g.id)} />
              {g.label}
            </label>
          ))}
        </div>

        <div style={{ display: "flex", gap: 12, flexWrap: "wrap" }}>
          <label className="audio-label voice-label" style={{ flex: 1, minWidth: 150 }}>
            אורך משוער
            <select value={duration} onChange={e => setDuration(Number(e.target.value))}>
              <option value={2}>2 דקות</option>
              <option value={5}>5 דקות</option>
              <option value={10}>10 דקות</option>
              <option value={15}>15 דקות</option>
            </select>
          </label>
          <label className="audio-label voice-label" style={{ flex: 1, minWidth: 150 }}>
            שפה
            <select value={language} onChange={e => setLanguage(e.target.value)}>
              <option value="he">עברית</option>
              <option value="en">אנגלית</option>
            </select>
          </label>
          <label className="audio-label voice-label" style={{ flex: 1, minWidth: 150 }}>
            כתוביות
            <select value={subtitles} onChange={e => setSubtitles(e.target.value as typeof subtitles)}>
              <option value="none">ללא</option>
              <option value="srt">SRT</option>
              <option value="vtt">WebVTT</option>
            </select>
          </label>
        </div>

        <div className="audio-form-footer">
          <button
            className="ops-primary"
            type="button"
            disabled={busy || !premise.trim()}
            onClick={() => void produce()}
          >
            {busy ? <LoaderCircle className="spin" size={16} /> : <Wand2 size={16} />}
            {busy ? "מפיק סיפור..." : "הפק סיפור"}
          </button>
          {busy && <span style={{ fontSize: 12, opacity: 0.5 }}>תהליך ההפקה עשוי לקחת כמה דקות...</span>}
        </div>

        {audioUrl && (
          <div className="audio-result">
            <div className="audio-result-head">
              <Play size={16} />
              <strong>{title || "סיפור אודיו"}</strong>
              <a href={audioUrl} download={`${title || "story"}.mp3`}>
                <Download size={15} /> הורדה
              </a>
              {subtitleUrl && (
                <a href={subtitleUrl} download={`${title || "story"}.${subtitles}`}>
                  <Download size={15} /> כתוביות
                </a>
              )}
            </div>
            <audio controls src={audioUrl} />
          </div>
        )}
      </div>

      {error && <div className="ops-alert error" role="alert">{error}</div>}
      {notice && <div className="ops-alert success" role="status">{notice}</div>}
    </div>
  );
}
