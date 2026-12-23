import { useState } from "react";
import { Heart, Loader2 } from "lucide-react";

interface EmotionResult {
  dominant_emotion: string;
  confidence: number;
  emotions: Record<string, number>;
  sentiment: string;
  tone_description: string;
  recommendations: string[];
  provider: string;
}

const EMOTION_LABELS: Record<string, string> = {
  happy: "שמח", sad: "עצוב", angry: "כועס", fearful: "מפוחד",
  surprised: "מופתע", disgusted: "נגעל", neutral: "ניטרלי",
  excited: "נרגש", calm: "רגוע", anxious: "חרד",
};

const EMOTION_COLORS: Record<string, string> = {
  happy: "#10B981", sad: "#6366f1", angry: "#ef4444", fearful: "#f59e0b",
  surprised: "#8b5cf6", disgusted: "#6b7280", neutral: "#64748b",
  excited: "#f97316", calm: "#0ea5e9", anxious: "#ec4899",
};

export default function EmotionWorkspace() {
  const [text, setText] = useState("");
  const [language, setLanguage] = useState("he");
  const [result, setResult] = useState<EmotionResult | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const analyze = async () => {
    if (!text.trim()) return;
    setLoading(true); setError(""); setResult(null);
    try {
      const r = await fetch("/v1/emotion/analyze", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text, language }),
      });
      if (!r.ok) throw new Error("שגיאה בניתוח");
      setResult(await r.json());
    } catch (e) {
      setError(e instanceof Error ? e.message : "שגיאה");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="workspace-panel">
      <div className="section-heading"><div><div className="section-kicker">EMOTION ANALYSIS</div><h2>ניתוח רגש</h2></div></div>

      <div className="form-card">
        <textarea className="text-input" style={{ minHeight: 100 }} placeholder="הדבק טקסט לניתוח רגשי..." value={text} onChange={e => setText(e.target.value)} />
        <div className="form-row" style={{ marginTop: 8 }}>
          <select className="select-input" value={language} onChange={e => setLanguage(e.target.value)}>
            <option value="he">עברית</option>
            <option value="en">אנגלית</option>
          </select>
          <button className="btn-primary" onClick={analyze} disabled={loading || !text.trim()}>
            {loading ? <><Loader2 size={15} className="spin" /> מנתח...</> : <><Heart size={15} /> נתח רגש</>}
          </button>
        </div>
        {error && <p className="error-msg">{error}</p>}
      </div>

      {result && (
        <div className="form-card" style={{ marginTop: 20 }}>
          <div className="emotion-dominant" style={{ background: EMOTION_COLORS[result.dominant_emotion] + "22", borderRight: `4px solid ${EMOTION_COLORS[result.dominant_emotion]}`, padding: "12px 16px", borderRadius: 8, marginBottom: 16 }}>
            <strong style={{ fontSize: 20, color: EMOTION_COLORS[result.dominant_emotion] }}>
              {EMOTION_LABELS[result.dominant_emotion] ?? result.dominant_emotion}
            </strong>
            <span style={{ marginRight: 10, opacity: 0.7 }}>ביטחון: {Math.round(result.confidence * 100)}%</span>
            <span style={{ marginRight: 10, opacity: 0.7 }}>סנטימנט: {result.sentiment}</span>
          </div>

          <p style={{ opacity: 0.8, marginBottom: 16 }}>{result.tone_description}</p>

          <div className="emotion-bars">
            {Object.entries(result.emotions)
              .sort(([, a], [, b]) => b - a)
              .map(([emotion, score]) => (
                <div key={emotion} className="emotion-bar-row" style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 6 }}>
                  <span style={{ width: 70, fontSize: 12, opacity: 0.7 }}>{EMOTION_LABELS[emotion] ?? emotion}</span>
                  <div style={{ flex: 1, height: 8, background: "rgba(255,255,255,0.08)", borderRadius: 4, overflow: "hidden" }}>
                    <div style={{ width: `${Math.round(score * 100)}%`, height: "100%", background: EMOTION_COLORS[emotion], borderRadius: 4, transition: "width 0.4s" }} />
                  </div>
                  <span style={{ width: 32, fontSize: 11, opacity: 0.5, textAlign: "left" }}>{Math.round(score * 100)}%</span>
                </div>
              ))}
          </div>

          {result.recommendations?.length > 0 && (
            <div style={{ marginTop: 16 }}>
              <strong style={{ display: "block", marginBottom: 8 }}>המלצות הפקה:</strong>
              <ul style={{ paddingRight: 20, opacity: 0.75 }}>
                {result.recommendations.map((r, i) => <li key={i}>{r}</li>)}
              </ul>
            </div>
          )}
          <div style={{ marginTop: 10, fontSize: 11, opacity: 0.4 }}>ספק: {result.provider}</div>
        </div>
      )}
    </div>
  );
}
