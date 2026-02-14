# Copilot / AI Agent Instructions — Image Rectifier & Ruler

Purpose
- Short: help an AI coding agent be immediately productive implementing the Python (PySide6) MVP described in `project-prompt.txt`.

Quick start (Windows)
- Create and activate venv: `python -m venv .venv; .venv\\Scripts\\activate`
- Install deps: `pip install -r requirements.txt`
- Run app: `python app.py`

High-level architecture (what to read first)
- UI & app entry: `app.py` — main window, menus, toolbars, and app state.
- Viewport / canvas: central widget (image display, zoom/pan, mouse handling).
- Geometry stack: OpenCV (homography/warp), NumPy math, Shapely for polygon validity.
- STL export: `trimesh` (preferred) or `numpy-stl` for triangulation + extrusion.
- State model (single source of truth): `image_original`, `image_rectified`, `quad`, `scale_mm` (pixels_per_mm), `contours`.

Key, discoverable project rules and patterns (do not change without tests)
- Preferred UI toolkit: PySide6 (PyQt6 allowed). Keep UI strings English only.
- Rectify replaces viewport image and may clear contours — re-rectify must prompt the user.
- Add Contour is disabled until both Rectify and Set Size are completed.
- Scale is a single scalar: `pixels_per_mm = pixel_distance / real_length_mm`. Use isotropic scaling only.
- Contours: closed polygons only; validate with Shapely for self-intersection and minimal area (>= 0.05 mm²).
- STL generation: each contour extruded by 1.0 mm and stacked in list order (layer i → base Z = i-1). Prefer binary STL.
- Record all meaningful changes in `RECORD_CHANGE.md` (prepend entries) and update `README.md` changelog if user-visible.

Developer workflows & conventions
- Commit messages: imperative, ≤72 chars, start with scope (examples): `ui: add loupe to Set Size`, `stl: extrude contours 1mm stacked`.
- RECORD_CHANGE.md entry format (prepend): UTC timestamp, short description, impacted files.
- Application icon: Use `app_icon.png` for EXE builds with `--icon=app_icon.png` parameter.
- EXE build command: `pyinstaller --onefile --windowed --name "ImageRectifierRuler" --icon=app_icon.png --hidden-import=OpenGL --hidden-import=OpenGL.GL --hidden-import=OpenGL.arrays --hidden-import=OpenGL_accelerate app.py`
- All UI messages must match the short phrases in `project-prompt.txt` (examples):
  - "Rectify the image first."
  - "Set Size to calibrate scale before adding contours."
  - "Contour has self-intersections. Fix the vertices." 
- Hotkeys to implement and respect: `1` Quad, `2` Rectify, `3` Set Size, `4` Add Contour, `Ctrl+S` save, `Ctrl+E` export.

Integration points & external dependencies
- OpenCV (`cv2`) — homography (`getPerspectiveTransform`) and `warpPerspective` for Rectify.
- NumPy — all pixel/math transforms and coordinate conversions (px ↔ mm).
- Shapely — polygon validity checks (self-intersection, area thresholds) and optional boolean ops.
- trimesh — triangulation and mesh construction for STL (fast, robust). If unavailable, fall back to ear-clipping.
- PyOpenGL — 3D preview widget with OpenGL context. Bundle in EXE build with `--hidden-import=OpenGL --hidden-import=OpenGL.GL --hidden-import=OpenGL.arrays --hidden-import=OpenGL_accelerate` to ensure compatibility on all systems.

Performance & UX constraints to respect
- Target: smooth viewport up to ~12 MP images and ~500 total polygon vertices without lag.
- STL generation target: < 3s for ~10 contours on a typical laptop — avoid heavy global recomputation.

Where to find examples of important patterns
- `project-prompt.txt` contains canonical strings, state names, and milestones — use it as the single source of truth.
- If `app.py` exists, follow its structure for app-wide state. If missing, scaffold with the single-file pattern described in the prompt.

When editing code
- Keep changes modular and localized; do not refactor unrelated modules.
- Add or update `RECORD_CHANGE.md` for every meaningful change.
- Add failing unit/functional test or manual verification steps when changing geometry or export logic.

If something is unclear
- Ask a short targeted question (e.g., "Preferred triangulation: trimesh or ear-clipping?") and include the file(s) you inspected.

Feedback request
- I created/updated this guidance from `project-prompt.txt`. Tell me which areas need more detail (examples: exact file names used for viewport, or preferred triangulation API) and I'll iterate.
