# Building Standalone EXE

This guide explains how to build a standalone EXE file for the 3D Dimensions Capture application.

## Prerequisites

1. **Python 3.8+** installed on your system
2. **Virtual environment** (recommended)
3. **All dependencies** installed

## Quick Build

### Option 1: PowerShell (Recommended)
```powershell
.\build_exe.ps1
```

### Option 2: Command Prompt
```cmd
build_exe.bat
```

### Option 3: Manual Build
```bash
# Install build dependencies
pip install -r requirements_build.txt

# Clean previous builds
rmdir /s /q dist build

# Build EXE
python -m PyInstaller build_exe.spec
```

## Build Process

The build script will:

1. ✅ Check for virtual environment
2. ✅ Install PyInstaller if not present
3. ✅ Clean previous build artifacts
4. ✅ Verify app_icon.png exists
5. ✅ Build standalone EXE with all dependencies
6. ✅ Test the executable
7. ✅ Report file size and location

## Output

- **Executable**: `dist\ImageRectifierRuler.exe`
- **Size**: ~150-300 MB (includes all libraries)
- **Dependencies**: None (fully standalone)

## Features Included

The standalone EXE includes all features:

- ✅ Image loading and editing
- ✅ Quad rectification with OpenCV
- ✅ Measurement tools with scale calibration
- ✅ Contour drawing (polygon, circle, rectangle)
- ✅ Layer management with visibility controls
- ✅ 3D STL preview with OpenGL
- ✅ STL export with transparency support
- ✅ Auto-refresh and real-time updates

## Distribution

The generated EXE file can be distributed independently:

- No Python installation required on target machine
- No additional libraries needed
- Works on Windows 10/11 (64-bit)
- Can be run from any location

## Troubleshooting

### Build Fails
- Ensure all dependencies are installed: `pip install -r requirements_build.txt`
- Check Python version: `python --version` (3.8+ required)
- Run build with admin privileges if needed

### EXE Doesn't Start
- Check antivirus software (may flag new EXE)
- Verify OpenGL drivers are installed
- Run from command line to see error messages

### Large File Size
- Normal for standalone EXE with all dependencies
- Use `upx=True` in spec file to compress (already enabled)
- Consider creating installer instead of single EXE

## Development Notes

- **Icon**: Uses `app_icon.png` for window and EXE icon
- **Console**: Disabled for clean windowed application
- **Compression**: UPX enabled for smaller file size
- **Dependencies**: All libraries bundled internally

## Build Configuration

Edit `build_exe.spec` to customize:

- Add/remove dependencies in `hiddenimports`
- Change EXE name in `name` parameter
- Enable console with `console=True`
- Modify icon path in `icon` parameter