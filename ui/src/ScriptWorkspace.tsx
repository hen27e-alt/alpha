import { useState } from "react";
import { BookOpen, Copy, Download, LoaderCircle, Sparkles } from "lucide-react";

type ScriptType = "voiceover" | "podcast" | "radio" | "story" | "advertisement";

const SCRIPT_TYPES: { id: ScriptType; label: string; desc: string }[] = [
  { id: "voiceover", label: "קריינות", desc: "טקסט מוכן לקריאה מול מיקרופון" },
  { id: "podcast", label: "פודקאסט", desc: "שיחה עם מנחים ואורחים" },
  { id: "radio", label: "תוכנית רדיו", desc: "פורמט שידור עם גרפים ופינות" },
  { id: "story", label: "סיפור", desc: "נרטיב עם דמויות ועלילה" },
  { id: "advertisement", label: "פרסומת", desc: "מסר שיווקי קצר ואפקטיבי" },
];

type ScriptLine = { speaker?: string; text: string; direction?: string };
type Script = { title: string; type: ScriptType; duration_minutes: number; lines: ScriptLine[] };

export default function ScriptWorkspace() {
  const [scriptType, setScriptType] = useState<ScriptType>("voiceover");
  const [topic, setTopic] = useState("");
  const [duration, setDuration] = useState(3);
  const [language, setLanguage] = useState("he");
  const [hosts, setHosts] = useState("מנחה א, מנחה ב");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [script, setScript] = useState<Script | null>(null);

  const generate = async () => {
    if (!topic.trim()) return;
    setBusy(true); setError(""); setNotice(""); setScript(null);
    try {
      const body: Record<string, unknown> = { type: scriptType, topic, duration_minutes: duration, language };
      if (["podcast", "radio"].includes(scriptType)) {
        body.hosts = hosts.split(",").map(h => h.trim()).filter(Boolean);
      }
      const response = await fetch("/v1/scripts/generate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });
      const payload = await response.json().catch(() => ({}));
      if (!response.ok) {
        const msg = payload?.detail?.message ?? payload?.detail?.code ?? "יצירת התסריט נכשלה";
        if (msg.includes("script_engine_unavailable") || msg.includes("OPENAI_API_KEY")) {
          throw new Error("מנוע התסריטים דורש OPENAI_API_KEY. הגדר אותו ב-.env והפעל מחדש את ALPHA.");
        }
        throw new Error(msg);
      }
      setScript(payload.script ?? payload);
      setNotice("התסריט נוצר בהצלחה");
    } catch (e) {
      setError(e instanceof Error ? e.message : "שגיאה ביצירת התסריט");
    } finally {
      setBusy(false);
    }
  };

  const scriptToText = (s: Script) =>
    s.lines.map(l => {
      const prefix = l.speaker ? `${l.speaker}: ` : "";
      const dir = l.direction ? ` [${l.direction}]` : "";
      return `${prefix}${l.text}${dir}`;
    }).join("\n\n");

  const copyScript = async () => {
    if (!script) return;
    try {
      await navigator.clipboard.writeText(scriptToText(script));
      setNotice("התסריט הועתק ללוח");
    } catch {
      setError("לא ניתן להעתיק אוטומטית. סמן את הטקסט והעתק ידנית.");
    }
  };

  const downloadScript = () => {
    if (!script) return;
    const blob = new Blob([scriptToText(script)], { type: "text/plain;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url; a.download = `${script.title ?? "script"}.txt`; a.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  };

  const needsHosts = ["podcast", "radio"].includes(scriptType);

  return (
    <div className="audio-workspace" dir="rtl">
      <div className="audio-engine-status">
        <div className="engine-status-icon"><BookOpen size={19} /></div>
        <div>
          <strong>מנוע כתיבת תסריטים</strong>
          <span>OpenAI gpt-4o-mini · קריינות, פודקאסט, רדיו, סיפור, פרסומת</span>
        </div>
        <span className="engine-pill ready">AI WRITER</span>
      </div>

      <div className="audio-tool-card">
        <div className="audio-tool-heading">
          <div className="module-icon"><Sparkles size={19} /></div>
          <div>
            <span className="section-kicker">SCRIPT GENERATION</span>
            <h2>יצירת תסריט</h2>
            <p>הגדר נושא, סוג ואורך — המנוע יכתוב תסריט מוכן להפקה.</p>
          </div>
        </div>

        <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 10, marginBottom: 14 }}>
          {SCRIPT_TYPES.map(st => (
            <label key={st.id} style={{
              display: "flex", alignItems: "flex-start", gap: 10, padding: "10px 12px",
              background: scriptType === st.id ? "rgba(16,185,129,.12)" : "var(--panel2)",
              border: `1px solid ${scriptType === st.id ? "rgba(16,185,129,.5)" : "var(--border)"}`,
              borderRadius: 10, cursor: "pointer", transition: "all .15s"
            }}>
              <input type="radio" name="script_type" value={st.id} checked={scriptType === st.id}
                onChange={() => setScriptType(st.id)} style={{ marginTop: 2 }} />
              <div>
                <strong style={{ fontSize: 13 }}>{st.label}</strong>
                <div style={{ fontSize: 11, opacity: 0.6 }}>{st.desc}</div>
              </div>
            </label>
          ))}
        </div>

        <label className="audio-label">
          נושא התסריט
          <textarea
            value={topic}
            onChange={e => setTopic(e.target.value)}
            maxLength={500}
            rows={3}
            placeholder={
              scriptType === "voiceover" ? "לדוגמה: הסבר על מהי בינה מלאכותית לילדים" :
              scriptType === "podcast" ? "לדוגמה: פרק על עתיד עבודת הידע בעידן ה-AI" :
              scriptType === "radio" ? "לדוגמה: תוכנית בוקר: חדשות, מוזיקה ופינת בריאות" :
              scriptType === "story" ? "לדוגמה: סיפור על ילדה שמגלה ספרייה קסומה" :
              "לדוגמה: פרסומת לאפליקציה חדשה לניהול משימות"
            }
          />
        </label>

        <div style={{ display: "flex", gap: 12, flexWrap: "wrap" }}>
          <label className="audio-label voice-label" style={{ flex: 1, minWidth: 160 }}>
            אורך משוער
            <select value={duration} onChange={e => setDuration(Number(e.target.value))}>
              <option value={1}>1 דקה</option>
              <option value={2}>2 דקות</option>
              <option value={3}>3 דקות</option>
              <option value={5}>5 דקות</option>
              <option value={10}>10 דקות</option>
              <option value={20}>20 דקות</option>
              <option value={30}>30 דקות</option>
            </select>
          </label>

          <label className="audio-label voice-label" style={{ flex: 1, minWidth: 160 }}>
            שפה
            <select value={language} onChange={e => setLanguage(e.target.value)}>
              <option value="he">עברית</option>
              <option value="en">אנגלית</option>
            </select>
          </label>
        </div>

        {needsHosts && (
          <label className="audio-label">
            שמות המנחים (מופרדים בפסיק)
            <input
              value={hosts}
              onChange={e => setHosts(e.target.value)}
              placeholder="לדוגמה: יובל, שרה, ד״ר כהן"
            />
          </label>
        )}

        <div className="audio-form-footer">
          <button
            className="ops-primary"
            type="button"
            disabled={busy || !topic.trim()}
            onClick={() => void generate()}
          >
            {busy ? <LoaderCircle className="spin" size={16} /> : <Sparkles size={16} />}
            {busy ? "כותב תסריט..." : "צור תסריט"}
          </button>
        </div>
      </div>

      {script && (
        <div className="audio-tool-card">
          <div className="audio-result-head">
            <strong>{script.title}</strong>
            <span style={{ fontSize: 11, opacity: 0.6, margin: "0 auto 0 0" }}>
              {script.duration_minutes} דקות · {script.lines.length} שורות
            </span>
            <button type="button" onClick={() => void copyScript()}>
              <Copy size={14} /> העתק
            </button>
            <button type="button" onClick={downloadScript}>
              <Download size={14} /> הורד TXT
            </button>
          </div>
          <div style={{ display: "flex", flexDirection: "column", gap: 12, marginTop: 12 }}>
            {script.lines.map((line, i) => (
              <div key={i} style={{
                padding: "10px 14px",
                background: "var(--panel2)",
                borderRadius: 8,
                borderRight: line.speaker ? "3px solid rgba(16,185,129,.5)" : "3px solid var(--border)"
              }}>
                {line.speaker && (
                  <div style={{ fontSize: 11, fontWeight: 600, color: "rgba(16,185,129,.9)", marginBottom: 4 }}>
                    {line.speaker}
                  </div>
                )}
                <div style={{ fontSize: 14, lineHeight: 1.7 }}>{line.text}</div>
                {line.direction && (
                  <div style={{ fontSize: 11, opacity: 0.5, marginTop: 4, fontStyle: "italic" }}>
                    [{line.direction}]
                  </div>
                )}
              </div>
            ))}
          </div>
        </div>
      )}

      {error && <div className="ops-alert error" role="alert">{error}</div>}
      {notice && <div className="ops-alert success" role="status">{notice}</div>}
    </div>
  );
}
