[CmdletBinding()]
param(
    [switch]$SkipModelDownload
)

$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $PSScriptRoot
$VendorRoot = Join-Path $RepoRoot "vendor"
$BlueRepo = Join-Path $VendorRoot "BlueTTS"
$ModelDir = Join-Path $RepoRoot "models\bluev3_onnx"

if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
    throw "uv is required. Install it with: py -3.12 -m pip install uv"
}

Write-Host "[ALPHA] Installing local Hebrew voice runtime..." -ForegroundColor Cyan
& uv python install 3.12
if ($LASTEXITCODE -ne 0) { throw "Could not install Python 3.12 through uv." }

New-Item -ItemType Directory -Force -Path $VendorRoot | Out-Null
if (-not (Test-Path (Join-Path $BlueRepo ".git"))) {
    if (Test-Path $BlueRepo) { throw "The path $BlueRepo exists but is not a Git checkout. Move it aside and retry." }
    & git clone https://github.com/maxmelichov/BlueTTS.git $BlueRepo
    if ($LASTEXITCODE -ne 0) { throw "Could not clone the BlueTTS source repository." }
} else {
    Write-Host "[ALPHA] BlueTTS source already exists; leaving it unchanged."
}

Push-Location $BlueRepo
try {
    & uv sync --extra server
    if ($LASTEXITCODE -ne 0) { throw "BlueTTS dependency installation failed." }

    if (-not $SkipModelDownload) {
        New-Item -ItemType Directory -Force -Path $ModelDir | Out-Null
        & uv run python -c "from huggingface_hub import snapshot_download; snapshot_download('notmax123/BlueV3-onnx', allow_patterns=['onnx/*','voices/*','frontend/*'], local_dir=r'$($ModelDir.Replace('','/'))')"
        if ($LASTEXITCODE -ne 0) { throw "BlueV3 model download failed." }
    }
}
finally {
    Pop-Location
}

Write-Host "[ALPHA] Local voice runtime installed." -ForegroundColor Green
Write-Host "Start it with: .\scripts\Start-AlphaLocalVoice.ps1"
