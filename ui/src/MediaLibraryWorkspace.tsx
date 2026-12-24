import { useState, useRef, useEffect } from "react";
import { useToast } from "./Toast";

interface Asset {
  id: string;
  filename: string;
  content_type: string;
  size_bytes: number;
  created_at: string;
  tags: string[];
  notes?: string;
  duration_sec?: number;
}

export default function MediaLibraryWorkspace() {
  const [assets, setAssets] = useState<Asset[]>([]);
  const [loading, setLoading] = useState(false);
  const [search, setSearch] = useState("");
  const [filterTag, setFilterTag] = useState("");
  const [allTags, setAllTags] = useState<{ tag: string; count: number }[]>([]);
  const [hoverId, setHoverId] = useState<string | null>(null);
  const [editTags, setEditTags] = useState<{ [id: string]: string }>({});
  const [exporting, setExporting] = useState(false);
  const [dragOver, setDragOver] = useState(false);
  const fileInput = useRef<HTMLInputElement>(null);
  const audioRefs = useRef<{ [id: string]: HTMLAudioElement | null }>({});
  const hoverTimer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const { add: addToast } = useToast();

  const headers = { Authorization: `Bearer ${localStorage.getItem("alpha_token") || ""}` };

  const load = async () => {
    setLoading(true);
    try {
      const params = new URLSearchParams({ limit: "100" });
      if (search) params.set("q", search);
      if (filterTag) params.set("tag", filterTag);
      const r = await fetch(`/v1/assets?${params}`, { headers });
      const data = await r.json();
      setAssets(Array.isArray(data) ? data : []);
      const tr = await fetch("/v1/assets/tags/all", { headers });
      const td = await tr.json();
      setAllTags(td.tags || []);
    } catch {
      addToast({title: "Failed to load assets", type: "error"});
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { load(); }, [search, filterTag]);

  const upload = async (files: FileList | null) => {
    if (!files || !files.length) return;
    const form = new FormData();
    for (const f of Array.from(files)) form.append("files", f);
    try {
      const r = await fetch("/v1/assets/batch", { method: "POST", headers, body: form });
      const d = await r.json();
      addToast({title: `Uploaded ${d.total} files`, type: d.failed ? "warning" : "success"});
      load();
    } catch {
      addToast({title: "Upload failed", type: "error"});
    }
  };

  const deleteAsset = async (id: string) => {
    if (!confirm("Delete this asset?")) return;
    await fetch(`/v1/assets/${id}`, { method: "DELETE", headers });
    addToast({title: "Deleted", type: "success"});
    load();
  };

  const saveTags = async (id: string) => {
    const tagStr = editTags[id] ?? "";
    const tags = tagStr.split(",").map(t => t.trim()).filter(Boolean);
    await fetch(`/v1/assets/${id}/tags`, {
      method: "PUT", headers: { ...headers, "Content-Type": "application/json" },
      body: JSON.stringify({ tags }),
    });
    addToast({title: "Tags saved", type: "success"});
    load();
  };

  const exportZip = async () => {
    setExporting(true);
    try {
      const r = await fetch("/v1/assets/export/zip", {
        method: "POST", headers: { ...headers, "Content-Type": "application/json" },
        body: JSON.stringify({ asset_ids: [] }),
      });
      const blob = await r.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a"); a.href = url; a.download = "alpha_export.zip"; a.click();
      addToast({title: "Export downloaded", type: "success"});
    } catch {
      addToast({title: "Export failed", type: "error"});
    } finally {
      setExporting(false);
    }
  };

  const onHoverEnter = (id: string) => {
    hoverTimer.current = setTimeout(() => {
      setHoverId(id);
      const audio = audioRefs.current[id];
      if (audio) { audio.currentTime = 0; audio.play().catch(() => {}); }
    }, 600);
  };

  const onHoverLeave = (id: string) => {
    if (hoverTimer.current) clearTimeout(hoverTimer.current);
    setHoverId(null);
    const audio = audioRefs.current[id];
    if (audio) { audio.pause(); audio.currentTime = 0; }
  };

  const fmt = (bytes: number) => bytes > 1_000_000 ? `${(bytes/1_000_000).toFixed(1)} MB` : `${(bytes/1000).toFixed(0)} KB`;

  return (
    <div className="workspace">
      <div className="workspace-header">
        <h2>Media Library</h2>
        <div style={{ display: "flex", gap: "var(--space-3)", flexWrap: "wrap" }}>
          <button className="btn btn-secondary" onClick={() => fileInput.current?.click()}>
            + Upload Files
          </button>
          <button className="btn btn-secondary" onClick={exportZip} disabled={exporting}>
            {exporting ? "Exporting..." : "Export ZIP"}
          </button>
        </div>
      </div>

      <input ref={fileInput} type="file" multiple accept="audio/*,video/*" style={{ display: "none" }}
        onChange={e => upload(e.target.files)} />

      {/* Drag & Drop */}
      <div
        className={`upload-zone${dragOver ? " drag-over" : ""}`}
        onDragOver={e => { e.preventDefault(); setDragOver(true); }}
        onDragLeave={() => setDragOver(false)}
        onDrop={e => { e.preventDefault(); setDragOver(false); upload(e.dataTransfer.files); }}
        style={{ marginBottom: "var(--space-4)" }}
      >
        <div className="upload-zone-icon">🎵</div>
        <div>Drag & drop audio files here — or click Upload</div>
      </div>

      {/* Search & Filters */}
      <div style={{ display: "flex", gap: "var(--space-3)", marginBottom: "var(--space-4)", flexWrap: "wrap" }}>
        <input className="input" style={{ flex: 1, minWidth: 200 }}
          placeholder="Search files..." value={search} onChange={e => setSearch(e.target.value)} />
        <select className="input" style={{ minWidth: 160 }} value={filterTag} onChange={e => setFilterTag(e.target.value)}>
          <option value="">All tags</option>
          {allTags.map(t => <option key={t.tag} value={t.tag}>{t.tag} ({t.count})</option>)}
        </select>
        <button className="btn btn-secondary" onClick={load}>Refresh</button>
      </div>

      {/* Stats */}
      <div style={{ color: "var(--text-muted)", fontSize: "var(--text-sm)", marginBottom: "var(--space-3)" }}>
        {assets.length} files · {assets.reduce((s, a) => s + a.size_bytes, 0) > 0
          ? fmt(assets.reduce((s, a) => s + a.size_bytes, 0)) : "0 KB"} total
      </div>

      {/* Asset Grid */}
      {loading ? (
        <div style={{ textAlign: "center", padding: "var(--space-8)", color: "var(--text-muted)" }}>Loading...</div>
      ) : assets.length === 0 ? (
        <div style={{ textAlign: "center", padding: "var(--space-8)", color: "var(--text-muted)" }}>
          No files yet — upload some audio
        </div>
      ) : (
        <div style={{ display: "grid", gap: "var(--space-3)" }}>
          {assets.map(asset => (
            <div key={asset.id} className="card"
              onMouseEnter={() => onHoverEnter(asset.id)}
              onMouseLeave={() => onHoverLeave(asset.id)}
              style={{ position: "relative", transition: "all var(--transition-base)",
                borderColor: hoverId === asset.id ? "var(--accent-emerald)" : undefined }}>

              {/* Hidden audio for hover preview */}
              {asset.content_type?.startsWith("audio") && (
                <audio ref={el => { audioRefs.current[asset.id] = el; }}
                  src={`/v1/assets/${asset.id}/download`} preload="none" />
              )}

              {/* Hover indicator */}
              {hoverId === asset.id && (
                <div style={{ position: "absolute", top: 8, right: 8,
                  background: "var(--accent-emerald)", color: "#000",
                  borderRadius: "var(--radius-full)", padding: "2px 8px",
                  fontSize: "var(--text-xs)", fontWeight: 600 }}>
                  ▶ Playing preview
                </div>
              )}

              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", gap: "var(--space-3)" }}>
                <div style={{ flex: 1, minWidth: 0 }}>
                  <div style={{ fontWeight: 600, color: "var(--text-primary)", marginBottom: 4,
                    overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
                    {asset.filename}
                  </div>
                  <div style={{ fontSize: "var(--text-xs)", color: "var(--text-muted)", marginBottom: 8 }}>
                    {fmt(asset.size_bytes)} · {asset.content_type || "unknown"} · {new Date(asset.created_at).toLocaleDateString("he-IL")}
                  </div>

                  {/* Tags display */}
                  <div style={{ display: "flex", gap: 4, flexWrap: "wrap", marginBottom: 8 }}>
                    {(asset.tags || []).map(tag => (
                      <span key={tag} style={{ background: "var(--accent-emerald-muted)", color: "var(--accent-emerald)",
                        borderRadius: "var(--radius-full)", padding: "2px 8px", fontSize: "var(--text-xs)",
                        cursor: "pointer" }} onClick={() => setFilterTag(tag)}>
                        {tag}
                      </span>
                    ))}
                  </div>

                  {/* Tag editor */}
                  <div style={{ display: "flex", gap: "var(--space-2)" }}>
                    <input className="input" style={{ flex: 1, fontSize: "var(--text-xs)", padding: "4px 8px" }}
                      placeholder="Add tags (comma separated)"
                      value={editTags[asset.id] ?? (asset.tags || []).join(", ")}
                      onChange={e => setEditTags(prev => ({ ...prev, [asset.id]: e.target.value }))} />
                    <button className="btn btn-secondary" style={{ fontSize: "var(--text-xs)", padding: "4px 8px" }}
                      onClick={() => saveTags(asset.id)}>Save</button>
                  </div>
                </div>

                <div style={{ display: "flex", flexDirection: "column", gap: "var(--space-2)", flexShrink: 0 }}>
                  <a className="btn btn-primary" style={{ textDecoration: "none", fontSize: "var(--text-xs)" }}
                    href={`/v1/assets/${asset.id}/download`} download={asset.filename}>
                    Download
                  </a>
                  <button className="btn btn-danger" style={{ fontSize: "var(--text-xs)" }}
                    onClick={() => deleteAsset(asset.id)}>Delete</button>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
