# Run API locally WITHOUT Docker (Windows PowerShell)
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

if (-not (Test-Path ".venv")) {
    python -m venv .venv
}

.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

Write-Host "Starting Apex Store Intelligence API on http://127.0.0.1:8000"
Write-Host "Dashboard: http://127.0.0.1:8000/dashboard"
Write-Host "Docs: http://127.0.0.1:8000/docs"

$env:PYTHONPATH = "."
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
