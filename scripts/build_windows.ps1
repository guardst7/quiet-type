param([string]$InnoCompiler = "ISCC.exe")
$ErrorActionPreference = "Stop"
$projectRoot = Split-Path -Parent $PSScriptRoot
Push-Location $projectRoot
try {
    $env:HF_HUB_OFFLINE = "1"
    $env:HF_HUB_DISABLE_TELEMETRY = "1"
    $env:DO_NOT_TRACK = "1"
    python -m pip install -r requirements.lock
    if ($LASTEXITCODE -ne 0) { throw "Runtime dependency install failed" }
    python -m pip install --no-deps -e .
    if ($LASTEXITCODE -ne 0) { throw "Project install failed" }
    python -m pytest -q
    if ($LASTEXITCODE -ne 0) { throw "Tests failed" }
    python scripts/make_icon.py
    if ($LASTEXITCODE -ne 0) { throw "Icon generation failed" }
    python scripts/collect_licenses.py
    if ($LASTEXITCODE -ne 0) { throw "License collection failed" }
    python -m PyInstaller packaging/quiettype.spec --noconfirm
    if ($LASTEXITCODE -ne 0) { throw "Application build failed" }
    & $InnoCompiler --quiet-progress packaging/windows.iss
    if ($LASTEXITCODE -ne 0) { throw "Installer build failed" }
    Write-Host "Built dist/QuietType-0.1.0-Windows-Setup.exe"
} finally {
    Pop-Location
}
