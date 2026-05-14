@echo off
:: Simple backup script that works on all Windows locales
set BACKUP_DIR=My_Face_System_Backup

echo ==========================================
echo Starting Backup...
echo ==========================================

if not exist "%BACKUP_DIR%" (
    mkdir "%BACKUP_DIR%"
    echo [OK] Created folder: %BACKUP_DIR%
) else (
    echo [INFO] Using existing folder: %BACKUP_DIR%
)

echo [1/3] Copying SSL Certificates...
copy cert.pem "%BACKUP_DIR%\" /Y >nul 2>&1
copy key.pem "%BACKUP_DIR%\" /Y >nul 2>&1

echo [2/3] Copying Data (Photos and Models)...
xcopy data "%BACKUP_DIR%\data\" /E /I /Y >nul 2>&1

echo [3/3] Finalizing...
echo.
echo ==========================================
echo BACKUP SUCCESSFUL!
echo ==========================================
echo 1. You will now see a folder named: %BACKUP_DIR%
echo 2. Upload THIS FOLDER to your Google Drive.
echo ==========================================
pause
