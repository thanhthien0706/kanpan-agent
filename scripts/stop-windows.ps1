if (docker ps -aq --filter "name=^pm-app$") { docker rm -f pm-app | Out-Null }
Write-Host "Stopped"
