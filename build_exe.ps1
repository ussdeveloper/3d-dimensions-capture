# Build script for creating standalone EXE
# Requirements: Python with required packages installed

Write-Host "=== 3D Dimensions Capture - EXE Build Script ===" -ForegroundColor Green
Write-Host ""

# Check if virtual environment exists
if (Test-Path ".venv") {
    Write-Host "Activating virtual environment..." -ForegroundColor Yellow
    & .\.venv\Scripts\Activate.ps1
} else {
    Write-Host "Warning: No virtual environment found. Using system Python." -ForegroundColor Yellow
}

# Check if PyInstaller is installed
Write-Host "Checking PyInstaller..." -ForegroundColor Yellow
try {
    $pyinstaller_version = & python -m PyInstaller --version 2>$null
    Write-Host "PyInstaller version: $pyinstaller_version" -ForegroundColor Green
} catch {
    Write-Host "PyInstaller not found. Installing..." -ForegroundColor Red
    & python -m pip install pyinstaller
    if ($LASTEXITCODE -ne 0) {
        Write-Host "Failed to install PyInstaller. Exiting." -ForegroundColor Red
        exit 1
    }
}

# Clean previous builds
Write-Host "Cleaning previous builds..." -ForegroundColor Yellow
if (Test-Path "dist") { Remove-Item -Recurse -Force "dist" }
if (Test-Path "build") { Remove-Item -Recurse -Force "build" }

# Check if app icon exists
if (-not (Test-Path "app_icon.png")) {
    Write-Host "Warning: app_icon.png not found. EXE will use default icon." -ForegroundColor Yellow
}

# Build the EXE using the spec file
Write-Host "Building standalone EXE..." -ForegroundColor Yellow
Write-Host "This may take several minutes..." -ForegroundColor Cyan

& python -m PyInstaller build_exe.spec

if ($LASTEXITCODE -eq 0) {
    Write-Host ""
    Write-Host "=== BUILD SUCCESSFUL ===" -ForegroundColor Green
    Write-Host "Executable created: dist\ImageRectifierRuler.exe" -ForegroundColor Green
    
    # Get file size
    $exe_path = "dist\ImageRectifierRuler.exe"
    if (Test-Path $exe_path) {
        $size = (Get-Item $exe_path).Length / 1MB
        Write-Host "File size: $([math]::Round($size, 2)) MB" -ForegroundColor Cyan
        
        # Test if exe runs
        Write-Host ""
        Write-Host "Testing executable..." -ForegroundColor Yellow
        $test_process = Start-Process -FilePath $exe_path -PassThru -WindowStyle Hidden
        Start-Sleep -Seconds 3
        if (!$test_process.HasExited) {
            $test_process.Kill()
            Write-Host "✅ Executable test: PASSED" -ForegroundColor Green
        } else {
            Write-Host "❌ Executable test: FAILED" -ForegroundColor Red
        }
    }
    
    Write-Host ""
    Write-Host "Distribution files:" -ForegroundColor Cyan
    Get-ChildItem "dist" | ForEach-Object { Write-Host "  $_" }
    
} else {
    Write-Host ""
    Write-Host "=== BUILD FAILED ===" -ForegroundColor Red
    Write-Host "Check the error messages above for details." -ForegroundColor Red
    exit 1
}

Write-Host ""
Write-Host "Build completed. You can now distribute the EXE file independently!" -ForegroundColor Green