import { useState, useEffect } from "react";
import { UserCircle2, Plus, Trash2, Mic2 } from "lucide-react";

interface VoiceProfile {
  id: string;
  name: string;
  language: string;
  gender: string;
  description: string;
  created_at: string;
}

export default function VoiceProfilesWorkspace() {
  const [profiles, setProfiles] = useState<VoiceProfile[]>([]);
  const [name, setName] = useState("");
  const [language, setLanguage] = useState("he");
  const [gender, setGender] = useState("neutral");
  const [description, setDescription] = useState("");
  const [synthId, setSynthId] = useState("");
  const [synthText, setSynthText] = useState("");
  const [audioUrl, setAudioUrl] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [msg, setMsg] = useState("");

  const load = async () => {
    const r = await fetch("/v1/voices/profiles");
    if (r.ok) setProfiles(await r.json());
  };

  useEffect(() => { void load(); }, []);

  const create = async () => {
    if (!name.trim()) return;
    setLoading(true);
    const r = await fetch("/v1/voices/profiles", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name, language, gender, description }),
    });
    setLoading(false);
    if (r.ok) { setName(""); setDescription(""); setMsg("פרופיל נוצר"); await load(); }
    else setMsg("שגיאה ביצירת פרופיל");
  };

  const remove = async (id: string) => {
    await fetch(`/v1/voices/profiles/${id}`, { method: "DELETE" });
    await load();
  };

  const synthesize = async () => {
    if (!synthId || !synthText.trim()) return;
    setLoading(true);
    const r = await fetch(`/v1/voices/profiles/${synthId}/synthesize`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text: synthText }),
    });
    setLoading(false);
    if (r.ok) {
      const blob = await r.blob();
      setAudioUrl(URL.createObjectURL(blob));
    } else setMsg("שגיאה בסינתזה");
  };

  return (
    <div className="workspace-panel">
      <div className="section-heading"><div><div className="section-kicker">VOICE CLONING</div><h2>פרופילי קול</h2></div></div>

      <div className="form-card">
        <h3 style={{ marginBottom: 12 }}>יצירת פרופיל קול</h3>
        <div className="form-row">
          <input className="text-input" placeholder="שם הפרופיל" value={name} onChange={e => setName(e.target.value)} />
          <select className="select-input" value={language} onChange={e => setLanguage(e.target.value)}>
            <option value="he">עברית</option>
            <option value="en">אנגלית</option>
            <option value="ar">ערבית</option>
          </select>
          <select className="select-input" value={gender} onChange={e => setGender(e.target.value)}>
            <option value="neutral">ניטרלי</option>
            <option value="male_deep">גבר — עמוק</option>
            <option value="male_warm">גבר — חמים</option>
            <option value="female_warm">אישה — חמה</option>
            <option value="female_clear">אישה — בהיר</option>
          </select>
        </div>
        <input className="text-input" style={{ marginTop: 8 }} placeholder="תיאור (אופציונלי)" value={description} onChange={e => setDescription(e.target.value)} />
        <button className="btn-primary" style={{ marginTop: 10 }} onClick={create} disabled={loading || !name.trim()}>
          <Plus size={15} /> צור פרופיל
        </button>
        {msg && <p className="status-msg">{msg}</p>}
      </div>

      <div className="section-heading" style={{ marginTop: 24 }}><div><div className="section-kicker">PROFILES</div><h2>פרופילים קיימים</h2></div></div>
      {profiles.length === 0 ? (
        <div className="empty-state"><UserCircle2 size={28} /><p>אין פרופילי קול עדיין</p></div>
      ) : (
        <div className="card-list">
          {profiles.map(p => (
            <div className="list-card" key={p.id}>
              <div className="list-card-icon"><UserCircle2 size={18} /></div>
              <div className="list-card-body">
                <strong>{p.name}</strong>
                <span>{p.language} · {p.gender}</span>
                {p.description && <span className="muted">{p.description}</span>}
              </div>
              <button className="icon-btn danger" onClick={() => remove(p.id)}><Trash2 size={15} /></button>
            </div>
          ))}
        </div>
      )}

      {profiles.length > 0 && (
        <div className="form-card" style={{ marginTop: 24 }}>
          <h3 style={{ marginBottom: 12 }}>סינתזה עם פרופיל</h3>
          <select className="select-input" value={synthId} onChange={e => setSynthId(e.target.value)}>
            <option value="">בחר פרופיל</option>
            {profiles.map(p => <option key={p.id} value={p.id}>{p.name}</option>)}
          </select>
          <textarea className="text-input" style={{ marginTop: 8, minHeight: 80 }} placeholder="טקסט לקריינות..." value={synthText} onChange={e => setSynthText(e.target.value)} />
          <button className="btn-primary" style={{ marginTop: 10 }} onClick={synthesize} disabled={loading || !synthId || !synthText.trim()}>
            <Mic2 size={15} /> סנתז קול
          </button>
          {audioUrl && <audio controls src={audioUrl} style={{ width: "100%", marginTop: 12 }} />}
        </div>
      )}
    </div>
  );
}
