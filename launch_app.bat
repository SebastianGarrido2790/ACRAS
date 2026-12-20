@echo off
setlocal EnableDelayedExpansion
title ACRAS - One-Click Launcher

rem ============================================================================
rem  ACRAS one-click launcher (Phase 7 Stage 4 images, D7-03)
rem  Double-click to: verify prerequisites, start Docker Desktop if needed,
rem  build + start Tier 1 (:8000) and Dashboard (:8080) via Docker Compose,
rem  wait for dashboard health, then open the browser.
rem  Stop everything with:  docker compose down      (from this folder)
rem ============================================================================

rem --- Frozen model bundle must exist locally (gitignored; baked at build) ---
if not exist "%~dp0artifacts\promoted_model_bundle.joblib" (
    echo [ACRAS] ERROR: artifacts\promoted_model_bundle.joblib not found.
    echo         Export it from the gated training/promotion path first.
    goto :fail
)

rem --- Docker CLI + Compose plugin ---
where docker >nul 2>&1
if errorlevel 1 (
    echo [ACRAS] ERROR: Docker CLI not found. Install Docker Desktop first.
    goto :fail
)
docker compose version >nul 2>&1
if errorlevel 1 (
    echo [ACRAS] ERROR: Docker Compose v2 plugin not available.
    goto :fail
)

rem --- Docker daemon (start Docker Desktop if needed, wait up to ~2 min) ---
docker info >nul 2>&1
if not errorlevel 1 goto :daemon_ready
echo [ACRAS] Docker daemon not running - starting Docker Desktop...
if exist "%ProgramFiles%\Docker\Docker\Docker Desktop.exe" (
    start "" "%ProgramFiles%\Docker\Docker\Docker Desktop.exe"
) else (
    echo [ACRAS] ERROR: Docker Desktop executable not found. Start it manually, then re-run.
    goto :fail
)
set "DAEMON_TRIES=0"
:wait_daemon
set /a DAEMON_TRIES+=1
timeout /t 5 /nobreak >nul 2>&1 || ping 127.0.0.1 -n 6 >nul
docker info >nul 2>&1
if not errorlevel 1 goto :daemon_ready
if !DAEMON_TRIES! GEQ 24 (
    echo [ACRAS] ERROR: Docker daemon did not become ready within ~2 minutes.
    goto :fail
)
goto :wait_daemon
:daemon_ready
echo [ACRAS] Docker daemon ready.

rem --- Audit DB directory must exist on the host (bind-mounted, writable) ---
if not exist "%~dp0artifacts\audit" mkdir "%~dp0artifacts\audit"

rem --- Host ports 8000 (Tier 1) and 8080 (Dashboard) must be free ---
for %%P in (8000 8080) do (
    powershell -NoProfile -Command "if (Get-NetTCPConnection -LocalPort %%P -State Listen -ErrorAction SilentlyContinue) { exit 1 } else { exit 0 }" >nul 2>&1
    if errorlevel 1 (
        echo [ACRAS] ERROR: Port %%P is already in use by another process.
        echo         Stop that process ^(or its container^) and re-run this launcher.
        goto :fail
    )
)

rem --- Build (cached when unchanged) and start both services detached ---
echo [ACRAS] Building images and starting Tier 1 + Dashboard...
pushd "%~dp0"
docker compose up -d --build
if errorlevel 1 (
    echo [ACRAS] ERROR: docker compose up failed.
    popd
    goto :fail
)

rem --- Wait for dashboard health (Tier 1 gates dashboard start via depends_on) ---
echo [ACRAS] Waiting for dashboard health at http://127.0.0.1:8080/health ...
set "HEALTH_TRIES=0"
:wait_health
set /a HEALTH_TRIES+=1
curl.exe -fs --max-time 3 http://127.0.0.1:8080/health >nul 2>&1
if not errorlevel 1 goto :healthy
if !HEALTH_TRIES! GEQ 60 (
    echo [ACRAS] ERROR: Dashboard did not become healthy within ~3 minutes.
    echo         Recent logs:
    docker compose logs --tail 30 dashboard
    popd
    goto :fail
)
timeout /t 3 /nobreak >nul 2>&1 || ping 127.0.0.1 -n 4 >nul
goto :wait_health
:healthy

echo.
echo [ACRAS] Ready.
echo         Dashboard : http://127.0.0.1:8080
echo         Tier 1 API: http://127.0.0.1:8000/health
echo         Logs      : docker compose logs -f
echo         Stop      : docker compose down
echo.
popd
start "" "http://127.0.0.1:8080"
endlocal
exit /b 0

:fail
echo.
echo [ACRAS] Launch aborted. See message above.
echo         Manual path: see reports\docs\runbooks\operations.md
pause
endlocal
exit /b 1
