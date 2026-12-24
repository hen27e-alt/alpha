# ALPHA — License and Compliance Audit
**Date:** 2026-12-23  
**Purpose:** Identify license obligations, commercial restrictions, and attribution requirements for all 20 evaluated repositories

---

## License Classification

| License | Type | Commercial use | Modification | Distribution | Copyleft |
|---------|------|---------------|--------------|-------------|---------|
| MIT | Permissive | ✅ Free | ✅ Free | ✅ Free | ❌ None |
| BSD-3-Clause | Permissive | ✅ Free | ✅ Free | ✅ Free | ❌ None |
| BSD-4-Clause | Permissive+ | ✅ Free | ✅ Free | ✅ Free | ❌ None — but advertising clause |
| ISC | Permissive | ✅ Free | ✅ Free | ✅ Free | ❌ None |
| Apache-2.0 | Permissive | ✅ Free | ✅ Free | ✅ Free | ❌ None — patent grant |
| MPL-2.0 | Weak copyleft | ✅ Free | File-level | ✅ Free | File-level only |
| LGPL-2.1 | Weak copyleft | ✅ Free | ✅ Free (dynamic link) | ✅ Free | Library files only |
| GPL-2.0 | Strong copyleft | ✅ via subprocess | ❌ in codebase | Modified must be GPL | Entire program |
| GPL-3.0 | Strong copyleft | ✅ via subprocess | ❌ in codebase | Modified must be GPL | Entire program |
| Remotion License | Proprietary | ⚠️ Restricted | ❌ | ❌ | N/A |

---

## Per-Repository License Analysis

### 1. FFmpeg
**License:** LGPL-2.1 (libraries) / GPL-2.0 (some components and binary)  
**ALPHA integration method:** Subprocess call to `ffmpeg` binary  
**Obligation:** None when calling as external binary. If ALPHA linked `libavcodec` dynamically, LGPL requires publishing the linked versions. ALPHA does not link — subprocess only.  
**Commercial implication:** None.  
**Attribution required:** No, for subprocess usage.  
**Decision:** ✅ Safe to use as subprocess.

---

### 2. Audacity
**License:** GPL-2.0  
**ALPHA integration method:** Study only — no code imported  
**Obligation:** None — no code relationship.  
**Commercial implication:** None.  
**Decision:** ✅ Safe — study only.

---

### 3. Ardour
**License:** GPL-2.0  
**ALPHA integration method:** Study only  
**Decision:** ✅ Safe — study only.

---

### 4. wavesurfer.js
**License:** BSD-3-Clause  
**ALPHA integration method:** `npm install wavesurfer.js` — bundled into ALPHA frontend  
**Obligation:**  
- Include copyright notice and BSD-3-Clause text in distributed binary or documentation.  
- Do not use project name for endorsement.  
**Commercial implication:** None.  
**Attribution:** Include in `NOTICES.md` or `about` screen: `wavesurfer.js © 2012–present Alexey Katspaugh et al. BSD-3-Clause.`  
**Decision:** ✅ Safe. Add attribution to NOTICES.

---

### 5. Spotify Pedalboard
**License:** GPL-3.0  
**ALPHA integration method:** Proposed as `pip install pedalboard`  
**Obligation:** If imported into ALPHA's Python process, **ALPHA's entire backend must be GPL-3.0.** This means:  
- All ALPHA source code must be published under GPL-3.0.  
- Any commercial version of ALPHA must carry GPL-3.0 terms.  
- Cannot distribute ALPHA as proprietary software if Pedalboard is linked.  
**Commercial implication:** 🔴 High risk. Blocks proprietary commercialization.  
**Decision:** ❌ Do not import. Implement equivalent effects via FFmpeg filters (LGPL-safe). Re-evaluate only if ALPHA commits to GPL-3.0 permanently.

---

### 6. librosa
**License:** ISC  
**ALPHA integration method:** `pip install librosa` — optional dependency  
**Obligation:** Include copyright notice.  
**Commercial implication:** None.  
**Attribution:** `librosa © Brian McFee et al. ISC License.`  
**Decision:** ✅ Safe. Add to optional `[analysis]` extras.

---

