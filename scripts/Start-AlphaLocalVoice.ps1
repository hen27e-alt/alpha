[CmdletBinding()]
param(
    [string]$HostAddress = "127.0.0.1",
    [int]$Port = 8200
)

$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $PSScriptRoot
$BlueRepo = Join-Path $RepoRoot "vendor\BlueTTS"
$ModelDir = Join-Path $RepoRoot "models\bluev3_onnx"

if (-not (Test-Path (Join-Path $BlueRepo "examples\openai_server.py"))) {
    throw "BlueTTS is not installed. Run .\scripts\Install-AlphaLocalVoice.ps1 first."
}
if (-not (Test-Path (Join-Path $ModelDir "onnx"))) {
    throw "BlueV3 model files are missing. Run .\scripts\Install-AlphaLocalVoice.ps1 first."
}

Push-Location $BlueRepo
try {
    & uv run python examples/openai_server.py --bundle $ModelDir --host $HostAddress --port $Port
    if ($LASTEXITCODE -ne 0) { throw "BlueTTS local server exited with code $LASTEXITCODE." }
}
finally {
    Pop-Location
}
