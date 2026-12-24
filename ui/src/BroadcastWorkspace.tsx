import { useState, useEffect } from "react";
import { RadioTower, Plus, Trash2, Download } from "lucide-react";

interface Station {
  id: string; name: string; language: string; genre: string;
  bitrate_kbps: number; icecast_url?: string; description: string;
}

export default function BroadcastWorkspace() {
  const [stations, setStations] = useState<Station[]>([]);
  const [name, setName] = useState("");
  const [genre, setGenre] = useState("talk");
  const [icecast, setIcecast] = useState("");
  const [msg, setMsg] = useState("");

  const load = async () => {
    const r = await fetch("/v1/broadcast/stations");
    if (r.ok) setStations(await r.json());
  };

  useEffect(() => { void load(); }, []);

  const create = async () => {
    if (!name.trim()) return;
    const r = await fetch("/v1/broadcast/stations", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name, genre, icecast_url: icecast || null }),
    });
    if (r.ok) { setName(""); setIcecast(""); setMsg("תחנה נוצרה"); await load(); }
    else setMsg("שגיאה");
  };

  const remove = async (id: string) => {
    await fetch(`/v1/broadcast/stations/${id}`, { method: "DELETE" });
    await load();
  };

  const downloadConfig = async (id: string, stationName: string) => {
    const r = await fetch(`/v1/broadcast/stations/${id}/config`);
    if (r.ok) {
      const text = await r.text();
      const a = document.createElement("a");
      a.href = URL.createObjectURL(new Blob([text], { type: "text/plain" }));
      a.download = `${stationName}.liq`;
      a.click();
    }
  };

  return (
    <div className="workspace-panel">
      <div className="section-heading"><div><div className="section-kicker">BROADCAST ENGINE</div><h2>תחנות שידור</h2></div></div>

      <div className="form-card">
        <h3 style={{ marginBottom: 10 }}>תחנה חדשה</h3>
        <div className="form-row">
          <input className="text-input" placeholder="שם התחנה" value={name} onChange={e => setName(e.target.value)} />
          <select className="select-input" value={genre} onChange={e => setGenre(e.target.value)}>
            <option value="talk">תוכניות דיבור</option>
            <option value="music">מוזיקה</option>
            <option value="news">חדשות</option>
            <option value="podcast">פודקאסט</option>
          </select>
        </div>
        <input className="text-input" style={{ marginTop: 8 }} placeholder="Icecast URL (אופציונלי)" value={icecast} onChange={e => setIcecast(e.target.value)} />
        <button className="btn-primary" style={{ marginTop: 10 }} onClick={create} disabled={!name.trim()}>
          <Plus size={15} /> צור תחנה
        </button>
        {msg && <p className="status-msg">{msg}</p>}
      </div>

      <div className="section-heading" style={{ marginTop: 24 }}><div><div className="section-kicker">STATIONS</div><h2>התחנות שלי</h2></div></div>
      {stations.length === 0 ? (
        <div className="empty-state"><RadioTower size={28} /><p>אין תחנות עדיין</p></div>
      ) : (
        <div className="card-list">
          {stations.map(s => (
            <div className="list-card" key={s.id}>
              <div className="list-card-icon"><RadioTower size={18} /></div>
              <div className="list-card-body">
                <strong>{s.name}</strong>
                <span>{s.genre} · {s.bitrate_kbps}kbps</span>
                {s.icecast_url && <span className="muted">{s.icecast_url}</span>}
              </div>
              <button className="icon-btn" title="הורד קובץ Liquidsoap" onClick={() => downloadConfig(s.id, s.name)}><Download size={15} /></button>
              <button className="icon-btn danger" onClick={() => remove(s.id)}><Trash2 size={15} /></button>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