### 7. faster-whisper
**License:** MIT  
**ALPHA integration method:** Already integrated as `pip install faster-whisper`  
**Obligation:** Include MIT license text.  
**Commercial implication:** None.  
**Attribution:** Already in `pyproject.toml` dependencies. Add to NOTICES.  
**Decision:** ✅ Safe.

---

### 8. WhisperX
**License:** BSD-4-Clause ("original BSD" / "old BSD")  
**ALPHA integration method:** Optional `pip install whisperx`  
**Obligation:**  
- BSD-4-Clause includes the **advertising clause**: "All advertising materials mentioning features or use of this software must display the following acknowledgement: This product includes software developed by Max Bain."  
- In practice, this clause is rarely enforced but legally present.  
- Include in product documentation and any marketing materials.  
**Commercial implication:** Low. The advertising clause creates a documentation obligation, not a code-sharing obligation.  
**Attribution:** Add to NOTICES: `WhisperX © Max Bain. BSD-4-Clause.`  
**Decision:** ✅ Acceptable with attribution. Use as optional dependency.

---

### 9. pyannote.audio
**License:** MIT  
**ALPHA integration method:** Optional `pip install pyannote.audio` — already in `pyproject.toml`  
**Model license:** pyannote models on Hugging Face require accepting additional **gating terms** (not open). Commercial production use is permitted under these terms but requires:  
- Creating a Hugging Face account  
- Accepting model-specific terms at `pyannote/speaker-diarization-3.1`  
- Not redistributing model weights  
**Commercial implication:** None for production use. Cannot redistribute model weights.  
**Decision:** ✅ Safe. Document HuggingFace terms acceptance in setup instructions.

---

### 10. whisper.cpp
**License:** MIT  
**ALPHA integration method:** Network service — ALPHA calls a local whisper.cpp HTTP server  
**Obligation:** Include MIT license in documentation if redistributing whisper.cpp.  
**Commercial implication:** None. ALPHA does not ship whisper.cpp — users install it themselves.  
**Decision:** ✅ Safe.

---

### 11. Coqui TTS
**License:** MPL-2.0  
**ALPHA integration method:** Vendor (copy) XTTS inference code into ALPHA codebase  
**Obligation:**  
- MPL-2.0 is **file-level copyleft**: any file that is a modified version of a Coqui TTS file must be published under MPL-2.0.  
- ALPHA files that call the vendored Coqui code are NOT affected — they can remain proprietary.  
- Must make the vendored (and any modified) Coqui files available.  
**Commercial implication:** Medium. The specific vendored files must be open-sourced. ALPHA's own code remains proprietary.  
**Practical approach:** Create a `src/alpha_engine/vendors/xtts/` directory. Add an MPL-2.0 header to those files. Document clearly that these files are MPL-2.0.  
**Decision:** ✅ Acceptable with proper file-level licensing. Implement carefully.

---

### 12. ComfyUI
**License:** GPL-3.0  
**ALPHA integration method:** Study only  
**Decision:** ✅ Safe — study only.

---

### 13. Remotion
**License:** Remotion License (custom proprietary)  
**ALPHA integration method:** Proposed `npm install @remotion/core`  
**Key terms:**  
- **Free for:** companies under $1M revenue AND fewer than 3 developers working on Remotion-powered projects.  
- **Requires paid license:** any company above those thresholds.  
- **Cannot:** use Remotion in a competing product (a competing video creation tool).  
- Cannot redistribute Remotion itself.  
**Commercial implication:** 🟠 Medium risk. If ALPHA becomes a commercial product and exceeds thresholds, a Remotion license is required (~$500/year at time of research).  
**Decision:** ⚠️ Pending business decision. Technically viable, requires license purchase before commercial launch.

---

### 14. AzuraCast
**License:** Apache-2.0  
**ALPHA integration method:** REST API calls — network service  
**Obligation:** None for API usage. Attribution required if ALPHA distributes AzuraCast itself.  
**Commercial implication:** None.  
**Decision:** ✅ Safe.

---

### 15. LibreTime
**License:** Apache-2.0  
**ALPHA integration method:** Study only  
**Decision:** ✅ Safe.

---

