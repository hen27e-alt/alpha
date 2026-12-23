import { useState } from "react";
import { Sparkles, Loader2 } from "lucide-react";

interface ProductionPlan {
  title: string;
  format: string;
  language: string;
  duration: number;
  synopsis: string;
  target_audience: string;
  tone: string;
  segments: Array<{ title: string; duration_min: number; description: string; voice_note?: string }>;
  voice_cast: Array<{ role: string; gender: string; language: string; note: string }>;
  music_direction: string;
  production_steps: string[];
  resources: string[];
  cost_tier: string;
  notes: string;
}

export default function AIDirectorWorkspace() {
  const [idea, setIdea] = useState("");
  const [format, setFormat] = useState("podcast");
  const [language, setLanguage] = useState("he");
  const [duration, setDuration] = useState(10);
  const [plan, setPlan] = useState<ProductionPlan | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const generate = async () => {
    if (!idea.trim()) return;
    setLoading(true); setError(""); setPlan(null);
    try {
      const r = await fetch("/v1/director/plan", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ idea, format_hint: format, language, duration_minutes: duration }),
      });
      if (!r.ok) { const d = await r.json(); throw new Error(d?.detail?.message ?? "שגיאה"); }
      setPlan(await r.json());
    } catch (e) {
      setError(e instanceof Error ? e.message : "שגיאה");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="workspace-panel">
      <div className="section-heading"><div><div className="section-kicker">AI DIRECTOR</div><h2>מנהל ההפקה</h2></div></div>
      <p className="workspace-desc">תאר רעיון — ה-AI יבנה תוכנית הפקה מלאה.</p>

      <div className="form-card">
        <textarea className="text-input" style={{ minHeight: 100 }} placeholder="תאר את הרעיון שלך... (פודקאסט, תוכנית, סיפור, מאמר...)" value={idea} onChange={e => setIdea(e.target.value)} />
        <div className="form-row" style={{ marginTop: 10 }}>
          <select className="select-input" value={format} onChange={e => setFormat(e.target.value)}>
            <option value="podcast">פודקאסט</option>
            <option value="radio_show">תוכנית רדיו</option>
            <option value="documentary">דוקומנטרי</option>
            <option value="story">סיפור</option>
            <option value="commercial">פרסומת</option>
            <option value="interview">ראיון</option>
          </select>
          <select className="select-input" value={language} onChange={e => setLanguage(e.target.value)}>
            <option value="he">עברית</option>
            <option value="en">אנגלית</option>
          </select>
          <input className="text-input" type="number" min={1} max={120} value={duration} onChange={e => setDuration(Number(e.target.value))} style={{ maxWidth: 100 }} placeholder="דקות" />
        </div>
        <button className="btn-primary" style={{ marginTop: 10 }} onClick={generate} disabled={loading || !idea.trim()}>
          {loading ? <><Loader2 size={15} className="spin" /> מתכנן...</> : <><Sparkles size={15} /> צור תוכנית הפקה</>}
        </button>
        {error && <p className="error-msg">{error}</p>}
      </div>

      {plan && (
        <div className="plan-output" style={{ marginTop: 24 }}>
          <div className="plan-header">
            <h2>{plan.title}</h2>
            <div className="plan-meta">
              <span>{plan.format}</span>
              <span>{plan.language}</span>
              <span>{plan.duration} דקות</span>
              <span className={`cost-badge ${plan.cost_tier}`}>{plan.cost_tier}</span>
            </div>
          </div>
          <p style={{ marginTop: 8, opacity: 0.8 }}>{plan.synopsis}</p>
          <div className="plan-row"><strong>קהל יעד:</strong> {plan.target_audience}</div>
          <div className="plan-row"><strong>טון:</strong> {plan.tone}</div>

          <div className="section-heading" style={{ marginTop: 20 }}><div><div className="section-kicker">SEGMENTS</div><h3>פרקים / קטעים</h3></div></div>
          <div className="card-list">
            {plan.segments?.map((seg, i) => (
              <div className="list-card" key={i}>
                <div className="list-card-num">{i + 1}</div>
                <div className="list-card-body">
                  <strong>{seg.title}</strong>
                  <span>{seg.duration_min} דקות · {seg.description}</span>
                  {seg.voice_note && <span className="muted">{seg.voice_note}</span>}
                </div>
              </div>
            ))}
          </div>

          {plan.voice_cast?.length > 0 && <>
            <div className="section-heading" style={{ marginTop: 20 }}><div><div className="section-kicker">CAST</div><h3>צוות קולי</h3></div></div>
            <div className="card-list">
              {plan.voice_cast.map((v, i) => (
                <div className="list-card" key={i}>
                  <div className="list-card-body">
                    <strong>{v.role}</strong>
                    <span>{v.gender} · {v.language} · {v.note}</span>
                  </div>
                </div>
              ))}
            </div>
          </>}

          <div className="plan-row" style={{ marginTop: 16 }}><strong>כיוון מוזיקלי:</strong> {plan.music_direction}</div>

          <div className="section-heading" style={{ marginTop: 20 }}><div><div className="section-kicker">PRODUCTION</div><h3>שלבי הפקה</h3></div></div>
          <ol className="plan-steps">
            {plan.production_steps?.map((s, i) => <li key={i}>{s}</li>)}
          </ol>

          {plan.notes && <div className="plan-notes"><strong>הערות:</strong> {plan.notes}</div>}
        </div>
      )}
    </div>
  );
}
