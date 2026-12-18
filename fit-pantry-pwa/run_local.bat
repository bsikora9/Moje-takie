@echo off
chcp 65001 >nul
setlocal enabledelayedexpansion
cd /d "%~dp0"

echo ==================================================
echo   FitPantry PWA - Start lokalny (Windows)
echo ==================================================

if not exist ".venv\Scripts\python.exe" (
    echo Tworze srodowisko wirtualne .venv...
    where python >nul 2>&1
    if errorlevel 1 (
        echo [BLAD] Nie znaleziono Pythona w PATH. Zainstaluj Python 3.11+.
        pause
        exit /b 1
    )
    python -m venv .venv
    .venv\Scripts\pip.exe install -r requirements.txt
)

for /f "usebackq delims=" %%I in (`powershell -NoProfile -Command "(Get-NetIPAddress -AddressFamily IPv4 | Where-Object { $_.IPAddress -notlike '127.*' -and $_.IPAddress -notlike '169.254.*' -and $_.InterfaceAlias -notlike '*vEthernet*' -and $_.InterfaceAlias -notlike '*Loopback*' } | Select-Object -First 1 -ExpandProperty IPAddress)"`) do set "LOCAL_IP=%%I"

echo.
echo Otworz na komputerze:  http://localhost:8000
if defined LOCAL_IP (
    echo Otworz na iPhonie:     http://!LOCAL_IP!:8000
) else (
    echo Sprawdz IP poleceniem ipconfig i otworz: http://TWOJE_IP:8000
)
echo.
echo Aby zatrzymac serwer, nacisnij Ctrl+C.
echo ==================================================
echo.

set "TZ=Europe/Warsaw"
".venv\Scripts\python.exe" -m uvicorn app.main:app --host 0.0.0.0 --port 8000
pause
