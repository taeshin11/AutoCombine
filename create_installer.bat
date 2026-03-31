@echo off
echo === KidsClip AutoEditor Installer Creator ===
echo.

REM Check if Inno Setup is installed
where iscc >nul 2>&1
if %ERRORLEVEL%==0 (
    echo Inno Setup found. Creating installer...
    iscc installer.iss
    echo.
    echo Installer created at: installer_output\KidsClipAutoEditor_Setup_v1.0.exe
) else (
    echo Inno Setup not found. Creating portable ZIP instead...
    echo.

    if not exist "dist\KidsClipAutoEditor\KidsClipAutoEditor.exe" (
        echo ERROR: Build the exe first by running: python build.py
        exit /b 1
    )

    REM Create portable zip
    powershell -command "Compress-Archive -Path 'dist\KidsClipAutoEditor\*' -DestinationPath 'KidsClipAutoEditor_v1.0_Portable.zip' -Force"
    echo.
    echo Portable ZIP created: KidsClipAutoEditor_v1.0_Portable.zip
    echo.
    echo To install Inno Setup for a proper installer:
    echo   Download from https://jrsoftware.org/isdl.php
    echo   Then run this script again.
)

pause
