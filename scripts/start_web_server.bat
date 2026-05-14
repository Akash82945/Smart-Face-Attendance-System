@echo off
setlocal

cd /d "%~dp0\.."

echo ==========================================
echo Face Attendance System - Web Server Start
echo ==========================================
echo.

if not exist ".venv\Scripts\python.exe" (
  echo [INFO] Virtual environment not found.
  echo Running environment setup...
  echo.
  call scripts\bootstrap_environment.bat
  if errorlevel 1 (
    echo.
    echo [ERROR] Setup failed. Fix error and run again.
    pause
    exit /b 1
  )
)

echo Choose run mode:
echo 1. This laptop only ^(127.0.0.1^)
echo 2. Same Wi-Fi devices ^(0.0.0.0^)
echo 3. Same Wi-Fi devices with HTTPS ^(camera-friendly^)
set /p MODE=Enter choice (1/2/3):

if "%MODE%"=="3" (
  echo.
  echo Redirecting to HTTPS launcher...
  echo.
  call scripts\start_web_server_https.bat
  exit /b %errorlevel%
)

if "%MODE%"=="2" (
  set HOST=0.0.0.0
  echo.
  echo Server will be available on your network IP at port 8000.
  echo Use ipconfig to find your IPv4 address.
) else (
  set HOST=127.0.0.1
  echo.
  echo Server will run only on this laptop.
)

echo.
echo Starting server at http://%HOST%:8000
echo Press Ctrl+C to stop.
echo.

".venv\Scripts\python.exe" -m uvicorn src.ui.app:app --host %HOST% --port 8000 --reload

echo.
echo Server stopped.
pause
endlocal
