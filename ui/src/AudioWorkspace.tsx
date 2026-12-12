import { useEffect, useState } from "react";
import type { FormEvent } from "react";
import { FileAudio, LoaderCircle, Mic2, Play, Sparkles, Upload, Volume2, Download } from "lucide-react";

type Props = { workspace: "voice" | "transcription" };
type Capability = { available: boolean; provider?: string; model?: string; status?: string };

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

  const isVoice = workspace === "voice";
  useEffect(() => {
    let alive = true;
    fetch("/api/v1/capabilities")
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
      const response = await fetch("/api/v1/audio/speech", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text, ...(voice.trim() ? { voice: voice.trim() } : {}) })
      });
      if (!response.ok) {
        const payload = await response.json().catch(() => ({}));
        throw new Error(payload?.detail?.message ?? "יצירת הקריינות נכשלה");
      }
      const blob = await response.blob();
      setAudioUrl(URL.createObjectURL(blob));
      setNotice("הקריינות נוצרה בהצלחה");
    } catch (e) { setError(e instanceof Error ? e.message : "שגיאה ביצירת הקריינות"); }
    finally { setBusy(false); }
  };

  const transcribe = async (event: React.FormEvent) => {
    event.preventDefault();
    if (!file) return;
    setBusy(true); setError(""); setNotice(""); setTranscript("");
    try {
      const form = new FormData();
      form.append("file", file);
      if (language !== "auto") form.append("language", language);
      const response = await fetch("/api/v1/audio/transcriptions", { method: "POST", body: form });
      const payload = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(payload?.detail?.message ?? "התמלול נכשל");
      setTranscript(payload.text ?? "");
      setNotice(`התמלול הושלם · ${payload.provider ?? payload.model ?? "ALPHA"}`);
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
      {audioUrl && <div className="audio-result"><div className="audio-result-head"><Play size={16}/><strong>תוצר הקריינות</strong><a href={audioUrl} download={capability?.provider === "piper" ? "alpha-hebrew.wav" : "alpha-voice.mp3"}><Download size={15}/> הורדה</a></div><audio controls src={audioUrl}/></div>}
    </form> : <form className="audio-tool-card" onSubmit={transcribe}>
      <div className="audio-tool-heading"><div className="module-icon"><FileAudio size={19}/></div><div><span className="section-kicker">SPEECH TO TEXT</span><h2>תמלול הקלטה</h2><p>העלה קובץ אודיו וקבל תמלול טקסטואלי.</p></div></div>
      <label className="upload-zone"><Upload size={23}/><strong>{file ? file.name : "בחר קובץ אודיו מהמחשב"}</strong><span>{file ? `${(file.size / (1024 * 1024)).toFixed(1)} MB` : "MP3, WAV, M4A ועוד · עד 100MB"}</span><input type="file" accept="audio/*" onChange={event => setFile(event.target.files?.[0] ?? null)}/></label>
      <div className="audio-form-footer"><label className="audio-label voice-label">שפת התמלול<select value={language} onChange={event => setLanguage(event.target.value)}><option value="he">עברית</option><option value="en">אנגלית</option><option value="auto">זיהוי אוטומטי</option></select></label><button className="ops-primary" type="submit" disabled={busy || !file || !capability?.available}>{busy ? <LoaderCircle className="spin" size={16}/> : <Sparkles size={16}/>} התחל תמלול</button></div>
      {transcript && <div className="transcript-result"><div className="audio-result-head"><strong>תמלול שהתקבל</strong><button type="button" onClick={() => void navigator.clipboard.writeText(transcript)}>העתקת טקסט</button></div><textarea readOnly value={transcript}/></div>}
    </form>}
    {error && <div className="ops-alert error" role="alert">{error}</div>}
    {notice && <div className="ops-alert success" role="status">{notice}</div>}
    {!capability?.available && <p className="audio-hint">כדי להפעיל את הכלי, יש להגדיר ספק מתאים ב־.env ולהפעיל מחדש את שרת ALPHA. מצב המנוע מוצג כאן מתוך ה־API, לא מתוך נתוני דמה.</p>}
  </div>;
}
