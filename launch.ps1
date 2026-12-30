<#>
.SYNOPSIS
    DocuMind Launcher for Windows PowerShell - Right-click and "Run with PowerShell"
#>

$PROJECT_DIR = Split-Path -Parent $MyInvocation.MyCommand.Definition
$BACKEND_DIR = Join-Path $PROJECT_DIR "backend"
$FRONTEND_DIR = Join-Path $PROJECT_DIR "frontend"

Write-Host "=========================================" -ForegroundColor Blue
Write-Host "  🚀 Starting DocuMind (PowerShell)" -ForegroundColor Blue
Write-Host "=========================================" -ForegroundColor Blue
Write-Host ""

function Test-PortInUse {
    param([int]$Port)
    $listener = [System.Net.Sockets.TcpListener]::new([System.Net.IPAddress]::IPv6Loopback, $Port)
    try {
        $listener.Start()
        $listener.Stop()
        return $false
    } catch {
        return $true
    }
}

function Wait-ForService {
    param([string]$Url, [string]$Name, [int]$MaxAttempts = 30)
    Write-Host "Waiting for $Name..." -ForegroundColor Yellow -NoNewline
    for ($i = 0; $i -lt $MaxAttempts; $i++) {
        try {
            $response = Invoke-WebRequest -Uri $Url -Method Head -TimeoutSec 2 -ErrorAction SilentlyContinue
            if ($response.StatusCode -eq 200) {
                Write-Host " [OK]" -ForegroundColor Green
                return $true
            }
        } catch {}
        Start-Sleep 1
        Write-Host "." -NoNewline
    }
    Write-Host " [TIMEOUT]" -ForegroundColor Red
    return $false
}

# Check/start Ollama
if (-not (Test-PortInUse 11434)) {
    Write-Host "[INFO] Ollama already running" -ForegroundColor Yellow
} else {
    Write-Host "Starting Ollama..." -ForegroundColor Yellow
    Start-Process ollama -ArgumentList "serve" -WindowStyle Hidden
    Start-Sleep 3
}

# Check model
if (-not (ollama list | Select-String "llama3.1:8b")) {
    Write-Host "Pulling llama3.1:8b model..." -ForegroundColor Yellow
    ollama pull llama3.1:8b
}

# Start Backend
Write-Host "`nStarting Backend..." -ForegroundColor Blue
Set-Location $BACKEND_DIR

if (-not (Test-Path "venv")) {
    python -m venv venv
}

& "$BACKEND_DIR\venv\Scripts\Activate.ps1"
pip install -q -r requirements.txt

if (-not (Test-Path ".env")) {
    Copy-Item ".env.example" ".env"
    Write-Host "Edit backend\.env with your LLM settings!" -ForegroundColor Yellow
}

# Start backend in new window
$backendJob = Start-Job -ScriptBlock {
    param($dir)
    Set-Location $dir
    & "$dir\venv\Scripts\Activate.ps1"
    uvicorn app.main:app --reload
} -ArgumentList $BACKEND_DIR

# Wait for backend
Wait-ForService "http://localhost:8000/api/health" "Backend"

# Start Frontend
Write-Host "`nStarting Frontend..." -ForegroundColor Blue
Set-Location $FRONTEND_DIR

if (-not (Test-Path "node_modules")) {
    npm install --prefer-offline
}

$frontendJob = Start-Job -ScriptBlock {
    param($dir)
    Set-Location $dir
    npm run dev
} -ArgumentList $FRONTEND_DIR

Wait-ForService "http://localhost:5173" "Frontend"

# Open browser
Start-Process "http://localhost:5173"

Write-Host "`n✅ DocuMind running! Press Ctrl+C to stop." -ForegroundColor Green
Write-Host "   Frontend: http://localhost:5173" -ForegroundColor Blue
Write-Host "   Backend API: http://localhost:8000/docs" -ForegroundColor Blue

# Keep running
Get-Job | Wait-Job