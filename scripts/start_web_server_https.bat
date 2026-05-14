@echo off
setlocal

cd /d "%~dp0\.."

echo ==========================================
echo Face Attendance System - HTTPS Server Start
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

REM Check if SSL certs exist, generate if not
if not exist "cert.pem" (
  echo [1/2] Generating SSL certificate...
  ".venv\Scripts\python.exe" -c "from OpenSSL import crypto; k=crypto.PKey(); k.generate_key(crypto.TYPE_RSA,2048); c=crypto.X509(); c.get_subject().CN='Face Attendance'; c.set_serial_number(1000); c.gmtime_adj_notBefore(0); c.gmtime_adj_notAfter(365*24*60*60); c.set_issuer(c.get_subject()); c.set_pubkey(k); c.sign(k,'sha256'); open('cert.pem','wb').write(crypto.dump_certificate(crypto.FILETYPE_PEM,c)); open('key.pem','wb').write(crypto.dump_privatekey(crypto.FILETYPE_PEM,k)); print('SSL certs created!')"
  if errorlevel 1 (
    echo [ERROR] Failed to generate HTTPS certificate.
    pause
    exit /b 1
  )
) else (
  echo [1/2] SSL certificate found.
)

echo [2/2] Starting HTTPS server...
echo.
echo Open on this laptop: https://localhost:8443
echo For other devices: https://YOUR_HOST_IP:8443
echo Browser will show certificate warning - click Advanced then Continue.
echo Press Ctrl+C to stop.
echo.

".venv\Scripts\python.exe" -m uvicorn web.app:app --host 0.0.0.0 --port 8443 --ssl-keyfile "key.pem" --ssl-certfile "cert.pem" --reload

echo.
echo HTTPS server stopped.
pause
endlocal
