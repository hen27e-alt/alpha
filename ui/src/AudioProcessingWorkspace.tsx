import { useState } from "react";
import { AudioWaveform, Download, LoaderCircle, Sparkles, Upload, Volume2, Waves, Zap } from "lucide-react";

type ProcessResult = { url: string; filename: string };

export default function AudioProcessingWorkspace() {
  const [file, setFile] = useState<File | null>(null);
  const [normalize, setNormalize] = useState(true);
  const [removeNoise, setRemoveNoise] = useState(false);
  const [removeSilence, setRemoveSilence] = useState(false);
  const [targetLufs, setTargetLufs] = useState(-16);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [result, setResult] = useState<ProcessResult | null>(null);

  const process = async () => {
    if (!file) return;
    setBusy(true); setError(""); setNotice(""); setResult(null);
    try {
      const form = new FormData();
      form.append("file", file);
      form.append("normalize", String(normalize));
      form.append("remove_noise", String(removeNoise));
      form.append("remove_silence_gaps", String(removeSilence));
      form.append("target_lufs", String(targetLufs));
      const response = await fetch("/v1/audio/process", { method: "POST", body: form });
      if (!response.ok) {
        const payload = await response.json().catch(() => ({}));
        const msg = payload?.detail?.message ?? payload?.detail?.code ?? "עיבוד האודיו נכשל";
        if (msg.includes("ffmpeg_unavailable") || msg.includes("FFmpeg")) {
          throw new Error("FFmpeg לא מותקן על השרת. להתקנה: winget install Gyan.FFmpeg (Windows) או apt install ffmpeg (Linux).");
        }
        throw new Error(msg);
      }
      const blob = await response.blob();
      const url = URL.createObjectURL(blob);
      const ext = file.name.split(".").pop() ?? "mp3";
      setResult({ url, filename: `${file.name.replace(/\.[^.]+$/, "")}_processed.mp3` });
      setNotice("העיבוד הושלם בהצלחה");
    } catch (e) {
      setError(e instanceof Error ? e.message : "שגיאה בעיבוד האודיו");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="audio-workspace" dir="rtl">
      <div className="audio-engine-status">
        <div className="engine-status-icon"><Waves size={19} /></div>
        <div>
          <strong>מעבדת עיבוד אודיו</strong>
          <span>FFmpeg · ניקוי, נרמול, הסרת שקטים והמרת פורמט</span>
        </div>
        <span className="engine-pill ready">ACTIVE</span>
      </div>

      <div className="audio-tool-card">
        <div className="audio-tool-heading">
          <div className="module-icon"><AudioWaveform size={19} /></div>
          <div>
            <span className="section-kicker">AUDIO PROCESSING</span>
            <h2>עיבוד קובץ אודיו</h2>
            <p>הפעל מספר פעולות עיבוד בתהליך אחד. התוצאה מוחזרת כקובץ MP3.</p>
          </div>
        </div>

        <label className="upload-zone">
          <Upload size={23} />
          <strong>{file ? file.name : "בחר קובץ אודיו או וידאו"}</strong>
          <span>{file ? `${(file.size / (1024 * 1024)).toFixed(1)} MB` : "MP3, WAV, MP4, M4A ועוד"}</span>
          <input type="file" accept="audio/*,video/*" onChange={e => {
            setFile(e.target.files?.[0] ?? null);
            setError(""); setNotice(""); setResult(null);
          }} />
        </label>

        <div className="processing-options" style={{ display: "flex", flexDirection: "column", gap: 12, margin: "16px 0" }}>
          <label className="ops-checkbox-row">
            <input type="checkbox" checked={normalize} onChange={e => setNormalize(e.target.checked)} />
            <div>
              <strong>נרמול עוצמה (Loudness Normalization)</strong>
              <span>מכוון את עוצמת הקובץ לתקן שידורי. מומלץ תמיד.</span>
            </div>
            {normalize && (
              <div style={{ display: "flex", alignItems: "center", gap: 8, marginRight: "auto" }}>
                <span style={{ fontSize: 12, opacity: 0.6 }}>יעד:</span>
                <select
                  value={targetLufs}
                  onChange={e => setTargetLufs(Number(e.target.value))}
                  style={{ background: "var(--panel2)", border: "1px solid var(--border)", color: "var(--fg)", borderRadius: 6, padding: "2px 6px", fontSize: 12 }}
                >
                  <option value={-14}>-14 LUFS (Spotify/YouTube)</option>
                  <option value={-16}>-16 LUFS (Podcast)</option>
                  <option value={-23}>-23 LUFS (TV/EBU R128)</option>
                </select>
              </div>
            )}
          </label>

          <label className="ops-checkbox-row">
            <input type="checkbox" checked={removeNoise} onChange={e => setRemoveNoise(e.target.checked)} />
            <div>
              <strong>ניקוי רעשי רקע (Noise Reduction)</strong>
              <span>מסנן המולה, זמזום ורעשים סטטיים. טוב להקלטות שדה.</span>
            </div>
          </label>

          <label className="ops-checkbox-row">
            <input type="checkbox" checked={removeSilence} onChange={e => setRemoveSilence(e.target.checked)} />
            <div>
              <strong>הסרת שקטים ארוכים (Silence Removal)</strong>
              <span>מקצר הפסקות שקטות. מומלץ לפודקאסטים ופגישות.</span>
            </div>
          </label>
        </div>

        <div className="audio-form-footer">
          <button
            className="ops-primary"
            type="button"
            disabled={busy || !file || (!normalize && !removeNoise && !removeSilence)}
            onClick={() => void process()}
          >
            {busy ? <LoaderCircle className="spin" size={16} /> : <Zap size={16} />}
            {busy ? "מעבד..." : "התחל עיבוד"}
          </button>
        </div>

        {result && (
          <div className="audio-result">
            <div className="audio-result-head">
              <Volume2 size={16} />
              <strong>תוצר מעובד</strong>
              <a href={result.url} download={result.filename}>
                <Download size={15} /> הורדה
              </a>
            </div>
            <audio controls src={result.url} />
          </div>
        )}
      </div>

      {error && <div className="ops-alert error" role="alert">{error}</div>}
      {notice && <div className="ops-alert success" role="status">{notice}</div>}
    </div>
  );
}
