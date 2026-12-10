@echo off
title Subir Cambios a GitHub / Render - Picks 90 GT
cd /d "%~dp0"
set PATH=%ProgramFiles%\Git\cmd;%LocalAppData%\Programs\Git\cmd;%ProgramFiles%\GitHub CLI;%PATH%

echo ========================================================
echo   SUBIENDO CAMBIOS AUTOMATICOS A GITHUB Y RENDER
echo ========================================================
echo.

git add app.py data_provider.py prediction_engine.py calibration_tracker.py templates/index.html index.html Procfile requirements.txt config.py security_manager.py dream_parleys_engine.py ai_analyzer.py scraper_engine.py .gitignore subir_cambios.bat data/calibration_history.json
git status --short
echo.
git diff --cached --quiet
if %ERRORLEVEL% EQU 0 (
    echo No hay cambios nuevos pendientes por subir.
    pause
    exit /b 0
)

for /f "tokens=1-3 delims=/ " %%a in ("%date%") do set FECHA=%%c-%%b-%%a
git commit -m "Actualizacion automatica Picks 90 GT (%FECHA%)"
git push origin main

if %ERRORLEVEL% NEQ 0 (
    echo.
    echo [AVISO] Si te pide sesion de GitHub, ejecuta: gh auth login -w
    pause
    exit /b 1
)

echo.
echo [LISTO] Cambios subidos a GitHub. Render iniciara el redeploy automatico.
pause
