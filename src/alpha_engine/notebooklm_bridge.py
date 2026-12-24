"""R-4: NotebookLM Bridge — export audio production assets as NotebookLM-ready packages."""
from __future__ import annotations
import io, json, zipfile
from dataclasses import dataclass
from typing import Optional


@dataclass
class NotebookPackage:
    zip_bytes: bytes
    filename: str
    file_count: int
    summary: str


def export_for_notebooklm(
    title: str,
    transcript: Optional[str] = None,
    script: Optional[str] = None,
    subtitles_srt: Optional[str] = None,
    metadata: Optional[dict] = None,
    notes: str = "",
) -> NotebookPackage:
    buf = io.BytesIO()
    count = 0
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        readme = f"# {title}\nNotebookLM Export from ALPHA\n\n"
        if metadata:
            readme += "## Metadata\n"
            for k, v in metadata.items():
                readme += f"- **{k}**: {v}\n"
        if notes:
            readme += f"\n## Notes\n{notes}\n"
        zf.writestr("README.md", readme)
        count += 1

        if transcript:
            zf.writestr("transcript.txt", transcript)
            count += 1
        if script:
            zf.writestr("script.txt", script)
            count += 1
        if subtitles_srt:
            zf.writestr("subtitles.srt", subtitles_srt)
            count += 1
        if metadata:
            zf.writestr("metadata.json", json.dumps(metadata, ensure_ascii=False, indent=2))
            count += 1

        combined = f"# {title}\n\n"
        if metadata:
            combined += "METADATA\n" + "\n".join(f"{k}: {v}" for k, v in metadata.items()) + "\n\n"
        if script:
            combined += "SCRIPT\n\n" + script + "\n\n"
        if transcript:
            combined += "TRANSCRIPT\n\n" + transcript + "\n\n"
        zf.writestr("notebooklm_source.txt", combined)
        count += 1

    slug = title.replace(" ", "_").replace("/", "-")[:40]
    parts = [x for x in ["transcript" if transcript else "", "script" if script else "",
                          "subtitles" if subtitles_srt else ""] if x]
    return NotebookPackage(
        zip_bytes=buf.getvalue(),
        filename=f"alpha_export_{slug}.zip",
        file_count=count,
        summary=f"Exported {count} files for NotebookLM: {', '.join(parts) if parts else 'package only'}",
    )
