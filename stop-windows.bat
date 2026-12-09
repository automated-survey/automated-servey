@echo off
rem Double-click to stop Survey Hub. Your data is kept in a Docker volume.
cd /d "%~dp0"
docker compose stop
echo Survey Hub stopped. Your data is kept.
pause