### 16. Liquidsoap
**License:** GPL-2.0  
**ALPHA integration method:** Subprocess — ALPHA generates `.liq` scripts and runs `liquidsoap` as external process  
**Obligation:** None when calling as an external binary via subprocess. This is the **SaaS / ASP exception** — using GPL software as a tool does not create GPL obligations for the calling software.  
**Commercial implication:** None for subprocess usage.  
**Decision:** ✅ Safe as subprocess. Never import Liquidsoap OCaml code or link to its libraries.

---

### 17. Icecast
**License:** GPL-2.0  
**ALPHA integration method:** Network service — ALPHA calls Icecast's HTTP admin API  
**Obligation:** None. Icecast runs as a separate server process. ALPHA communicates via HTTP.  
**Commercial implication:** None.  
**Decision:** ✅ Safe as network service.

---

### 18. LiveKit Agents
**License:** Apache-2.0  
**ALPHA integration method:** Study patterns — adapt interface design  
**If code were imported:** Apache-2.0 requires including the NOTICE file in ALPHA's distribution.  
**Commercial implication:** None.  
**Decision:** ✅ Safe.

---

### 19. Temporal
**License:** MIT (SDK and server)  
**ALPHA integration method:** Study only now. Future: `pip install temporalio` SDK  
**Obligation:** Include MIT license text.  
**Temporal Cloud:** Commercial SaaS — not an open-source obligation.  
**Commercial implication:** None for self-hosted. Cloud version is pay-per-use.  
**Decision:** ✅ Safe.

---

### 20. BullMQ
**License:** MIT  
**ALPHA integration method:** Study patterns. Future: `npm install bullmq` in a Node.js worker  
**Obligation:** Include MIT license text.  
**Commercial implication:** None.  
**Decision:** ✅ Safe.

---

## Risk Summary

| Risk Level | Repositories |
|-----------|-------------|
| 🔴 High risk (do not use) | Pedalboard (GPL-3.0 — blocks proprietary commercialization) |
| 🟠 Medium risk (decision required) | Remotion (custom license — threshold-based), Coqui TTS (MPL-2.0 file copyleft) |
| 🟡 Low risk (advertising clause) | WhisperX (BSD-4-Clause advertising clause) |
| ✅ No risk | FFmpeg (subprocess), wavesurfer.js, librosa, faster-whisper, pyannote.audio, whisper.cpp, AzuraCast, LibreTime, Liquidsoap (subprocess), Icecast (network), LiveKit Agents, Temporal, BullMQ, Audacity (study), Ardour (study), ComfyUI (study) |

---

## NOTICES.md Requirements

The following attribution notices must be included in ALPHA's `NOTICES.md` for currently-integrated and planned dependencies:

```
wavesurfer.js — BSD-3-Clause
Copyright (c) 2012-present Alexey Katspaugh and contributors.

faster-whisper — MIT
Copyright (c) SYSTRAN S.A.

WhisperX — BSD-4-Clause
Copyright (c) Max Bain. All advertising materials mentioning features or
use of this software must display the following acknowledgement:
This product includes software developed by Max Bain.

pyannote.audio — MIT
Copyright (c) 2020- CNRS
```

---

## Model Licenses (AI Models)

| Model | Source | License | Commercial use | Terms |
|-------|--------|---------|---------------|-------|
| gpt-4o-mini-transcribe | OpenAI API | Proprietary | Paid API | OpenAI Terms of Service |
| gpt-4o-mini-tts | OpenAI API | Proprietary | Paid API | OpenAI Terms of Service |
| faster-whisper large-v3 | Hugging Face | MIT | ✅ Free | No restriction |
| pyannote/speaker-diarization-3.1 | Hugging Face | MIT + gating | ✅ Permitted | Accept HF terms per model |
| XTTS-v2 (Coqui) | Hugging Face | Coqui CPML | ⚠️ Research only by default | Commercial use requires separate license |
| Piper Hebrew | Rhasspy/NixOS | MIT | ✅ Free | No restriction |

### XTTS-v2 Commercial License Warning
The XTTS-v2 model uses the **Coqui Public Model License (CPML)**, which restricts commercial use by default. Commercial use requires a separate agreement with Coqui AI — a company that is now dissolved. This creates a legal gray area. **Do not use XTTS-v2 in commercial production without legal review.** Alternative: use OpenAI TTS for commercial deployments.
