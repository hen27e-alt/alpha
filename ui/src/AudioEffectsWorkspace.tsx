import { useState } from "react";
import { Sliders, Upload, LoaderCircle, Download } from "lucide-react";
import WaveformPlayer from "./WaveformPlayer";

export default function AudioEffectsWorkspace() {
  const [file, setFile] = useState<File | null>(null);
  const [eqLow, setEqLow] = useState(0);
  const [eqMid, setEqMid] = useState(0);
  const [eqHigh, setEqHigh] = useState(0);
  const [compress, setCompress] = useState(false);
  const [compThreshold, setCompThreshold] = useState(-20);
  const [compRatio, setCompRatio] = useState(4);
  const [reverb, setReverb] = useState(false);
  const [reverbRoom, setReverbRoom] = useState(0.5);
  const [gate, setGate] = useState(false);
  const [gateThreshold, setGateThreshold] = useState(-40);
  const [resultBlob, setResultBlob] = useState<Blob | null>(null);
  const [resultUrl, setResultUrl] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const apply = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!file) return;
    setBusy(true); setError(""); setResultBlob(null); setResultUrl(null);
    try {
      const form = new FormData();
      form.append("file", file);
      form.append("eq_low_db", String(eqLow));
      form.append("eq_mid_db", String(eqMid));
      form.append("eq_high_db", String(eqHigh));
      form.append("compress", String(compress));
      form.append("compress_threshold_db", String(compThreshold));
      form.append("compress_ratio", String(compRatio));
      form.append("reverb", String(reverb));
      form.append("reverb_room", String(reverbRoom));
      form.append("gate", String(gate));
      form.append("gate_threshold_db", String(gateThreshold));
      const res = await fetch("/v1/audio/effects", { method: "POST", body: form });
      if (!res.ok) {
        const data = await res.json().catch(() => ({}));
        throw new Error(data?.detail?.message ?? "העיבוד נכשל");
      }
      const blob = await res.blob();
      setResultBlob(blob);
      setResultUrl(URL.createObjectURL(blob));
    } catch (e) { setError(e instanceof Error ? e.message : "שגיאה בעיבוד"); }
    finally { setBusy(false); }
  };

  const knobLabel = (v: number) => v > 0 ? `+${v}` : String(v);

  return (
    <div className="module-view">
      <div className="module-view-head">
        <div className="module-icon large"><Sliders size={24} /></div>
        <div>
          <span className="section-kicker">AUDIO EFFECTS</span>
          <h2>אפקטים ואיקוליזציה</h2>
          <p>EQ, קומפרסור, ריברב וגייט</p>
        </div>
      </div>

      <form className="audio-tool-card" onSubmit={apply}>
        <label className="upload-zone">
          <Upload size={23} />
          <strong>{file ? file.name : "בחר קובץ אודיו"}</strong>
          <span>{file ? `${(file.size / (1024 * 1024)).toFixed(1)} MB` : "MP3, WAV, M4A"}</span>
          <input type="file" accept="audio/*" style={{ display: "none" }}
            onChange={e => setFile(e.target.files?.[0] ?? null)} />
        </label>

        {/* EQ */}
        <div className="audio-label" style={{ gap: 12 }}>
          <span style={{ fontWeight: 600, fontSize: 12, opacity: 0.7 }}>איקוליזציה (dB)</span>
          <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr 1fr", gap: 10 }}>
            {[["בס (Low)", eqLow, setEqLow], ["אמצע (Mid)", eqMid, setEqMid], ["חריף (High)", eqHigh, setEqHigh]].map(
              ([label, val, setter]) => (
                <label key={label as string} style={{ display: "flex", flexDirection: "column", gap: 4, fontSize: 11 }}>
                  {label as string}
                  <input type="range" min={-12} max={12} step={1} value={val as number}
                    onChange={e => (setter as (v: number) => void)(Number(e.target.value))} />
                  <span style={{ textAlign: "center", opacity: 0.6 }}>{knobLabel(val as number)} dB</span>
                </label>
              )
            )}
          </div>
        </div>

        {/* Compressor */}
        <label className="audio-checkbox">
          <input type="checkbox" checked={compress} onChange={e => setCompress(e.target.checked)} />
          קומפרסור
        </label>
        {compress && (
          <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 10, paddingRight: 16 }}>
            <label style={{ fontSize: 11, display: "flex", flexDirection: "column", gap: 4 }}>
              סף ({compThreshold} dB)
              <input type="range" min={-60} max={0} step={1} value={compThreshold}
                onChange={e => setCompThreshold(Number(e.target.value))} />
            </label>
            <label style={{ fontSize: 11, display: "flex", flexDirection: "column", gap: 4 }}>
              יחס ({compRatio}:1)
              <input type="range" min={1} max={20} step={0.5} value={compRatio}
                onChange={e => setCompRatio(Number(e.target.value))} />
            </label>
          </div>
        )}

        {/* Reverb */}
        <label className="audio-checkbox">
          <input type="checkbox" checked={reverb} onChange={e => setReverb(e.target.checked)} />
          ריברב (הד חדר)
        </label>
        {reverb && (
          <div style={{ paddingRight: 16 }}>
            <label style={{ fontSize: 11, display: "flex", flexDirection: "column", gap: 4 }}>
              גודל חדר ({Math.round(reverbRoom * 100)}%)
              <input type="range" min={0} max={1} step={0.05} value={reverbRoom}
                onChange={e => setReverbRoom(Number(e.target.value))} />
            </label>
          </div>
        )}

        {/* Gate */}
        <label className="audio-checkbox">
          <input type="checkbox" checked={gate} onChange={e => setGate(e.target.checked)} />
          גייט (הסרת רעש רקע)
        </label>
        {gate && (
          <div style={{ paddingRight: 16 }}>
            <label style={{ fontSize: 11, display: "flex", flexDirection: "column", gap: 4 }}>
              סף ({gateThreshold} dB)
              <input type="range" min={-80} max={-10} step={1} value={gateThreshold}
                onChange={e => setGateThreshold(Number(e.target.value))} />
            </label>
          </div>
        )}

        <div className="audio-form-footer">
          <button className="btn btn-primary" type="submit" disabled={busy || !file}>
            {busy ? <LoaderCircle size={16} className="spin" /> : <Sliders size={16} />}
            {busy ? "מעבד..." : "החל אפקטים"}
          </button>
        </div>

        {error && <p className="audio-error">{error}</p>}
      </form>

      {resultUrl && (
        <div className="audio-result">
          <div className="audio-result-head">
            <Sliders size={16} />
            <strong>אודיו מעובד</strong>
            <a href={resultUrl} download="processed.wav">
              <Download size={15} /> הורדה
            </a>
          </div>
          <WaveformPlayer audioBlob={resultBlob} />
        </div>
      )}
    </div>
  );
}
