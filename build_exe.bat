@echo off
echo === 3D Dimensions Capture - EXE Build Script ===
echo.

REM Check if virtual environment exists
if exist ".venv" (
    echo Activating virtual environment...
    call .venv\Scripts\activate.bat
) else (
    echo Warning: No virtual environment found. Using system Python.
)

REM Check if PyInstaller is installed
echo Checking PyInstaller...
python -m PyInstaller --version >nul 2>&1
if errorlevel 1 (
    echo PyInstaller not found. Installing...
    python -m pip install pyinstaller
    if errorlevel 1 (
        echo Failed to install PyInstaller. Exiting.
        pause
        exit /b 1
    )
)

REM Clean previous builds
echo Cleaning previous builds...
if exist "dist" rmdir /s /q "dist"
if exist "build" rmdir /s /q "build"

REM Check if app icon exists
if not exist "app_icon.png" (
    echo Warning: app_icon.png not found. EXE will use default icon.
)

REM Build the EXE using the spec file
echo Building standalone EXE...
echo This may take several minutes...
python -m PyInstaller build_exe.spec

if errorlevel 0 (
    echo.
    echo === BUILD SUCCESSFUL ===
    echo Executable created: dist\ImageRectifierRuler.exe
    echo.
    echo Distribution files:
    dir /b dist
) else (
    echo.
    echo === BUILD FAILED ===
    echo Check the error messages above for details.
    pause
    exit /b 1
)

echo.
echo Build completed. You can now distribute the EXE file independently!
pause