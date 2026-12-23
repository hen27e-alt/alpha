"""Tests for the new production engines: FFmpeg, subtitle, hardware, diarization."""
from __future__ import annotations

import pytest


class TestSubtitleEngine:
    def test_srt_format(self) -> None:
        from alpha_engine.subtitle import segments_to_srt
        segments = [
            {"start": 0.0, "end": 2.5, "text": "שלום עולם"},
            {"start": 3.0, "end": 5.0, "text": "Hello world"},
        ]
        srt = segments_to_srt(segments)
        assert "00:00:00,000 --> 00:00:02,500" in srt
        assert "שלום עולם" in srt
        assert "Hello world" in srt

    def test_vtt_format(self) -> None:
        from alpha_engine.subtitle import segments_to_vtt
        segments = [{"start": 0.0, "end": 1.0, "text": "test"}]
        vtt = segments_to_vtt(segments, title="Episode 1")
        assert vtt.startswith("WEBVTT")
        assert "00:00:00.000 --> 00:00:01.000" in vtt
        assert "NOTE Episode 1" in vtt

    def test_json_format(self) -> None:
        import json
        from alpha_engine.subtitle import build_subtitles
        segments = [{"start": 0.0, "end": 1.0, "text": "hi", "speaker": "A"}]
        result = build_subtitles(segments, "json", split=False)
        parsed = json.loads(result)
        assert parsed[0]["speaker"] == "A"

    def test_split_long_segments(self) -> None:
        from alpha_engine.subtitle import split_long_segments
        long_text = "word " * 30
        segments = [{"start": 0.0, "end": 20.0, "text": long_text.strip()}]
        result = split_long_segments(segments, max_chars=80)
        assert len(result) > 1
        # All segments within time bounds
        for seg in result:
            assert seg["start"] >= 0.0
            assert seg["end"] <= 20.0

    def test_speaker_label_in_srt(self) -> None:
        from alpha_engine.subtitle import segments_to_srt
        segments = [{"start": 0.0, "end": 2.0, "text": "hi", "speaker": "דן"}]
        srt = segments_to_srt(segments)
        assert "[דן]" in srt

    def test_empty_segments_return_empty_string(self) -> None:
        from alpha_engine.subtitle import segments_to_srt, segments_to_vtt
        assert segments_to_srt([]).strip() == ""
        vtt = segments_to_vtt([])
        assert vtt.startswith("WEBVTT")


class TestFFmpegEngine:
    def test_ffmpeg_unavailable_raises_correct_error(self, monkeypatch) -> None:
        import shutil
        from alpha_engine import ffmpeg_engine
        monkeypatch.setattr(shutil, "which", lambda cmd: None)
        # Clear any cached detection
        monkeypatch.setattr(ffmpeg_engine, "_FFMPEG", "ffmpeg_does_not_exist_12345")
        from alpha_engine.ffmpeg_engine import FFmpegUnavailable, _require_ffmpeg
        with pytest.raises(FFmpegUnavailable):
            _require_ffmpeg()

    def test_is_available_returns_bool(self) -> None:
        from alpha_engine.ffmpeg_engine import is_available
        result = is_available()
        assert isinstance(result, bool)

    def test_srt_timestamp_format(self) -> None:
        from alpha_engine.subtitle import _ts_srt
        assert _ts_srt(3661.5) == "01:01:01,500"
        assert _ts_srt(0.0) == "00:00:00,000"
        assert _ts_srt(90.123) == "00:01:30,123"

    def test_vtt_timestamp_uses_dot(self) -> None:
        from alpha_engine.subtitle import _ts_vtt
        assert "." in _ts_vtt(1.5)
        assert "," not in _ts_vtt(1.5)


class TestHardwareDetection:
    def test_detect_returns_expected_keys(self) -> None:
        from alpha_engine.hardware import detect
        info = detect()
        assert "os" in info
        assert "cpu" in info
        assert "gpu" in info
        assert "tools" in info
        assert "recommended_device" in info

    def test_recommended_device_is_valid(self) -> None:
        from alpha_engine.hardware import detect
        device = detect()["recommended_device"]
        assert device in ("cuda", "cpu")

    def test_engine_status_returns_ffmpeg_key(self) -> None:
        from alpha_engine.hardware import engine_status
        status = engine_status()
        assert "ffmpeg" in status
        assert isinstance(status["ffmpeg"]["available"], bool)


class TestDiarizationFallback:
    def test_heuristic_diarizer_returns_segments(self) -> None:
        """Test that the heuristic fallback works without pyannote installed."""
        import wave, io, struct, math
        from alpha_engine.diarization import _heuristic_diarize
        from alpha_engine.ffmpeg_engine import is_available

        if not is_available():
            pytest.skip("FFmpeg required to convert audio for diarization")

        # Build a 2-second silent WAV in memory
        sample_rate = 16000
        duration = 2
        num_samples = sample_rate * duration
        wav_buf = io.BytesIO()
        with wave.open(wav_buf, "w") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(sample_rate)
            wf.writeframes(struct.pack(f"<{num_samples}h", *([0] * num_samples)))
        wav_bytes = wav_buf.getvalue()
        segments = _heuristic_diarize(wav_bytes)
        assert isinstance(segments, list)

    def test_merge_transcript_with_speakers(self) -> None:
        from alpha_engine.diarization import merge_transcript_with_speakers
        transcript = [
            {"start": 0.0, "end": 2.0, "text": "hi"},
            {"start": 5.0, "end": 7.0, "text": "bye"},
        ]
        speakers = [
            {"start": 0.0, "end": 3.0, "speaker": "SPEAKER_A"},
            {"start": 4.0, "end": 8.0, "speaker": "SPEAKER_B"},
        ]
        result = merge_transcript_with_speakers(transcript, speakers)
        assert result[0]["speaker"] == "SPEAKER_A"
        assert result[1]["speaker"] == "SPEAKER_B"

    def test_merge_unmatched_speaker_is_none(self) -> None:
        from alpha_engine.diarization import merge_transcript_with_speakers
        transcript = [{"start": 100.0, "end": 102.0, "text": "orphan"}]
        result = merge_transcript_with_speakers(transcript, [])
        assert result[0]["speaker"] is None
