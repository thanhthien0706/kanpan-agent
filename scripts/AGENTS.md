# Scripts

Start and stop the Docker container `pm-app` on port 8000 (bound to localhost only).

- start-mac.sh, start-windows.ps1: build the image, replace any existing container, run it detached with .env if present, and wait for /health
- stop-mac.sh, stop-windows.ps1: remove the container
- start-linux.sh, stop-linux.sh: call the Mac scripts
