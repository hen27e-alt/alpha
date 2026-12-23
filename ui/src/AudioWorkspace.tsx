import { useEffect, useState } from "react";
import type { FormEvent } from "react";
import { FileAudio, LoaderCircle, Mic2, Play, Sparkles, Upload, Volume2, Download, Archive, Trash2, Users2, Captions } from "lucide-react";
import WaveformPlayer from "./WaveformPlayer";

type Props = { workspace: "voice" | "transcription" };
type Capability = { available: boolean; provider?: string; model?: string; status?: string };
type Asset = { id: string; filename: string; content_type?: string; size_bytes: number; created_at: string };

export default function AudioWorkspace({ workspace }: Props) {
  const [capability, setCapability] = useState<Capability | null>(null);
  const [text, setText] = useState("");
  const [voice, setVoice] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [language, setLanguage] = useState("he");
  const [transcript, setTranscript] = useState("");
  const [audioUrl, setAudioUrl] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [assets, setAssets] = useState<Asset[]>([]);
  const [assetBusy, setAssetBusy] = useState(false);
  const [diarize, setDiarize] = useState(false);
  const [subtitleFormat, setSubtitleFormat] = useState<"srt" | "vtt" | "json" | "none">("none");
  const [subtitleUrl, setSubtitleUrl] = useState<string | null>(null);
  const [audioBlob, setAudioBlob] = useState<Blob | null>(null);
  const [transcriptSegments, setTranscriptSegments] = useState<Array<{ start: number; end: number; text: string; speaker?: string }>>([]);
  const [speakers, setSpeakers] = useState<string[]>([]);

  const isVoice = workspace === "voice";

  const loadAssets = async () => {
    try {
      const response = await fetch("/v1/assets");
      if (response.ok) setAssets(await response.json());
    } catch { /* API errors are shown when the user attempts an operation. */ }
  };

  useEffect(() => { void loadAssets(); }, []);

  const saveAsset = async () => {
    if (!file) return;
    setAssetBusy(true); setError(""); setNotice("");
    try {
      const form = new FormData();
      form.append("file", file);
      const response = await fetch("/v1/assets", { method: "POST", body: form });
      const payload = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(payload?.detail?.message ?? "שמירת הקובץ נכשלה");
      setNotice("הקובץ נשמר בספריית המדיה");
      await loadAssets();
    } catch (e) { setError(e instanceof Error ? e.message : "שגיאה בשמירת הקובץ"); }
    finally { setAssetBusy(false); }
  };

  const removeAsset = async (id: string) => {
    setAssetBusy(true); setError("");
    try {
      const response = await fetch(`/v1/assets/${id}`, { method: "DELETE" });
      if (!response.ok) throw new Error("מחיקת הקובץ נכשלה");
      await loadAssets(); setNotice("הקובץ הוסר מספריית המדיה");
    } catch (e) { setError(e instanceof Error ? e.message : "שגיאה במחיקה"); }
    finally { setAssetBusy(false); }
  };
  useEffect(() => {
    let alive = true;
    fetch("/v1/capabilities")
      .then(response => { if (!response.ok) throw new Error("capabilities"); return response.json(); })
      .then(data => { if (alive) setCapability(data.capabilities?.[isVoice ? "audio.speech" : "audio.transcription"] ?? null); })
      .catch(() => { if (alive) setCapability(null); });
    return () => { alive = false; };
  }, [isVoice]);

  useEffect(() => () => { if (audioUrl) URL.revokeObjectURL(audioUrl); }, [audioUrl]);

  const generate = async (event: FormEvent) => {
    event.preventDefault();
    setBusy(true); setError(""); setNotice("");
    try {
      const response = await fetch("/v1/audio/speech", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text, ...(voice.trim() ? { voice: voice.trim() } : {}) })
      });
      if (!response.ok) {
        const payload = await response.json().catch(() => ({}));
        throw new Error(payload?.detail?.message ?? "יצירת הקריינות נכשלה");
      }
      const blob = await response.blob();
      setAudioBlob(blob);
      setAudioUrl(URL.createObjectURL(blob));
      setNotice("הקריינות נוצרה בהצלחה");
    } catch (e) { setError(e instanceof Error ? e.message : "שגיאה ביצירת הקריינות"); }
    finally { setBusy(false); }
  };

  const copyTranscript = async () => {
    try {
      await navigator.clipboard.writeText(transcript);
      setNotice("התמלול הועתק ללוח");
    } catch {
      setError("לא ניתן להעתיק אוטומטית. סמן את הטקסט והעתק אותו ידנית.");
    }
  };

  const transcribe = async (event: React.FormEvent) => {
    event.preventDefault();
    if (!file) return;
    setBusy(true); setError(""); setNotice(""); setTranscript("");
    try {
      const form = new FormData();
      form.append("file", file);
      if (language !== "auto") form.append("language", language);
      const response = await fetch("/v1/audio/transcriptions", { method: "POST", body: form });
      const payload = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(payload?.detail?.message ?? "התמלול נכשל");
      const text = payload.text ?? "";
      setTranscript(text);
      setTranscriptSegments(payload.segments ?? []);
      setNotice(`התמלול הושלם · ${payload.provider ?? payload.model ?? "ALPHA"}`);

      if (diarize && file) {
        try {
          const dForm = new FormData();
          dForm.append("file", file);
          if (language !== "auto") dForm.append("language", language);
          const dRes = await fetch("/v1/audio/diarize", { method: "POST", body: dForm });
          if (dRes.ok) {
            const dData = await dRes.json();
            const spkrs: string[] = [...new Set((dData.segments ?? []).map((s: { speaker?: string }) => s.speaker).filter(Boolean))] as string[];
            setSpeakers(spkrs);
            setTranscriptSegments(dData.segments ?? []);
            if (spkrs.length > 0) {
              const lines = (dData.segments ?? []).map((s: { speaker?: string; text: string }) =>
                s.speaker ? `${s.speaker}: ${s.text}` : s.text
              );
              setTranscript(lines.join("\n"));
            }
          }
        } catch { /* diarization is optional — ignore errors */ }
      }

      if (subtitleFormat !== "none" && file) {
        try {
          const sForm = new FormData();
          sForm.append("file", file);
          sForm.append("format", subtitleFormat);
          if (language !== "auto") sForm.append("language", language);
          const sRes = await fetch("/v1/audio/subtitles", { method: "POST", body: sForm });
          if (sRes.ok) {
            const blob = await sRes.blob();
            setSubtitleUrl(URL.createObjectURL(blob));
          }
        } catch { /* subtitles are optional — ignore errors */ }
      }
    } catch (e) { setError(e instanceof Error ? e.message : "שגיאה בתמלול"); }
    finally { setBusy(false); }
  };

  return <div className="audio-workspace" dir="rtl">
    <div className="audio-engine-status">
      <div className="engine-status-icon">{isVoice ? <Volume2 size={19}/> : <FileAudio size={19}/>}</div>
      <div><strong>{capability?.available ? "המנוע זמין" : "המנוע עדיין לא מוגדר"}</strong><span>{capability?.provider ?? "לא ניתן לקרוא את מצב המנוע"}{capability?.model ? ` · ${capability.model}` : ""}</span></div>
      <span className={capability?.available ? "engine-pill ready" : "engine-pill"}>{capability?.available ? "READY" : "SETUP REQUIRED"}</span>
    </div>

    {isVoice ? <form className="audio-tool-card" onSubmit={generate}>
      <div className="audio-tool-heading"><div className="module-icon"><Mic2 size={19}/></div><div><span className="section-kicker">TEXT TO SPEECH</span><h2>יצירת קריינות</h2><p>הקלד טקסט בעברית או בשפה נתמכת והפק קובץ שמע.</p></div></div>
      <label className="audio-label">טקסט לקריינות<textarea value={text} onChange={event => setText(event.target.value)} maxLength={4000} required placeholder="כתוב כאן את הטקסט שברצונך להקריא..." /></label>
      <div className="audio-form-footer">{capability?.provider === "openai" && <label className="audio-label voice-label">מזהה קול (אופציונלי)<input value={voice} onChange={event => setVoice(event.target.value)} placeholder="השאר ריק לקול ברירת המחדל" /></label>}<span className="char-count">{text.length}/4000</span><button className="ops-primary" type="submit" disabled={busy || !text.trim() || !capability?.available}>{busy ? <LoaderCircle className="spin" size={16}/> : <Sparkles size={16}/>} הפק קריינות</button></div>
      {audioUrl && <div className="audio-result"><div className="audio-result-head"><Play size={16}/><strong>תוצר הקריינות</strong><a href={audioUrl} download={capability?.provider === "piper" ? "alpha-hebrew.wav" : "alpha-voice.mp3"}><Download size={15}/> הורדה</a></div><WaveformPlayer audioBlob={audioBlob} /></div>}
    </form> : <form className="audio-tool-card" onSubmit={transcribe}>
      <div className="audio-tool-heading"><div className="module-icon"><FileAudio size={19}/></div><div><span className="section-kicker">SPEECH TO TEXT</span><h2>תמלול הקלטה</h2><p>העלה קובץ אודיו וקבל תמלול טקסטואלי.</p></div></div>
      <label className="upload-zone"><Upload size={23}/><strong>{file ? file.name : "בחר קובץ אודיו מהמחשב"}</strong><span>{file ? `${(file.size / (1024 * 1024)).toFixed(1)} MB` : "MP3, WAV, M4A ועוד · בהתאם למגבלת ההעלאה בשרת"}</span><input type="file" accept="audio/*" onChange={event => { setFile(event.target.files?.[0] ?? null); setTranscript(""); setError(""); setNotice(""); }}/></label>
      <div className="audio-form-footer"><label className="audio-label voice-label">שפת התמלול<select value={language} onChange={event => setLanguage(event.target.value)}><option value="he">עברית</option><option value="en">אנגלית</option><option value="auto">זיהוי אוטומטי</option></select></label><div className="ops-actions"><button className="ops-secondary" type="button" onClick={() => void saveAsset()} disabled={assetBusy || !file}><Archive size={15}/> שמירה בספרייה</button><button className="ops-primary" type="submit" disabled={busy || !file || !capability?.available}>{busy ? <LoaderCircle className="spin" size={16}/> : <Sparkles size={16}/>} התחל תמלול</button></div></div>
      <div style={{ display: "flex", gap: 12, flexWrap: "wrap", paddingTop: 8 }}>
        <label className="ops-checkbox-row" style={{ flex: 1, minWidth: 220 }}>
          <input type="checkbox" checked={diarize} onChange={e => setDiarize(e.target.checked)} />
          <div><strong style={{ display: "flex", alignItems: "center", gap: 6 }}><Users2 size={14}/> זיהוי דוברים</strong><span style={{ fontSize: 11, opacity: 0.6 }}>מסמן מי אמר מה בתמלול</span></div>
        </label>
        <label className="audio-label voice-label" style={{ flex: 1, minWidth: 200 }}>
          <span style={{ display: "flex", alignItems: "center", gap: 6 }}><Captions size={14}/> כתוביות</span>
          <select value={subtitleFormat} onChange={e => setSubtitleFormat(e.target.value as typeof subtitleFormat)}>
            <option value="none">ללא כתוביות</option>
            <option value="srt">SRT (Premiere, DaVinci)</option>
            <option value="vtt">WebVTT (ווב, YouTube)</option>
            <option value="json">JSON (פיתוח)</option>
          </select>
        </label>
      </div>
      {file && transcript && transcriptSegments.length > 0 && (
        <WaveformPlayer audioUrl={URL.createObjectURL(file)} segments={transcriptSegments} />
      )}
      {transcript && <div className="transcript-result"><div className="audio-result-head"><strong>תמלול שהתקבל</strong>{speakers.length > 0 && <span style={{ fontSize: 11, opacity: 0.6 }}>{speakers.length} דוברים זוהו</span>}<button type="button" onClick={() => void copyTranscript()}>העתקת טקסט</button></div><textarea readOnly value={transcript}/></div>}
      {subtitleUrl && subtitleFormat !== "none" && <div className="audio-result" style={{ marginTop: 8 }}><div className="audio-result-head"><Captions size={15}/><strong>קובץ כתוביות ({subtitleFormat.toUpperCase()})</strong><a href={subtitleUrl} download={`subtitles.${subtitleFormat}`}><Download size={15}/> הורדה</a></div></div>}
    </form>}
    {workspace === "transcription" && <section className="audio-tool-card asset-library"><div className="audio-tool-heading"><div className="module-icon"><Archive size={19}/></div><div><span className="section-kicker">MEDIA LIBRARY</span><h2>ספריית חומרי הגלם</h2><p>קבצי אודיו ווידאו שנשמרו מקומית ב־ALPHA.</p></div></div>{assets.length === 0 ? <div className="ops-empty">הספרייה עדיין ריקה. בחר קובץ ושמור אותו כאן.</div> : <div className="asset-list">{assets.map(asset => <div className="asset-row" key={asset.id}><div><strong>{asset.filename}</strong><span>{(asset.size_bytes / (1024 * 1024)).toFixed(1)} MB · {new Date(asset.created_at).toLocaleString("he-IL")}</span></div><div className="ops-row-actions"><a className="ops-icon-btn" href={`/v1/assets/${asset.id}/download`} download aria-label="הורדה"><Download size={15}/></a><button className="ops-icon-btn danger" type="button" disabled={assetBusy} onClick={() => void removeAsset(asset.id)} aria-label="מחיקה"><Trash2 size={15}/></button></div></div>)}</div>}</section>}\n    {error && <div className="ops-alert error" role="alert">{error}</div>}
    {notice && <div className="ops-alert success" role="status">{notice}</div>}
    {!capability?.available && <p className="audio-hint">כדי להפעיל את הכלי, יש להגדיר ספק מתאים ב־.env ולהפעיל מחדש את שרת ALPHA. מצב המנוע מוצג כאן מתוך ה־API, לא מתוך נתוני דמה.</p>}
  </div>;
}
