# Development mode on Windows: the API on 127.0.0.1:8000 and the Vite dev server on
# http://localhost:5173 (hot reload). Use start.ps1 / start-lan.ps1 to open the app on an iPhone.
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$ProgressPreference = "SilentlyContinue"   # no progress bar for the requests below
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$root\backend'; .\.venv\Scripts\python.exe -m uvicorn nitomatch.core.api:app --port 8000"
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$root\frontend'; npm run dev"

# True as soon as the address answers, false after that many seconds without an answer.
function Wait-Url($url, $seconds) {
    $deadline = (Get-Date).AddSeconds($seconds)
    while ((Get-Date) -lt $deadline) {
        try {
            Invoke-WebRequest -Uri $url -UseBasicParsing -TimeoutSec 2 | Out-Null
            return $true
        } catch {
            Start-Sleep -Milliseconds 500
        }
    }
    return $false
}

Write-Host "Starting NitoMatch (development): the page opens when the server is ready..."
$api = Wait-Url "http://127.0.0.1:8000/api/health" 60
Wait-Url "http://localhost:5173" 30 | Out-Null
if (-not $api) {
    Write-Host "The analysis server has not answered. Look at its window (the one with 'uvicorn'): it shows the error." -ForegroundColor Yellow
    Write-Host "If the install was interrupted, run .\setup.ps1 again." -ForegroundColor Yellow
}
Start-Process "http://localhost:5173"
