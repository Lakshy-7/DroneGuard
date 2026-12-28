# One-time setup on Windows. Run from the project folder:  .\scripts\setup.ps1 [-SkipAI]
param([switch]$SkipAI)
$ErrorActionPreference = "Stop"
Set-Location (Split-Path $PSScriptRoot -Parent)

function Check($what) { if ($LASTEXITCODE -ne 0) { throw "$what failed" } }

py -3.11 --version; Check "Python 3.11 lookup (install it from python.org)"
node --version; Check "Node.js lookup (install Node 20 or newer)"

if (-not (Test-Path .venv)) { py -3.11 -m venv .venv; Check "venv" }
$python = ".\.venv\Scripts\python.exe"
& $python -m pip install --upgrade pip; Check "pip upgrade"
& $python -m pip install -r backend\requirements.txt; Check "backend requirements"
if (-not $SkipAI) {
    & $python -m pip install -r backend\requirements-ai.txt; Check "AI requirements"
    & $python scripts\download_models.py
}
& $python scripts\generate_env.py; Check "env file"
& $python scripts\make_sample_video.py; Check "sample video"
& $python scripts\seed.py; Check "database seed"
& $python scripts\init_db.py; Check "database migration"

Push-Location frontend
npm ci; Check "npm ci"
Pop-Location
Write-Host "Setup complete. Run .\scripts\start-backend.ps1 and .\scripts\start-frontend.ps1 in two windows."
