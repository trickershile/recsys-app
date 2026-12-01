<#
.SYNOPSIS
    Arranca el stack completo local en Windows (RabbitMQ + API :8014 + Worker + Streamlit :8501).
    Pensado para ejecutarse en cualquier PC tras hacer `git clone`.

.EXAMPLE
    .\start_demo.ps1
#>

$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

Write-Host "=== Shopify AI Storefront - Arranque Demo ===" -ForegroundColor Cyan

# 1. Crear o verificar entorno virtual .venv
if (-not (Test-Path ".\.venv\Scripts\python.exe")) {
    Write-Host "[1/5] Creando entorno virtual .venv..." -ForegroundColor Yellow
    python -m venv .venv
}

$Py = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"

# 2. Verificar dependencias
& $Py -c "import fastapi, uvicorn, streamlit, torch, pika, pandas, requests" 2>$null
if ($LASTEXITCODE -ne 0) {
    Write-Host "[2/5] Instalando dependencias de requirements.txt..." -ForegroundColor Yellow
    & $Py -m pip install --upgrade pip
    & $Py -m pip install -r requirements.txt
} else {
    Write-Host "[2/5] Dependencias Python OK." -ForegroundColor Green
}

# 3. Levantar RabbitMQ si Docker está disponible
if (Get-Command docker -ErrorAction SilentlyContinue) {
    Write-Host "[3/5] Verificando broker RabbitMQ en Docker..." -ForegroundColor Yellow
    docker compose up -d rabbitmq | Out-Null
    Start-Sleep -Seconds 3
} else {
    Write-Host "[3/5] Docker no detectado: asumiendo RabbitMQ local en 127.0.0.1:5672 (o degradación graceful)." -ForegroundColor DarkYellow
}

# Variables de entorno consistentes
$env:API_URL = "http://127.0.0.1:8014"
$env:RABBITMQ_HOST = "127.0.0.1"
$env:RABBITMQ_PORT = "5672"
$env:MODEL_PATH = Join-Path $PSScriptRoot "model\model.pth"

# Guardar worker_stats en TEMP para evitar bloqueos si el repo está en OneDrive
$TempStatsDir = Join-Path $env:TEMP "recsys-app"
New-Item -ItemType Directory -Force -Path $TempStatsDir | Out-Null
$env:WORKER_STATS_PATH = Join-Path $TempStatsDir "worker_stats.json"

Write-Host "[4/5] Iniciando API FastAPI (:8014) y Workers en segundo plano..." -ForegroundColor Yellow
$ApiProc = Start-Process -FilePath $Py -ArgumentList "-m", "uvicorn", "api:app", "--host", "127.0.0.1", "--port", "8014", "--workers", "2", "--no-access-log" -PassThru -WindowStyle Minimized
$Worker1 = Start-Process -FilePath $Py -ArgumentList "worker.py" -PassThru -WindowStyle Minimized
$Worker2 = Start-Process -FilePath $Py -ArgumentList "worker.py" -PassThru -WindowStyle Minimized

Start-Sleep -Seconds 3

Write-Host ""
Write-Host "=== Servicios listos para la demo / video ===" -ForegroundColor Green
Write-Host "  Tienda Streamlit : http://localhost:8501"
Write-Host "  API / Swagger    : http://127.0.0.1:8014/docs"
Write-Host "  Verify Hybrid    : http://127.0.0.1:8014/verify/hybrid"
Write-Host "  RabbitMQ Panel   : http://localhost:15672  (user: guest / pass: guest)"
Write-Host ""
Write-Host "[5/5] Iniciando Streamlit en primer plano. Presiona Ctrl+C para detener todo." -ForegroundColor Cyan

try {
    & $Py -m streamlit run app.py --server.port 8501 --browser.gatherUsageStats false
}
finally {
    Write-Host "`nDeteniendo API y Workers..." -ForegroundColor Yellow
    foreach ($p in @($ApiProc, $Worker1, $Worker2)) {
        if ($p -and -not $p.HasExited) {
            Stop-Process -Id $p.Id -Force -ErrorAction SilentlyContinue
        }
    }
    Write-Host "Servicios detenidos." -ForegroundColor Green
}
