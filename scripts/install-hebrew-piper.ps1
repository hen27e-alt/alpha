param(
    [ValidateSet("noa", "saspeech")]
    [string]$Voice = "noa",
    [string]$Destination = "models\voices\hebrew"
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$target = Join-Path $root $Destination
New-Item -ItemType Directory -Force -Path $target | Out-Null

$models = @{
    noa = @{
        Name = "he_IL-noa-medium"
        Base = "https://huggingface.co/thewh1teagle/piper-he-noa/resolve/main"
        License = "CC BY 4.0 - attribution required"
    }
    saspeech = @{
        Name = "he_IL-saspeech-medium"
        Base = "https://huggingface.co/rhasspy/piper-voices/resolve/main/he/he_IL/saspeech/medium"
        License = "MIT"
    }
}

$model = $models[$Voice]
$files = @("$($model.Name).onnx", "$($model.Name).onnx.json")
foreach ($file in $files) {
    $url = "$($model.Base)/$file"
    $output = Join-Path $target $file
    Write-Host "Downloading $file ..."
    Invoke-WebRequest -Uri $url -OutFile $output
    if (-not (Test-Path $output) -or (Get-Item $output).Length -lt 1024) {
        throw "Download verification failed for $file"
    }
}

$modelPath = Join-Path $target "$($model.Name).onnx"
Write-Host ""
Write-Host "Hebrew Piper model installed: $modelPath"
Write-Host "License: $($model.License)"
Write-Host ""
Write-Host "Next steps:"
Write-Host '  pip install -e ".[piper]"'
Write-Host '  Set ALPHA_SPEECH_PROVIDER=piper in your .env'
Write-Host "  Set ALPHA_PIPER_MODEL=$modelPath in your .env"
Write-Host "Restart the ALPHA API, then check GET /v1/capabilities."
