import { useCallback, useEffect, useState } from "react";
import type { FormEvent } from "react";
import { Plus, RefreshCw, Trash2, Pencil, X, Save } from "lucide-react";

type Resource = "departments" | "staff" | "studios" | "equipment" | "bookings" | "projects" | "tasks";
type Row = Record<string, string | number | null>;

const labels: Record<Resource, string> = {
  departments: "מחלקות", staff: "אנשי צוות", studios: "אולפנים", equipment: "פריטי ציוד",
  bookings: "הזמנות", projects: "פרויקטים", tasks: "משימות"
};

const fields: Record<Resource, { key: string; label: string; type?: string; required?: boolean }[]> = {
  departments: [
    { key: "name", label: "שם המחלקה", required: true }, { key: "manager", label: "מנהל/ת" }, { key: "description", label: "תיאור" }
  ],
  staff: [
    { key: "full_name", label: "שם מלא", required: true }, { key: "role", label: "תפקיד", required: true },
    { key: "email", label: "דוא״ל", type: "email" }, { key: "phone", label: "טלפון" }, { key: "department_id", label: "מזהה מחלקה", type: "number" }
  ],
  studios: [
    { key: "name", label: "שם האולפן", required: true }, { key: "kind", label: "סוג אולפן" },
    { key: "location", label: "מיקום" }, { key: "capacity", label: "קיבולת", type: "number" }
  ],
  equipment: [
    { key: "name", label: "שם הציוד", required: true }, { key: "category", label: "קטגוריה", required: true },
    { key: "asset_tag", label: "מספר נכס" }, { key: "studio_id", label: "מזהה אולפן", type: "number" }, { key: "notes", label: "הערות" }
  ],
  bookings: [
    { key: "title", label: "שם הסשן", required: true }, { key: "studio_id", label: "מזהה אולפן", type: "number", required: true },
    { key: "starts_at", label: "מתחיל", type: "datetime-local", required: true }, { key: "ends_at", label: "מסתיים", type: "datetime-local", required: true },
    { key: "owner", label: "אחראי/ת" }, { key: "notes", label: "הערות" }
  ],
  projects: [
    { key: "name", label: "שם הפרויקט", required: true }, { key: "client", label: "לקוח/ה" },
    { key: "status", label: "סטטוס" }, { key: "due_at", label: "תאריך יעד", type: "datetime-local" }, { key: "description", label: "תיאור" }
  ],
  tasks: [
    { key: "project_id", label: "מזהה פרויקט", type: "number", required: true }, { key: "title", label: "שם המשימה", required: true },
    { key: "assignee_id", label: "מזהה אחראי/ת", type: "number" }, { key: "status", label: "סטטוס" },
    { key: "priority", label: "עדיפות" }, { key: "due_at", label: "תאריך יעד", type: "datetime-local" }, { key: "notes", label: "הערות" }
  ]
};

const resourceForWorkspace: Record<string, Resource[]> = {
  departments: ["departments", "staff"],
  studios: ["studios", "equipment"],
  schedule: ["bookings"],
  projects: ["projects", "tasks"]
};

const displayFields: Record<Resource, string[]> = {
  departments: ["name", "manager", "status"],
  staff: ["full_name", "role", "email", "status"],
  studios: ["name", "kind", "location", "capacity", "status"],
  equipment: ["name", "category", "asset_tag", "status"],
  bookings: ["title", "studio_id", "starts_at", "ends_at", "owner", "status"],
  projects: ["name", "client", "status", "due_at"],
  tasks: ["title", "project_id", "assignee_id", "status", "priority", "due_at"]
};

function toLocalDateTime(value: unknown) {
  const date = new Date(String(value));
  if (Number.isNaN(date.getTime())) return "";
  const local = new Date(date.getTime() - date.getTimezoneOffset() * 60000);
  return local.toISOString().slice(0, 16);
}

function readable(key: string, value: unknown) {
  const label = ({
    name: "שם", manager: "מנהל/ת", status: "סטטוס", full_name: "שם מלא", role: "תפקיד",
    email: "דוא״ל", kind: "סוג", location: "מיקום", capacity: "קיבולת",
    category: "קטגוריה", asset_tag: "מספר נכס", title: "סשן", studio_id: "אולפן",
    starts_at: "התחלה", ends_at: "סיום", owner: "אחראי/ת", phone: "טלפון",
    department_id: "מחלקה", client: "לקוח/ה", description: "תיאור", due_at: "תאריך יעד",
    project_id: "פרויקט", assignee_id: "אחראי/ת", priority: "עדיפות"
  } as Record<string, string>)[key] ?? key;
  return value === null || value === undefined || value === "" ? "—" : `${label}: ${String(value)}`;
}

