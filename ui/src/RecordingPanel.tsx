import { useCallback, useEffect, useState } from "react";
import type { FormEvent } from "react";
import { Plus, RefreshCw, Check, Trash2, Mic2 } from "lucide-react";

type Session = { id: number; title: string; project_id: number | null; studio_id: number | null; engineer_id: number | null; status: string; started_at: string | null; ended_at: string | null; notes: string | null; take_count: number };
type Take = { id: number; session_id: number; take_number: number; asset_id: string | null; status: string; notes: string | null };
type Asset = { id: string; filename: string };

async function fetchJson<T>(url: string, message: string): Promise<T> {
  const response = await fetch(url);
  if (!response.ok) throw new Error(message);
  return response.json() as Promise<T>;
}

export default function RecordingPanel() {
  const [sessions, setSessions] = useState<Session[]>([]);
  const [projects, setProjects] = useState<{id:number;name:string}[]>([]);
  const [studios, setStudios] = useState<{id:number;name:string}[]>([]);
  const [staff, setStaff] = useState<{id:number;full_name:string}[]>([]);
  const [assets, setAssets] = useState<Asset[]>([]);
  const [selected, setSelected] = useState<number | null>(null);
  const [takes, setTakes] = useState<Take[]>([]);
  const [title, setTitle] = useState("");
  const [projectId, setProjectId] = useState("");
  const [studioId, setStudioId] = useState("");
  const [engineerId, setEngineerId] = useState("");
  const [takeNotes, setTakeNotes] = useState("");
  const [assetId, setAssetId] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const load = useCallback(async () => {
    setBusy(true); setError("");
    try {
      const [s,p,st,team,a] = await Promise.all([
        fetchJson<Session[]>("/v1/recording-sessions", "טעינת סשני ההקלטה נכשלה"),
        fetchJson<{id:number;name:string}[]>("/v1/operations/projects", "טעינת הפרויקטים נכשלה"),
        fetchJson<{id:number;name:string}[]>("/v1/operations/studios", "טעינת האולפנים נכשלה"),
        fetchJson<{id:number;full_name:string}[]>("/v1/operations/staff", "טעינת אנשי הצוות נכשלה"),
        fetchJson<Asset[]>("/v1/assets", "טעינת ספריית המדיה נכשלה")
      ]);
      setSessions(s); setProjects(p); setStudios(st); setStaff(team); setAssets(a);
    } catch(e) { setError(e instanceof Error ? e.message : "שגיאה בטעינה"); }
    finally { setBusy(false); }
  }, []);

  const loadTakes = useCallback(async (id: number) => {
    try {
      const response = await fetch(`/v1/recording-sessions/${id}`);
      if (!response.ok) throw new Error("טעינת הטייקים נכשלה");
      const data = await response.json(); setTakes(data.takes); setSelected(id);
    } catch(e) { setError(e instanceof Error ? e.message : "שגיאה בטעינת טייקים"); }
  }, []);

  useEffect(() => { void load(); }, [load]);

  const createSession = async (event: FormEvent) => {
    event.preventDefault(); setBusy(true); setError(""); setNotice("");
    try {
      const response = await fetch("/v1/recording-sessions", {
        method: "POST", headers: {"Content-Type":"application/json"},
        body: JSON.stringify({title, project_id: projectId ? Number(projectId) : null, studio_id: studioId ? Number(studioId) : null, engineer_id: engineerId ? Number(engineerId) : null})
      });
      const data = await response.json(); if (!response.ok) throw new Error(data?.detail?.message ?? "יצירת הסשן נכשלה");
      setTitle(""); setNotice("סשן ההקלטה נוצר"); await load(); await loadTakes(data.id);
    } catch(e) { setError(e instanceof Error ? e.message : "שגיאה ביצירת סשן"); }
    finally { setBusy(false); }
  };

  const createTake = async (event: React.FormEvent) => {
    event.preventDefault(); if (!selected) return;
    setBusy(true); setError(""); setNotice("");
    try {
      const response = await fetch(`/v1/recording-sessions/${selected}/takes`, {
        method: "POST", headers: {"Content-Type":"application/json"},
        body: JSON.stringify({asset_id: assetId || null, notes: takeNotes || null})
      });
      const data = await response.json(); if (!response.ok) throw new Error(data?.detail?.message ?? "שמירת הטייק נכשלה");
      setTakeNotes(""); setAssetId(""); setNotice(`טייק ${data.take_number} נשמר`); await loadTakes(selected); await load();
    } catch(e) { setError(e instanceof Error ? e.message : "שגיאה בשמירת טייק"); }
    finally { setBusy(false); }
  };

  const approveTake = async (take: Take) => {
    if (!selected) return;
    setBusy(true); setError("");
    try {
      const response = await fetch(`/v1/recording-sessions/${selected}/takes/${take.id}`, {
        method: "PATCH", headers: {"Content-Type":"application/json"}, body: JSON.stringify({values:{status:"approved"}})
      });
      if (!response.ok) throw new Error("לא ניתן לאשר את הטייק");
      await loadTakes(selected); setNotice(`טייק ${take.take_number} אושר`);
    } catch(e) { setError(e instanceof Error ? e.message : "שגיאה באישור"); }
    finally { setBusy(false); }
  };

  const removeSession = async (id: number) => {
    if (!window.confirm("למחוק את הסשן ואת רשימת הטייקים שלו?")) return;
    setBusy(true);
    try {
      const response = await fetch(`/v1/recording-sessions/${id}`, {method:"DELETE"});
      if (!response.ok) throw new Error("מחיקת הסשן נכשלה");
      if (selected === id) {setSelected(null); setTakes([]);}
      await load(); setNotice("הסשן נמחק");
    } catch(e) {setError(e instanceof Error ? e.message : "שגיאה במחיקה");}
    finally {setBusy(false);}
  };

  return <section className="ops-panel" dir="rtl">
    <div className="ops-toolbar"><div><span className="section-kicker">RECORDING STUDIO</span><h2>סשנים וטייקים</h2></div>
      <button className="ops-secondary" onClick={() => void load()} disabled={busy}><RefreshCw size={15}/> רענון</button></div>
    {error && <div className="ops-alert error" role="alert">{error}</div>}
    {notice && <div className="ops-alert success" role="status">{notice}</div>}
    <form className="ops-form" onSubmit={createSession}>
      <div className="ops-form-head"><strong><Mic2 size={16}/> פתיחת סשן הקלטה חדש</strong></div>
      <div className="ops-fields">
        <label>שם הסשן<input required value={title} onChange={e=>setTitle(e.target.value)} placeholder="למשל: קריינות פרק 01"/></label>
        <label>פרויקט<select value={projectId} onChange={e=>setProjectId(e.target.value)}><option value="">ללא שיוך</option>{projects.map(p=><option key={p.id} value={p.id}>{p.name}</option>)}</select></label>
        <label>אולפן<select value={studioId} onChange={e=>setStudioId(e.target.value)}><option value="">ללא שיוך</option>{studios.map(s=><option key={s.id} value={s.id}>{s.name}</option>)}</select></label>
        <label>טכנאי/ת<select value={engineerId} onChange={e=>setEngineerId(e.target.value)}><option value="">ללא שיוך</option>{staff.map(s=><option key={s.id} value={s.id}>{s.full_name}</option>)}</select></label>
      </div>
      <div className="ops-form-actions"><button className="ops-primary" type="submit" disabled={busy}><Plus size={15}/> יצירת סשן</button></div>
    </form>
    <div className="ops-list-head"><div><span className="section-kicker">SESSION REGISTER</span><h2>סשנים קיימים</h2></div><span className="ops-count">{sessions.length} סשנים</span></div>
    {sessions.length === 0 ? <div className="ops-empty">{busy ? "טוען סשני הקלטה..." : "עדיין לא נפתחו סשני הקלטה."}</div> : <div className="ops-table-wrap"><table className="ops-table"><thead><tr><th>סשן</th><th>סטטוס</th><th>טייקים</th><th>פעולות</th></tr></thead><tbody>
      {sessions.map(s=><tr key={s.id}><td>{s.title}</td><td>{s.status}</td><td>{s.take_count}</td><td><div className="ops-row-actions"><button className="ops-secondary" type="button" onClick={()=>void loadTakes(s.id)} disabled={busy}>פתיחה</button><button className="ops-icon-btn danger" type="button" aria-label="מחיקת סשן" onClick={()=>void removeSession(s.id)} disabled={busy}><Trash2 size={15}/></button></div></td></tr>)}
    </tbody></table></div>}
    {selected !== null && <div className="ops-form">
      <div className="ops-form-head"><strong>טייקים — {sessions.find(s=>s.id===selected)?.title ?? ""}</strong><span className="ops-count">{takes.length} טייקים</span></div>
      <form onSubmit={createTake}>
        <div className="ops-fields">
          <label>קובץ מדיה משויך<select value={assetId} onChange={e=>setAssetId(e.target.value)}><option value="">ללא קובץ מצורף</option>{assets.map(a=><option key={a.id} value={a.id}>{a.filename}</option>)}</select></label>
          <label>הערות לטייק<input value={takeNotes} onChange={e=>setTakeNotes(e.target.value)} placeholder="הערות ביצוע, הגייה או בימוי"/></label>
        </div>
        <div className="ops-form-actions"><button className="ops-primary" type="submit" disabled={busy}><Plus size={15}/> הוספת טייק</button></div>
      </form>
      {takes.length===0 ? <div className="ops-empty">אין עדיין טייקים בסשן הזה.</div> : <div className="ops-table-wrap"><table className="ops-table"><thead><tr><th>מספר</th><th>סטטוס</th><th>קובץ</th><th>הערות</th><th>פעולות</th></tr></thead><tbody>
        {takes.map(t=><tr key={t.id}><td>#{t.take_number}</td><td>{t.status}</td><td>{assets.find(a=>a.id===t.asset_id)?.filename ?? "—"}</td><td>{t.notes ?? "—"}</td><td><button className="ops-icon-btn" type="button" title="אישור טייק" aria-label={`אישור טייק ${t.take_number}`} onClick={()=>void approveTake(t)} disabled={busy || t.status==="approved"}><Check size={16}/></button></td></tr>)}
      </tbody></table></div>}
    </div>}
  </section>;
}
