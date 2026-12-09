$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..")

docker build -t pm-app .
if ($LASTEXITCODE -ne 0) { exit 1 }

if (docker ps -aq --filter "name=^pm-app$") { docker rm -f pm-app | Out-Null }

$envArgs = @()
if (Test-Path .env) { $envArgs = @("--env-file", ".env") }
docker run -d --name pm-app @envArgs -v pm-data:/app/backend/data -p 127.0.0.1:8000:8000 pm-app | Out-Null
if ($LASTEXITCODE -ne 0) { exit 1 }

foreach ($attempt in 1..30) {
    try {
        Invoke-RestMethod http://127.0.0.1:8000/health | Out-Null
        Write-Host "Running at http://localhost:8000"
        exit 0
    } catch {
        Start-Sleep -Seconds 1
    }
}

docker logs pm-app
Write-Error "Server did not become healthy"