export default function OperationsPanel({ workspace }: { workspace: string }) {
  const resources = resourceForWorkspace[workspace] ?? [];
  const [data, setData] = useState<Partial<Record<Resource, Row[]>>>({});
  const [selected, setSelected] = useState<Resource>(resources[0]);
  const [formOpen, setFormOpen] = useState(false);
  const [editing, setEditing] = useState<Row | null>(null);
  const [values, setValues] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [filter, setFilter] = useState("");
  const [statusFilter, setStatusFilter] = useState("all");

  const load = useCallback(async () => {
    setBusy(true);
    setError("");
    try {
      const entries = await Promise.all(resources.map(async resource => {
        const response = await fetch(`/api/v1/operations/${resource}`);
        if (!response.ok) throw new Error(`לא ניתן לטעון ${labels[resource]}`);
        return [resource, await response.json()] as const;
      }));
      setData(Object.fromEntries(entries));
    } catch (e) {
      setError(e instanceof Error ? e.message : "שגיאה בטעינת הנתונים");
    } finally {
      setBusy(false);
    }
  }, [workspace]);

  useEffect(() => { setSelected(resources[0]); void load(); }, [load]);

  const relationOptions = (key: string) => {
    if (key === "department_id") return (data.departments ?? []).map(row => ({ value: String(row.id), label: String(row.name ?? row.id) }));
    if (key === "studio_id") return (data.studios ?? []).map(row => ({ value: String(row.id), label: String(row.name ?? row.id) }));
    if (key === "project_id") return (data.projects ?? []).map(row => ({ value: String(row.id), label: String(row.name ?? row.id) }));
    if (key === "assignee_id") return (data.staff ?? []).map(row => ({ value: String(row.id), label: String(row.full_name ?? row.id) }));
    return null;
  };

  const displayValue = (key: string, value: unknown) => {
    const options = relationOptions(key);
    if (options && value != null) return options.find(option => option.value === String(value))?.label ?? "לא משויך";
    return value === null || value === undefined || value === "" ? "—" : String(value);
  };
  const filteredRows = (data[selected] ?? []).filter(row => {
    const query = filter.trim().toLocaleLowerCase();
    const matchesText = !query || displayFields[selected].some(key => displayValue(key, row[key]).toLocaleLowerCase().includes(query));
    const matchesStatus = statusFilter === "all" || String(row.status ?? "") === statusFilter;
    return matchesText && matchesStatus;
  });
  const statusOptions = [...new Set((data[selected] ?? []).map(row => String(row.status ?? "")).filter(Boolean))].sort();

  const openCreate = () => { setEditing(null); setValues({}); setError(""); setNotice(""); setFormOpen(true); };
  const openEdit = (row: Row) => {
    setEditing(row);
    setValues(Object.fromEntries(fields[selected].map(field => [field.key, row[field.key] == null ? "" : (field.type === "datetime-local" ? toLocalDateTime(row[field.key]) : String(row[field.key]))])));
    setError(""); setNotice(""); setFormOpen(true);
  };

  const save = async (event: FormEvent) => {
    event.preventDefault();
    setBusy(true); setError(""); setNotice("");
    try {
      const payload: Record<string, string | number> = {};
      for (const field of fields[selected]) {
        const value = values[field.key]?.trim();
        if (value !== undefined && value !== "") payload[field.key] = field.type === "number" ? Number(value) : value;
      }
      for (const field of fields[selected]) {
        if (field.type === "datetime-local" && payload[field.key]) {
          payload[field.key] = new Date(String(payload[field.key])).toISOString();
        }
      }
      const url = editing ? `/api/v1/operations/${selected}/${editing.id}` : `/api/v1/operations/${selected}`;
      const response = await fetch(url, {
        method: editing ? "PATCH" : "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(editing ? { values: payload } : payload)
      });
      const result = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(result?.detail?.message ?? "שמירת הרשומה נכשלה");
      setFormOpen(false); setNotice(editing ? "הרשומה עודכנה" : "הרשומה נוספה");
      await load();
    } catch (e) {
      setError(e instanceof Error ? e.message : "שגיאה בשמירה");
    } finally { setBusy(false); }
  };

  const remove = async (row: Row) => {
    if (!window.confirm("למחוק את הרשומה?")) return;
    setBusy(true); setError(""); setNotice("");
    try {
      const response = await fetch(`/api/v1/operations/${selected}/${row.id}`, { method: "DELETE" });
      const result = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(result?.detail?.message ?? "מחיקת הרשומה נכשלה");
      setNotice("הרשומה נמחקה"); await load();
    } catch (e) { setError(e instanceof Error ? e.message : "שגיאה במחיקה"); }
    finally { setBusy(false); }
  };

  return <div className="ops-panel" dir="rtl">
    <div className="ops-toolbar">
      <div className="ops-tabs">{resources.map(resource => <button key={resource} className={selected === resource ? "ops-tab active" : "ops-tab"} onClick={() => { setSelected(resource); setFormOpen(false); setFilter(""); setStatusFilter("all"); }}>{labels[resource]}</button>)}</div>
      <div className="ops-actions"><button className="ops-secondary" onClick={() => void load()} disabled={busy}><RefreshCw size={15}/> רענון</button><button className="ops-primary" onClick={openCreate}><Plus size={15}/> הוספה</button></div>
    </div>
    {error && <div className="ops-alert error" role="alert">{error}</div>}
    {notice && <div className="ops-alert success" role="status">{notice}</div>}
    {formOpen && <form className="ops-form" onSubmit={save}>
      <div className="ops-form-head"><strong>{editing ? "עריכת רשומה" : `הוספת ${labels[selected]}`}</strong><button type="button" className="ops-icon-btn" onClick={() => setFormOpen(false)} aria-label="סגירה"><X size={17}/></button></div>
      <div className="ops-fields">{fields[selected].map(field => {
        const options = relationOptions(field.key);
        return <label key={field.key}>{field.label}
          {options ? <select required={field.required} value={values[field.key] ?? ""} onChange={event => setValues(current => ({ ...current, [field.key]: event.target.value }))}>
            <option value="">— ללא שיוך —</option>
            {options.map(option => <option key={option.value} value={option.value}>{option.label}</option>)}
          </select> : <input required={field.required} type={field.type ?? "text"} value={values[field.key] ?? ""} onChange={event => setValues(current => ({ ...current, [field.key]: event.target.value }))} />}
        </label>;
      })}</div>
      <div className="ops-form-actions"><button className="ops-primary" type="submit" disabled={busy}><Save size={15}/> שמירה</button><button className="ops-secondary" type="button" onClick={() => setFormOpen(false)}>ביטול</button></div>
    </form>}
    <div className="ops-list-head"><div><span className="section-kicker">LIVE DATABASE</span><h2>{labels[selected]}</h2></div><span className="ops-count">{filteredRows.length} מתוך {data[selected]?.length ?? 0} רשומות</span></div>
    <div className="ops-filters"><input aria-label="חיפוש ברשומות" placeholder="חיפוש לפי שם, תפקיד, פרויקט..." value={filter} onChange={event => setFilter(event.target.value)} />
      {statusOptions.length > 0 && <select aria-label="סינון לפי סטטוס" value={statusFilter} onChange={event => setStatusFilter(event.target.value)}><option value="all">כל הסטטוסים</option>{statusOptions.map(status => <option key={status} value={status}>{status}</option>)}</select>}
    </div>
    {busy && !data[selected] ? <div className="ops-empty">טוען נתונים...</div> : (data[selected] ?? []).length === 0 ? <div className="ops-empty">עדיין אין רשומות. אפשר להוסיף את הרשומה הראשונה.</div> : filteredRows.length === 0 ? <div className="ops-empty">לא נמצאו רשומות התואמות לחיפוש או לסינון.</div> :
      <div className="ops-table-wrap"><table className="ops-table"><thead><tr>{displayFields[selected].map(key => <th key={key}>{readable(key, "") .split(":")[0]}</th>)}<th>פעולות</th></tr></thead><tbody>
        {filteredRows.map(row => <tr key={String(row.id)}>{displayFields[selected].map(key => <td key={key}>{displayValue(key, row[key])}</td>)}<td><div className="ops-row-actions"><button className="ops-icon-btn" onClick={() => openEdit(row)} aria-label="עריכה"><Pencil size={15}/></button><button className="ops-icon-btn danger" onClick={() => void remove(row)} aria-label="מחיקה"><Trash2 size={15}/></button></div></td></tr>)}
      </tbody></table></div>}
  </div>;
}
