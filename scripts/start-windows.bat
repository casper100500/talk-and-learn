@echo off
rem Optional helper for Windows. One-click start: Docker Desktop, then every container (database, speech, backend, Metro).
rem Delayed expansion stays off: the project path contains "!".
setlocal
title Talk and Learn
cd /d "%~dp0.."

echo [1/3] Docker Desktop...
docker info >nul 2>&1
if not errorlevel 1 goto docker_ready
if not exist "%ProgramFiles%\Docker\Docker\Docker Desktop.exe" (
  echo Docker Desktop is not installed.
  goto failed
)
start "" "%ProgramFiles%\Docker\Docker\Docker Desktop.exe"
set tries=0
:wait_docker
set /a tries+=1
if %tries% gtr 100 (
  echo Docker did not start within about 5 minutes. Open Docker Desktop and look for an error.
  goto failed
)
ping -n 4 127.0.0.1 >nul
docker info >nul 2>&1
if errorlevel 1 goto wait_docker
:docker_ready

echo [2/3] Starting the app...
docker compose up -d
if errorlevel 1 (
  docker compose logs --tail 30 backend speech
  goto failed
)

echo [3/3] Waiting for Metro...
set tries=0
:wait_metro
set /a tries+=1
if %tries% gtr 60 (
  docker compose logs --tail 30 mobile
  goto failed
)
curl -fs -m 3 http://127.0.0.1:8081/status >nul 2>&1
if not errorlevel 1 goto metro_ready
ping -n 3 127.0.0.1 >nul
goto wait_metro
:metro_ready

rem The phone uses the same PC address as EXPO_PUBLIC_API_URL in .env.
set host=
for /f "tokens=2 delims=/:" %%a in ('findstr /b "EXPO_PUBLIC_API_URL=" .env 2^>nul') do set host=%%a
if not defined host (
  echo Running on this PC, but the phone has no address: set EXPO_PUBLIC_API_URL in .env.
  goto failed
)
curl -fs -m 5 http://%host%:8000/api/health/ >nul 2>&1
if errorlevel 1 (
  echo Running, but %host% does not answer. Is Tailscale connected on this PC?
  goto failed
)

echo.
echo   READY. On the phone: Tailscale on, then in Expo Go open
echo.
echo       exp://%host%:8081
echo.
echo   You can close this window; the app keeps running.
echo.
pause
exit /b 0

:failed
echo.
echo   NOT STARTED - see the message above.
echo.
pause
exit /b 1
