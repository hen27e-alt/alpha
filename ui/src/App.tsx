import { useEffect, useMemo, useState } from "react";
import type { FormEvent } from "react";
import OperationsPanel from "./OperationsPanel";
import AudioWorkspace from "./AudioWorkspace";
import AudioProcessingWorkspace from "./AudioProcessingWorkspace";
import ScriptWorkspace from "./ScriptWorkspace";
import HardwarePanel from "./HardwarePanel";
import StoryDayWorkspace from "./StoryDayWorkspace";
import AudioAnalysisWorkspace from "./AudioAnalysisWorkspace";
import AudioEffectsWorkspace from "./AudioEffectsWorkspace";
import RecordingPanel from "./RecordingPanel";
import VoiceProfilesWorkspace from "./VoiceProfilesWorkspace";
import AIDirectorWorkspace from "./AIDirectorWorkspace";
import BroadcastWorkspace from "./BroadcastWorkspace";
import EmotionWorkspace from "./EmotionWorkspace";
import MusicComposerWorkspace from "./MusicComposerWorkspace";
import VideoFactoryWorkspace from "./VideoFactoryWorkspace";
import ClientPortal from "./ClientPortal";
import MediaLibraryWorkspace from "./MediaLibraryWorkspace";
import JobsPanel from "./JobsPanel";
import {
  Activity, AudioLines, AudioWaveform, BarChart3, BookOpen, Boxes,
  CalendarDays, Check, ChevronLeft, CircleHelp, Clock3, Command,
  FileAudio, FolderKanban, Headphones, LayoutDashboard, Mic2,
  Music2, RadioTower, Settings2, ShieldCheck, Sliders, Sparkles, Users2,
  Heart, Film, UserCircle, Volume2, WandSparkles, Waves, Workflow, RefreshCw, LogOut
} from "lucide-react";

type Health = { status: string; service: string; version: string };
type Capability = { available: boolean; provider?: string; status?: string };
type Capabilities = Record<string, Capability>;

const nav = [
  { id: "overview", label: "מרכז שליטה", icon: LayoutDashboard, group: "ראשי" },
  { id: "voice", label: "אולפן קריינות ודיבוב", icon: Mic2, group: "יצירה" },
  { id: "audio", label: "מעבדת סאונד", icon: AudioWaveform, group: "יצירה" },
  { id: "effects", label: "אפקטים ואיקוליזציה", icon: Sliders, group: "יצירה" },
  { id: "transcription", label: "תמלול וכתוביות", icon: FileAudio, group: "יצירה" },
  { id: "analysis", label: "ניתוח אודיו", icon: BarChart3, group: "יצירה" },
  { id: "storyDay", label: "STORY DAY", icon: WandSparkles, group: "יצירה" },
  { id: "music", label: "מוזיקה וסאונד", icon: Music2, group: "יצירה" },
  { id: "radio", label: "רדיו ושידורים", icon: RadioTower, group: "הפקה" },
  { id: "podcast", label: "פודקאסטים", icon: Headphones, group: "הפקה" },
  { id: "projects", label: "פרויקטים והפקות", icon: FolderKanban, group: "ניהול" },
  { id: "departments", label: "מחלקות וצוותים", icon: Users2, group: "ניהול" },
  { id: "studios", label: "אולפנים וציוד", icon: Boxes, group: "ניהול" },
  { id: "schedule", label: "יומן והזמנות", icon: CalendarDays, group: "ניהול" },
  { id: "voiceProfiles", label: "פרופילי קול", icon: UserCircle, group: "יצירה" },
  { id: "aiDirector", label: "AI Director", icon: Sparkles, group: "יצירה" },
  { id: "broadcast", label: "שידור רדיו", icon: RadioTower, group: "הפקה" },
  { id: "emotion", label: "ניתוח רגש", icon: Heart, group: "יצירה" },
  { id: "musicComposer", label: "מלחין AI", icon: Music2, group: "יצירה" },
  { id: "videoFactory", label: "מפעל וידאו", icon: Film, group: "הפקה" },
  { id: "clientPortal", label: "פורטל לקוחות", icon: Users2, group: "ניהול" },
  { id: "settings", label: "הגדרות מערכת", icon: Settings2, group: "מערכת" }
];

