#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."

docker build -t pm-app .
docker rm -f pm-app >/dev/null 2>&1 || true

env_args=()
if [ -f .env ]; then
  env_args=(--env-file .env)
fi
# The ${...+...} form keeps an empty array safe under `set -u` in bash 3.2 (macOS).
docker run -d --name pm-app ${env_args[@]+"${env_args[@]}"} -v pm-data:/app/backend/data -p 127.0.0.1:8000:8000 pm-app >/dev/null

for _ in $(seq 1 30); do
  if curl -sf http://127.0.0.1:8000/health >/dev/null; then
    echo "Running at http://localhost:8000"
    exit 0
  fi
  sleep 1
done

echo "Server did not become healthy" >&2
docker logs pm-app >&2
exit 1
