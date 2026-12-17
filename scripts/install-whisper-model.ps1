$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$modelDir = Join-Path $root "models\whisper-large-v3"

Push-Location $root
try {
    python -c "import faster_whisper" 2>$null
    if ($LASTEXITCODE -ne 0) {
        Write-Host "Installing the optional faster-whisper runtime..."
        python -m pip install -e ".[local-audio]"
        if ($LASTEXITCODE -ne 0) { throw "Could not install faster-whisper." }
    }

    New-Item -ItemType Directory -Force -Path $modelDir | Out-Null
    Write-Host "Downloading Systran/faster-whisper-large-v3 to $modelDir"
    python -c "from huggingface_hub import snapshot_download; snapshot_download(repo_id='Systran/faster-whisper-large-v3', local_dir=r'$modelDir')"
    if ($LASTEXITCODE -ne 0) { throw "Whisper model download failed." }

    if (-not (Test-Path (Join-Path $modelDir "model.bin"))) {
        throw "Model verification failed: model.bin was not found."
    }
    Write-Host ""
    Write-Host "Local Whisper model installed and verified."
    Write-Host "Set these values in .env:"
    Write-Host "ALPHA_TRANSCRIPTION_PROVIDER=local"
    Write-Host "ALPHA_LOCAL_WHISPER_MODEL=models/whisper-large-v3"
    Write-Host "ALPHA_LOCAL_WHISPER_DEVICE=cuda"
    Write-Host "ALPHA_LOCAL_WHISPER_COMPUTE_TYPE=float16"
    Write-Host "Restart ALPHA and verify GET /v1/capabilities."
}
finally {
    Pop-Location
}
