# Hebrew local speech models

ALPHA can use Hebrew Piper voices locally through its Piper adapter. Two current options have been identified:

| Model | Voice | License | Notes |
|---|---|---|---|
| `rhasspy/piper-voices` — `he_IL-saspeech-medium` | Male | MIT | Official Piper voice, medium quality, one speaker, 22.05 kHz. |
| `thewh1teagle/piper-he-noa` — `he_IL-noa-medium` | Female Hebrew speaker (plus an English speaker) | CC BY 4.0 | Community model. Attribute the author when redistributing or publishing outputs/model packages as required by the license. |

Model cards and files:
- Official Saspeech: https://piperhub.org/model/saspeech-he-il-medium/
- Saspeech ONNX: https://huggingface.co/rhasspy/piper-voices/resolve/main/he/he_IL/saspeech/medium/he_IL-saspeech-medium.onnx
- Saspeech config: https://huggingface.co/rhasspy/piper-voices/resolve/main/he/he_IL/saspeech/medium/he_IL-saspeech-medium.onnx.json
- Noa model card: https://huggingface.co/thewh1teagle/piper-he-noa

## Install on Windows

From the repository root in PowerShell:

```powershell
.\scripts\install-hebrew-piper.ps1 -Voice noa
# or
.\scripts\install-hebrew-piper.ps1 -Voice saspeech
pip install -e ".[piper]"
```

Then set these values in `.env` using the path printed by the installer:

```dotenv
ALPHA_SPEECH_PROVIDER=piper
ALPHA_PIPER_MODEL=models/voices/hebrew/he_IL-noa-medium.onnx
```

Restart ALPHA and check `GET /v1/capabilities`. A configured Piper model is reported as ready only when the `piper` Python module and model file are present. The maintained CLI is invoked as `python -m piper`.

## Quality and rights

Both voices are medium-sized models, not a substitute for a studio-quality human voice or a high-end commercial neural TTS engine. Evaluate pronunciation, prosody, numbers, acronyms, punctuation, and long-form consistency using a Hebrew test set before production. The Noa model card describes synthetic training data; do not infer human voice identity or rights beyond the published model terms. Keep the model card and license with any redistribution.
