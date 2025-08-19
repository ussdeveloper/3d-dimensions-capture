# 3D Dimensions Capture - Image Rectifier & Ruler

A professional PySide6 application for precise image rectification, measurement, and 3D contour capture with STL export capabilities.

## Features

### 🎯 Core Functionality
- **Image Rectification**: Perspective correction using OpenCV homography
- **Precision Measurement**: Calibrated scale with loupe magnification
- **Multi-Shape Contours**: Polygon, circle, ellipse, and rectangle drawing
- **3D STL Export**: Generate precise 3D models with 0.2mm layer height
- **Layer Management**: Hide/show/delete layers with visual controls

### 🎨 User Interface
- **Professional Layout**: Toolbar + viewport + layers panel
- **Interactive Tools**: Click-drag geometric shapes, point-by-point polygons
- **Visual Feedback**: Live shape preview, measurement loupe, rubber-band drawing
- **Keyboard Shortcuts**: 1-7 for tools, Ctrl+O/E/P for file operations

### 🔧 Technical Features
- **Robust Validation**: Shapely polygon validation, self-intersection detection
- **Precision Math**: Isotropic scaling, coordinate transformation
- **3D Generation**: Trimesh-based STL with proper triangulation
- **Error Handling**: Graceful fallbacks, user-friendly messages

## Quick Start

### Prerequisites
- Python 3.8+
- Windows (tested), Linux/macOS (should work)

### Installation

```bash
# Clone repository
git clone https://github.com/ussdeveloper/3d-dimensions-capture.git
cd 3d-dimensions-capture

# Create virtual environment
python -m venv .venv

# Activate (Windows)
.venv\Scripts\activate

# Activate (Linux/macOS)
source .venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

### Run Application

```bash
python app.py
```

### Optional: 3D Preview (OpenGL)

For interactive 3D STL preview, install PyOpenGL:

```bash
pip install PyOpenGL PyOpenGL_accelerate
```

**Without OpenGL:** The application works fully, but STL preview shows mesh information instead of 3D rendering.

**With OpenGL:** Full 3D preview with mouse rotation and zoom controls.

## Usage Workflow

### 1. Load & Rectify Image
1. **File → Load Image** (Ctrl+O) or drag-drop
2. **Quad Tool** (1) - Adjust corners to rectangle outline
3. **Rectify** (2) - Apply perspective correction

### 2. Calibrate Scale
1. **Set Size** (3) - Click and drag known distance
2. Enter real-world measurement in mm
3. Loupe shows precise pixel positioning

### 3. Draw Contours
Choose drawing mode:
- **Polygon** (4) - Point-by-point, close to start circle
- **Circle** (5) - Click center, drag radius  
- **Ellipse** (6) - Click center, drag to edge
- **Rectangle** (7) - Click corner, drag opposite

### 4. Export 3D Model
- **File → STL Preview** (Ctrl+P) - View 3D mesh
- **File → Export STL** (Ctrl+E) - Save .stl file
- Each contour = 0.2mm thick layer

## Keyboard Shortcuts

| Key | Tool | Description |
|-----|------|-------------|
| 1 | Quad | Select quad corners |
| 2 | Rectify | Apply perspective correction |
| 3 | Set Size | Calibrate scale measurement |
| 4 | Polygon | Point-by-point contour drawing |
| 5 | Circle | Click center, drag radius |
| 6 | Ellipse | Click center, drag bounds |
| 7 | Rectangle | Click corner, drag opposite |
| Ctrl+O | File | Load image |
| Ctrl+E | Export | Export STL file |
| Ctrl+P | Preview | Show STL preview |

## Mouse Controls

### Viewport Navigation
- **Middle-click drag**: Pan view
- **Mouse wheel**: Zoom in/out

### Drawing Controls
- **Left-click**: Place point / start shape
- **Drag**: Size geometric shapes
- **Right-click**: Complete polygon / cancel
- **Ctrl+Click**: Remove last polygon point

### Layer Panel
- **👆 Green button**: Hide/show layer
- **🗑️ Button**: Delete layer

## Architecture

### Single-File Design
- **app.py**: Complete application (1500+ lines)
- **MVC Pattern**: ViewportWidget (view) + MainWindow (controller)
- **Event-Driven**: Mouse/keyboard handlers with state management

### Key Classes
- `ViewportWidget`: Canvas, drawing, coordinate transforms
- `MainWindow`: UI, menus, actions, file operations  
- `LayersPanel`: Layer management with finger icons
- `STLPreviewWidget`: 3D mesh preview (OpenGL/fallback)

### Dependencies
- **PySide6**: Qt-based UI framework
- **OpenCV**: Image rectification and perspective transforms
- **NumPy**: Mathematical operations and coordinate arrays
- **Shapely**: Polygon validation and geometric operations
- **trimesh**: 3D mesh generation and STL export
- **PyOpenGL**: 3D preview rendering (optional)

## File Formats

### Input
- **Images**: PNG, JPG, JPEG, BMP
- **Auto-calibration**: calibration.json (auto-saved)

### Output  
- **STL Files**: Binary format, ready for 3D printing
- **Mesh Properties**: Watertight, manifold, proper normals

## Development

### Project Structure
```
3d-dimensions-capture/
├── app.py                 # Main application
├── requirements.txt       # Dependencies
├── README.md             # This file
├── RECORD_CHANGE.md      # Development history
├── MAIN_BRANCH_STATUS.md # Feature documentation
└── .github/
    └── copilot-instructions.md  # AI coding guidelines
```

### Troubleshooting

**"OpenCV not available"**
```bash
pip install opencv-python
```

**"trimesh not available"**  
```bash
pip install trimesh
```

**STL Preview shows text instead of 3D**
- This is normal fallback mode when OpenGL is not available
- Install PyOpenGL for full 3D preview:
```bash
pip install PyOpenGL PyOpenGL_accelerate
```
- Text mode still shows complete mesh information and export works fully

**Application won't start**
- Ensure Python 3.8+ and PySide6 are installed
- Check all dependencies: `pip install -r requirements.txt`

## Contributing

**Repository**: https://github.com/ussdeveloper/3d-dimensions-capture

1. Fork repository
2. Create feature branch
3. Follow coding standards  
4. Update RECORD_CHANGE.md
5. Submit pull request

## Changelog

### v1.0.0 (2025-08-19)
- ✅ Complete image rectification system
- ✅ Multi-mode contour drawing (polygon, circle, ellipse, rectangle)  
- ✅ Professional UI with layers panel
- ✅ STL export with 0.2mm precision
- ✅ Measurement calibration with loupe
- ✅ Keyboard shortcuts and mouse controls
- ✅ Error handling and validation

### Development History
See [RECORD_CHANGE.md](RECORD_CHANGE.md) for detailed development timeline.

---

**Created with**: PySide6 + OpenCV + NumPy + Shapely + trimesh  
**Platform**: Cross-platform (Windows/Linux/macOS)  
**Use Case**: Technical drawing digitization, 3D model creation, precision measurement
