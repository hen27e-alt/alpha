import { useEffect, useState } from "react";
import { Activity, CheckCircle, Cpu, HardDrive, LoaderCircle, RefreshCw, XCircle, Zap } from "lucide-react";

type EngineStatus = { available: boolean; version?: string; path?: string; note?: string };
type GPUInfo = { available: boolean; name?: string; vram_mb?: number; cuda_version?: string };
type HardwareInfo = {
  gpu: GPUInfo;
  cpu_cores: number;
  ram_total_mb: number;
  recommended_device: string;
  engines: {
    ffmpeg?: EngineStatus;
    piper?: EngineStatus;
    faster_whisper?: EngineStatus;
  };
};

export default function HardwarePanel() {
  const [hw, setHw] = useState<HardwareInfo | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const load = async () => {
    setBusy(true); setError("");
    try {
      const response = await fetch("/v1/system/hardware");
      if (!response.ok) throw new Error("שגיאה בקריאת נתוני החומרה");
      setHw(await response.json());
    } catch (e) {
      setError(e instanceof Error ? e.message : "שגיאה");
    } finally {
      setBusy(false);
    }
  };

  useEffect(() => { void load(); }, []);

  const fmtMb = (mb?: number) => mb == null ? "—" : mb >= 1024 ? `${(mb / 1024).toFixed(1)} GB` : `${mb} MB`;

  const EngineRow = ({ name, status, label }: { name: string; status?: EngineStatus; label: string }) => (
    <div style={{ display: "flex", alignItems: "center", gap: 12, padding: "10px 0", borderBottom: "1px solid var(--border)" }}>
      {status?.available
        ? <CheckCircle size={16} style={{ color: "rgba(16,185,129,.9)", flexShrink: 0 }} />
        : <XCircle size={16} style={{ color: "rgba(239,68,68,.7)", flexShrink: 0 }} />}
      <div style={{ flex: 1 }}>
        <div style={{ fontWeight: 600, fontSize: 13 }}>{label}</div>
        {status?.version && <div style={{ fontSize: 11, opacity: 0.5 }}>גרסה {status.version}</div>}
        {status?.note && <div style={{ fontSize: 11, opacity: 0.5 }}>{status.note}</div>}
      </div>
      <span className={status?.available ? "engine-pill ready" : "engine-pill"} style={{ fontSize: 10 }}>
        {status?.available ? "מותקן" : "חסר"}
      </span>
    </div>
  );

  return (
    <div className="audio-workspace" dir="rtl">
      <div className="audio-engine-status">
        <div className="engine-status-icon"><Cpu size={19} /></div>
        <div>
          <strong>חומרה ומנועים מקומיים</strong>
          <span>GPU · CPU · FFmpeg · Piper · Faster-Whisper</span>
        </div>
        <button className="icon-button" onClick={() => void load()} disabled={busy} title="רענון">
          {busy ? <LoaderCircle className="spin" size={16} /> : <RefreshCw size={16} />}
        </button>
      </div>

      {error && <div className="ops-alert error" role="alert">{error}</div>}

      {hw && <>
        <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 12, marginBottom: 16 }}>
          <div className="audio-tool-card" style={{ padding: 16 }}>
            <div style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 12 }}>
              <Zap size={16} style={{ color: "rgba(16,185,129,.8)" }} />
              <strong style={{ fontSize: 13 }}>GPU</strong>
              <span className={hw.gpu.available ? "engine-pill ready" : "engine-pill"} style={{ fontSize: 10, marginRight: "auto" }}>
                {hw.gpu.available ? "DETECTED" : "NOT FOUND"}
              </span>
            </div>
            {hw.gpu.available ? <>
              <div style={{ fontSize: 13, marginBottom: 4 }}>{hw.gpu.name}</div>
              <div style={{ fontSize: 11, opacity: 0.5 }}>VRAM: {fmtMb(hw.gpu.vram_mb)}</div>
              {hw.gpu.cuda_version && <div style={{ fontSize: 11, opacity: 0.5 }}>CUDA {hw.gpu.cuda_version}</div>}
            </> : <div style={{ fontSize: 12, opacity: 0.5 }}>GPU לא זוהה. המנועים ירוצו על CPU.</div>}
          </div>

          <div className="audio-tool-card" style={{ padding: 16 }}>
            <div style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 12 }}>
              <Cpu size={16} style={{ color: "rgba(16,185,129,.8)" }} />
              <strong style={{ fontSize: 13 }}>CPU ו-RAM</strong>
            </div>
            <div style={{ fontSize: 13, marginBottom: 4 }}>{hw.cpu_cores} ליבות</div>
            <div style={{ fontSize: 11, opacity: 0.5 }}>RAM: {fmtMb(hw.ram_total_mb)}</div>
            <div style={{ fontSize: 11, opacity: 0.5, marginTop: 6 }}>
              מכשיר מומלץ לאינפרנס: <strong style={{ color: "rgba(16,185,129,.9)" }}>{hw.recommended_device.toUpperCase()}</strong>
            </div>
          </div>
        </div>

        <div className="audio-tool-card">
          <div className="audio-tool-heading">
            <div className="module-icon"><HardDrive size={19} /></div>
            <div>
              <span className="section-kicker">LOCAL ENGINES</span>
              <h2>מנועים מקומיים</h2>
              <p>מנועים שמותקנים על המחשב ואינם דורשים חיבור לענן.</p>
            </div>
          </div>
          <EngineRow name="ffmpeg" status={hw.engines.ffmpeg} label="FFmpeg — עיבוד ותמרול מדיה" />
          <EngineRow name="piper" status={hw.engines.piper} label="Piper TTS — קריינות עברית מקומית" />
          <EngineRow name="faster_whisper" status={hw.engines.faster_whisper} label="Faster-Whisper — תמלול מקומי" />

          {!hw.engines.ffmpeg?.available && (
            <div className="ops-alert error" style={{ marginTop: 12 }} role="note">
              FFmpeg לא מותקן. ללא FFmpeg, עיבוד אודיו ומדיה לא יעבדו.
              להתקנה: <code>winget install Gyan.FFmpeg</code> (Windows) או <code>apt install ffmpeg</code> (Linux)
            </div>
          )}
          {!hw.engines.piper?.available && (
            <div className="ops-alert" style={{ marginTop: 12 }} role="note">
              Piper TTS לא מותקן. קריינות עברית מקומית לא זמינה. ניתן להשתמש ב-OpenAI TTS כחלופה.
            </div>
          )}
        </div>
      </>}
    </div>
  );
}