const moduleCopy: Record<string, { title: string; subtitle: string; icon: typeof Mic2; items: string[] }> = {
  voice: { title: "אולפן קריינות ודיבוב", subtitle: "סביבת עבודה לקולות, טקסטים, דמויות, הקלטות וגרסאות.", icon: Mic2, items: ["יצירת קריינות מטקסט", "ניהול קולות מורשים ופרופילי דיבור", "בימוי קולי: קצב, רגש והגייה", "דיבוב וסנכרון מול תזמון מקור"] },
  audio: { title: "מעבדת סאונד", subtitle: "כלי עיבוד מקצועיים למסלולי אודיו ולחומרי גלם.", icon: Waves, items: ["ניקוי רעשים והדהוד", "הפרדת ערוצים ומקורות", "מיקס, EQ ומאסטרינג", "ניתוח עוצמה, שקטים וקטעים"] },
  transcription: { title: "תמלול וכתוביות", subtitle: "מתמלול ראשוני ועד כתוביות מתוזמנות ומוכנות למסירה.", icon: FileAudio, items: ["תמלול עברית ואנגלית", "זיהוי דוברים ותיקון ידני", "יישור מילים לזמן", "ייצוא SRT, VTT וכתוביות לפרויקטים"] },
  music: { title: "מוזיקה וסאונד", subtitle: "ניהול נכסי מוזיקה, יצירה, ספריות ואפקטים קוליים.", icon: Music2, items: ["ספריית מוזיקה ואפקטים", "ניתוח קצב, BPM ומאפייני אודיו", "יצירת סאונד באמצעות מודלים", "רישוי, מקור וזכויות שימוש"] },
  radio: { title: "רדיו ושידורים", subtitle: "תכנון תחנות, לוחות שידור, פלייליסטים ואוטומציה.", icon: RadioTower, items: ["ניהול תחנות וערוצים", "לוחות שידור ופלייליסטים", "רצף שידור וגיבוי אוטומטי", "ניטור זרם ושידור חי"] },
  podcast: { title: "פודקאסטים", subtitle: "הפקה, עריכה, אישורים, פרסום והפצה.", icon: Headphones, items: ["ניהול סדרות ופרקים", "תכנון הקלטות ומשתתפים", "עריכה, תמלול ופתיחים", "הפצה ונתוני האזנה"] },
  projects: { title: "פרויקטים והפקות", subtitle: "ניהול כל תהליך ההפקה מהבריף ועד למסירה.", icon: FolderKanban, items: ["בריפים ותסריטים", "משימות, אחריות ולוחות זמנים", "גרסאות, הערות ואישורים", "תקציב, זכויות ותוצרים"] },
  departments: { title: "מחלקות וצוותים", subtitle: "מבנה ארגוני, תפקידים, עומסים ואחריות מקצועית.", icon: Users2, items: ["הנהלה ותפעול", "קריינות, דיבוב ומשחק קולי", "הקלטה, עריכה ועיצוב סאונד", "מוזיקה, רדיו, פודקאסט והפצה"] },
  studios: { title: "אולפנים וציוד", subtitle: "ניהול חדרים, ציוד, זמינות ותחזוקה.", icon: Boxes, items: ["חדרי הקלטה וחדרי בקרה", "מיקרופונים, מיקסרים וממשקי קול", "השאלת ציוד והחזרתו", "תחזוקה, תקלות וכיול"] },
  schedule: { title: "יומן והזמנות", subtitle: "תיאום חדרים, צוותים, קריינים וסשנים.", icon: CalendarDays, items: ["יומן אולפנים", "הזמנת סשנים", "זמינות צוות וכישרונות", "התראות, אישורים ושינויים"] },
  settings: { title: "הגדרות מערכת", subtitle: "חיבור מנועים, אבטחה, אחסון ותשתיות.", icon: Settings2, items: ["ספקי AI ומנועים מקומיים", "אחסון, תורים ומשימות", "הרשאות, מפתחות וגיבויים", "חיבור NEXUS דרך API מאובטח"] }
};

