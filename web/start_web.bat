@echo off
echo ============================================
echo   KidsClip AutoEditor - Web Server
echo ============================================
echo.

REM Check if firewall rule exists
netsh advfirewall firewall show rule name="KidsClip Web" >nul 2>&1
if %ERRORLEVEL% neq 0 (
    echo [!] Windows 방화벽 포트 5000 열기 (관리자 권한 필요)
    powershell -Command "Start-Process cmd -ArgumentList '/c netsh advfirewall firewall add rule name=\"KidsClip Web\" dir=in action=allow protocol=tcp localport=5000' -Verb RunAs" 2>nul
    timeout /t 3 >nul
)

echo.
echo 서버를 시작합니다...
echo.

REM Start with tunnel for internet access
python "%~dp0server.py" --tunnel

pause
