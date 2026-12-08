# Arranca la demo y abre el navegador. Uso: .\scripts\iniciar.ps1 [-Python ruta\a\python.exe] [-Puerto 8000]
param(
    [string]$Python = "python",
    [int]$Puerto = 8000
)
$raiz = Split-Path -Parent $PSScriptRoot
$env:TF_CPP_MIN_LOG_LEVEL = "2"
Start-Job -ScriptBlock { param($p) Start-Sleep -Seconds 8; Start-Process "http://localhost:$p" } -ArgumentList $Puerto | Out-Null
& $Python -m uvicorn servidor:app --app-dir (Join-Path $raiz "app") --port $Puerto
