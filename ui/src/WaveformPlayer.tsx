import { useEffect, useRef, useState } from "react";
import WaveSurfer from "wavesurfer.js";

interface WaveformPlayerProps {
  audioBlob?: Blob | null;
  audioUrl?: string;
  segments?: Array<{ start: number; end: number; text: string; speaker?: string }>;
}

export default function WaveformPlayer({ audioBlob, audioUrl, segments = [] }: WaveformPlayerProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const wavesurferRef = useRef<WaveSurfer | null>(null);
  const [playing, setPlaying] = useState(false);
  const [currentTime, setCurrentTime] = useState(0);
  const [duration, setDuration] = useState(0);
  const [ready, setReady] = useState(false);
  const [activeSegment, setActiveSegment] = useState<number>(-1);

  useEffect(() => {
    if (!containerRef.current) return;

    wavesurferRef.current?.destroy();
    setReady(false);
    setPlaying(false);
    setCurrentTime(0);
    setDuration(0);

    const ws = WaveSurfer.create({
      container: containerRef.current,
      waveColor: "#3a3a4a",
      progressColor: "#7b5ea7",
      cursorColor: "#a78bfa",
      height: 72,
      barWidth: 2,
      barGap: 1,
      barRadius: 2,
      normalize: true,
      interact: true,
    });

    ws.on("ready", () => {
      setDuration(ws.getDuration());
      setReady(true);
    });

    ws.on("audioprocess", (t: number) => {
      setCurrentTime(t);
      const idx = segments.findIndex((s) => t >= s.start && t <= s.end);
      setActiveSegment(idx);
    });

    ws.on("play", () => setPlaying(true));
    ws.on("pause", () => setPlaying(false));
    ws.on("finish", () => { setPlaying(false); setCurrentTime(0); });

    if (audioBlob) {
      ws.loadBlob(audioBlob);
    } else if (audioUrl) {
      ws.load(audioUrl);
    }

    wavesurferRef.current = ws;
    return () => { ws.destroy(); };
  }, [audioBlob, audioUrl]);

  const toggle = () => wavesurferRef.current?.playPause();

  const seekTo = (start: number) => {
    if (!wavesurferRef.current || !duration) return;
    wavesurferRef.current.seekTo(start / duration);
    wavesurferRef.current.play();
  };

  const fmt = (s: number) => {
    const m = Math.floor(s / 60);
    const sec = Math.floor(s % 60);
    return `${m}:${sec.toString().padStart(2, "0")}`;
  };

  const speakerColor = (speaker?: string) => {
    const colors = ["#7b5ea7", "#5ea77b", "#a75e5e", "#5e8ca7", "#a7935e"];
    if (!speaker) return colors[0];
    const idx = parseInt(speaker.replace(/\D/g, "") || "0", 10) % colors.length;
    return colors[idx];
  };

  return (
    <div className="waveform-player">
      <div ref={containerRef} className="waveform-canvas" />

      <div className="waveform-controls">
        <button
          className="btn btn-primary"
          onClick={toggle}
          disabled={!ready}
        >
          {playing ? "⏸" : "▶"}
        </button>
        <span className="waveform-time">
          {fmt(currentTime)} / {fmt(duration)}
        </span>
      </div>

      {segments.length > 0 && (
        <div className="waveform-segments">
          {segments.map((seg, i) => (
            <div
              key={i}
              className={`waveform-segment${activeSegment === i ? " active" : ""}`}
              onClick={() => seekTo(seg.start)}
            >
              {seg.speaker && (
                <span
                  className="segment-speaker"
                  style={{ borderColor: speakerColor(seg.speaker), color: speakerColor(seg.speaker) }}
                >
                  {seg.speaker}
                </span>
              )}
              <span className="segment-time">{fmt(seg.start)}</span>
              <span className="segment-text">{seg.text}</span>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