export default function App() {
  const [active, setActive] = useState("overview");
  const [health, setHealth] = useState<Health | null>(null);
  const [capabilities, setCapabilities] = useState<Capabilities>({});
  const [apiState, setApiState] = useState<"loading" | "online" | "offline">("loading");
  const [authState, setAuthState] = useState<"checking" | "ready" | "required">("checking");
  const [accessToken, setAccessToken] = useState("");
  const [authError, setAuthError] = useState("");

  const loadDashboard = async () => {
    const [h, c] = await Promise.all([
      fetch("/health").then(r => { if (!r.ok) throw new Error("health"); return r.json(); }),
      fetch("/v1/capabilities").then(r => { if (!r.ok) throw new Error("capabilities"); return r.json(); })
    ]);
    setHealth(h);
    setCapabilities(c.capabilities ?? {});
    setApiState("online");
  };

  useEffect(() => {
    let alive = true;
    const load = async () => {
      try {
        const response = await fetch("/auth/status");
        if (!response.ok) throw new Error("auth_status");
        const auth = await response.json();
        if (!alive) return;
        if (auth.configuration_error || (auth.auth_required && !auth.authenticated)) {
          if (auth.configuration_error) setAuthError("ALPHA מוגדרת בסביבת Production אך ALPHA_API_TOKEN לא הוגדר בשרת.");
          setAuthState("required");
          setApiState("offline");
          return;
        }
        await loadDashboard();
        if (alive) setAuthState("ready");
      } catch {
        if (alive) {
          setApiState("offline");
          setAuthState("required");
          setAuthError("לא ניתן להתחבר לשירות ALPHA. בדוק שהשרת פועל.");
        }
      }
    };
    void load();
    return () => { alive = false; };
  }, []);

  const signOut = async () => {
    try {
      const response = await fetch("/auth/logout", { method: "POST" });
      if (!response.ok) throw new Error("logout");
      const statusResponse = await fetch("/auth/status");
      if (!statusResponse.ok) throw new Error("auth_status");
      const status = await statusResponse.json();
      setAccessToken("");
      setAuthError(status.auth_required ? "התנתקת בהצלחה. אפשר להתחבר מחדש." : "");
      if (status.auth_required) {
        setAuthState("required");
        setApiState("offline");
        setHealth(null);
        setCapabilities({});
      } else {
        await loadDashboard();
        setAuthState("ready");
      }
    } catch {
      setAuthError("לא ניתן להשלים את ההתנתקות. נסה שוב.");
    }
  };

  const signIn = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setAuthError("");
    try {
      const response = await fetch("/auth/session", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ token: accessToken })
      });
      const payload = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(payload?.detail?.message ?? "ההתחברות נכשלה");
      setAccessToken("");
      await loadDashboard();
      setAuthState("ready");
    } catch (error) {
      setAuthError(error instanceof Error ? error.message : "ההתחברות נכשלה");
    }
  };

  const groups = useMemo(() => [...new Set(nav.map(n => n.group))], []);
  const transcription = capabilities["audio.transcription"];
  const speech = capabilities["audio.speech"];
  const activeModule = moduleCopy[active];
  const ActiveIcon = activeModule?.icon;

  if (authState === "checking") {
    return <div className="auth-screen" dir="rtl"><div className="auth-card"><div className="brand-mark"><AudioLines size={28}/></div><div className="brand-name">ALPHA</div><p>מתחבר לסביבת העבודה...</p></div></div>;
  }

  if (authState === "required") {
    return <div className="auth-screen" dir="rtl"><form className="auth-card" onSubmit={signIn}>
      <div className="brand-mark"><AudioLines size={28}/></div>
      <div className="brand-name">ALPHA</div>
      <span className="section-kicker">SECURE STUDIO ACCESS</span>
      <h1>כניסה לאולפן</h1>
      <p>הזן את מפתח הגישה של ALPHA כדי לפתוח את סביבת העבודה המאובטחת.</p>
      <label htmlFor="alpha-token">מפתח גישה</label>
      <input id="alpha-token" type="password" autoComplete="current-password" value={accessToken} onChange={e => setAccessToken(e.target.value)} placeholder="ALPHA API Token" required />
      {authError && <div className="ops-alert error" role="alert">{authError}</div>}
      <button className="ops-primary" type="submit" disabled={!accessToken.trim()}>כניסה מאובטחת <ShieldCheck size={16}/></button>
    </form></div>;
  }

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-mark"><AudioLines size={25} strokeWidth={1.8} /></div>
          <div><div className="brand-name">ALPHA<span>®</span></div><div className="brand-caption">AUDIO INTELLIGENCE</div></div>
        </div>
        <div className="workspace-switch"><div className="workspace-avatar">A</div><div className="workspace-meta"><strong>Alpha Production</strong><span>סביבת עבודה ראשית</span></div><ChevronLeft size={15}/></div>
        <nav className="main-nav">
          {groups.map(group => <div className="nav-group" key={group}>
            <div className="nav-label">{group}</div>
            {nav.filter(n => n.group === group).map(item => {
              const Icon = item.icon;
              return <button key={item.id} className={`nav-item ${active === item.id ? "active" : ""}`} aria-current={active === item.id ? "page" : undefined} onClick={() => setActive(item.id)}>
                <Icon size={17} strokeWidth={1.8}/><span>{item.label}</span>{active === item.id && <span className="active-dot"/>}
              </button>;
            })}
          </div>)}
        </nav>
        <div className="sidebar-bottom">
          <button className="support-link" type="button" onClick={() => setActive("settings")}><CircleHelp size={16}/><span>הגדרות, חיבורים ותיעוד</span></button>
          <div className="user-card"><div className="user-avatar">A</div><div className="user-meta"><strong>סביבת ALPHA</strong><span>חיבור מאובטח</span></div><button className="user-logout" type="button" onClick={() => void signOut()} aria-label="התנתקות" title="התנתקות"><LogOut size={16}/></button></div>
        </div>
      </aside>

      <main className="main-area">
        <header className="topbar">
          <div className="breadcrumbs"><span>ALPHA</span><span className="crumb-sep">/</span><strong>{active === "overview" ? "מרכז שליטה" : activeModule?.title}</strong></div>
          <div className="top-actions"><div className={`system-status ${apiState}`}><span className="status-pulse"/>{apiState === "online" ? "השרת מחובר" : apiState === "offline" ? "השרת לא מחובר" : "בודק חיבור"}</div><button className="icon-button" type="button" aria-label="רענון מצב המערכת" title="רענון מצב המערכת" onClick={() => { void loadDashboard().catch(() => setApiState("offline")); }}><RefreshCw size={16}/></button><button className="icon-button" type="button" aria-label="הגדרות ועזרה" title="הגדרות ועזרה" onClick={() => setActive("settings")}><CircleHelp size={17}/></button><button className="icon-button" type="button" aria-label="התנתקות" title="התנתקות" onClick={() => void signOut()}><LogOut size={16}/></button></div>
        </header>

        <div className="content">
          {active === "overview" ? <>
            <section className="hero">
              <div className="hero-copy"><div className="eyebrow"><Sparkles size={14}/> THE CREATIVE AUDIO PLATFORM</div><h1>האולפן שלך.<br/><span>במקום אחד.</span></h1><p>מרכז הפקה מקצועי לקריינות, תמלול, הקלטות וניהול אולפן — עם מנועים ויכולות שמוצגים לפי מצבם בפועל.</p><div className="hero-meta"><span><ShieldCheck size={14}/> Local-first architecture</span><span><Workflow size={14}/> Modular AI engines</span><span><Command size={14}/> NEXUS-ready API</span></div><div className="hero-actions"><button className="hero-action primary" type="button" onClick={() => setActive("voice")}><Mic2 size={16}/> יצירת קריינות</button><button className="hero-action" type="button" onClick={() => setActive("transcription")}><FileAudio size={16}/> תמלול קובץ</button><button className="hero-action" type="button" onClick={() => setActive("projects")}><FolderKanban size={16}/> ניהול הפקות</button></div></div>
              <div className="hero-art"><div className="orb orb-one"/><div className="orb orb-two"/><div className="wave-ring ring-one"/><div className="wave-ring ring-two"/><div className="hero-core"><AudioWaveform size={54} strokeWidth={1.1}/><span>ALPHA</span></div><div className="floating-chip chip-a"><Mic2 size={15}/> VOICE</div><div className="floating-chip chip-b"><Waves size={15}/> AUDIO</div><div className="floating-chip chip-c"><RadioTower size={15}/> LIVE</div></div>
            </section>

            <div className="section-heading"><div><div className="section-kicker">SYSTEM OVERVIEW</div><h2>מצב המערכת</h2></div><div className="updated-label"><Clock3 size={14}/> נתונים חיים מהשרת</div></div>
            <section className="status-grid">
              <div className="status-card"><div className="card-top"><span>שירות ALPHA</span><Activity size={17}/></div><div className="status-value">{apiState === "online" ? "פעיל" : apiState === "offline" ? "לא זמין" : "בודק..."}</div><div className="status-foot">{health ? `גרסה ${health.version}` : "ממתין לתשובת השרת"}</div></div>
              <div className="status-card"><div className="card-top"><span>תמלול דיבור</span><FileAudio size={17}/></div><div className="status-value">{transcription?.available ? "מוגדר" : "לא מוגדר"}</div><div className="status-foot">{transcription?.provider ?? "מנוע תמלול טרם חובר"}</div></div>
              <div className="status-card"><div className="card-top"><span>יצירת דיבור</span><Volume2 size={17}/></div><div className="status-value">{speech?.available ? "מוגדר" : "לא מוגדר"}</div><div className="status-foot">{speech?.provider ?? "מנוע קריינות טרם חובר"}</div></div>
              <div className="status-card"><div className="card-top"><span>ממשק שפה</span><BookOpen size={17}/></div><div className="status-value">עברית · RTL</div><div className="status-foot">ממשק ראשי בעברית</div></div>
              <div className="status-card" style={{ cursor: "pointer" }} onClick={() => setActive("audio")}><div className="card-top"><span>עיבוד אודיו</span><AudioWaveform size={17}/></div><div className="status-value">{capabilities["audio.processing"]?.available ? "זמין" : "FFmpeg"}</div><div className="status-foot">ניקוי · נרמול · המרה</div></div>
              <div className="status-card" style={{ cursor: "pointer" }} onClick={() => setActive("voice")}><div className="card-top"><span>כתיבת תסריטים</span><Sparkles size={17}/></div><div className="status-value">{capabilities["script.generation"]?.available !== false ? "AI Writer" : "לא זמין"}</div><div className="status-foot">קריינות · פודקאסט · רדיו</div></div>
            </section>

            <div className="section-heading modules-heading"><div><div className="section-kicker">PRODUCTION WORKSPACES</div><h2>סביבות העבודה</h2></div><span className="muted-count">11 סביבות עבודה</span></div>
            <section className="module-grid">
              {nav.filter(n => n.id !== "overview").map((item, i) => {const Icon = item.icon; return <button className="module-card" key={item.id} onClick={() => setActive(item.id)}><div className="module-icon"><Icon size={19}/></div><div className="module-info"><strong>{item.label}</strong><span>{item.id === "voice" ? (speech?.available ? `מנוע פעיל · ${speech.provider ?? ""}` : "מנוע קריינות לא מוגדר") : item.id === "transcription" ? (transcription?.available ? `מנוע פעיל · ${transcription.provider ?? ""}` : "מנוע תמלול לא מוגדר") : ["departments", "studios", "schedule", "projects"].includes(item.id) ? "ניהול נתונים דרך API" : "בתכנון · עדיין לא זמין"}</span></div><ChevronLeft size={16} className="module-arrow"/></button>;})}
            </section>
            <footer className="footer-note"><span className="footer-mark"><AudioLines size={15}/></span><span>ALPHA is an independent production system. NEXUS connects through a versioned API.</span><span className="build-label">FOUNDATION BUILD</span></footer>
          </> : <section className="module-view">
            <div className="module-view-head"><div className="module-icon large">{ActiveIcon && <ActiveIcon size={24}/>}</div><div><div className="section-kicker">ALPHA WORKSPACE</div><h1>{activeModule?.title}</h1><p>{activeModule?.subtitle}</p></div></div>
            {["voice", "transcription"].includes(active) ? <AudioWorkspace workspace={active as "voice" | "transcription"} /> :
             active === "audio" ? <AudioProcessingWorkspace /> :
             active === "effects" ? <AudioEffectsWorkspace /> :
             active === "analysis" ? <AudioAnalysisWorkspace /> :
             active === "storyDay" ? <StoryDayWorkspace /> :
             ["podcast", "radio", "music"].includes(active) ? <ScriptWorkspace /> :
             active === "settings" ? <HardwarePanel /> :
             active === "voiceProfiles" ? <VoiceProfilesWorkspace /> :
             active === "aiDirector" ? <AIDirectorWorkspace /> :
             active === "broadcast" ? <BroadcastWorkspace /> :
             active === "emotion" ? <EmotionWorkspace /> :
             active === "musicComposer" ? <MusicComposerWorkspace /> :
             active === "videoFactory" ? <VideoFactoryWorkspace /> :
             active === "clientPortal" ? <ClientPortal /> :
             active === "library" ? <MediaLibraryWorkspace /> :
             active === "jobs" ? <JobsPanel /> :
             ["departments", "studios", "schedule", "projects"].includes(active) ? <><OperationsPanel workspace={active} />{active === "projects" && <RecordingPanel />}</> : <>
              <div className="workspace-banner"><div className="banner-icon"><WandSparkles size={22}/></div><div><strong>סביבת העבודה בתהליך חיבור למנועים</strong><span>הרכיבים מוצגים כמפת יכולות. פעולות יופעלו רק לאחר חיבור מנוע ובדיקת תקינות.</span></div><span className="planned-tag">בפיתוח</span></div>
              <div className="section-heading"><div><div className="section-kicker">WORKSPACE COMPONENTS</div><h2>רכיבי הסביבה</h2></div></div>
              <div className="feature-list">{activeModule?.items.map((item, i) => <div className="feature-row" key={item}><div className="feature-number">{String(i + 1).padStart(2, "0")}</div><span>{item}</span><span className="feature-state">בתכנון</span></div>)}</div>
            </>}
            <button className="back-button" onClick={() => setActive("overview")}><ChevronLeft size={16}/> חזרה למרכז השליטה</button>
          </section>}
        </div>
      </main>
    </div>
  );
}