"""Simple PySide6 app: image viewport with quad editing, measurement and rectify.

Run: python app.py
Requires: PySide6. Optional: numpy, opencv-python for Rectify.
"""

import sys
import os
import json
import math
from typing import Optional, List, Tuple
from PySide6 import QtCore, QtGui, QtWidgets

try:
    import cv2
    import numpy as np
except Exception:
    cv2 = None
    np = None

try:
    from shapely.geometry import Polygon
    from shapely.validation import explain_validity
    from shapely.ops import unary_union
except Exception:
    Polygon = None
    explain_validity = None
    unary_union = None

try:
    import trimesh
except ImportError:
    trimesh = None

try:
    # Try new location first (PySide6 6.0+)
    from PySide6.QtOpenGLWidgets import QOpenGLWidget
    from OpenGL.GL import *
    from OpenGL.GLU import *
    import OpenGL.GL as gl
    
    # Test basic OpenGL functionality
    try:
        # Try to get OpenGL version info (this will fail if OpenGL context can't be created)
        from OpenGL.GL import glGetString, GL_VERSION
        OPENGL_AVAILABLE = True
        print("✅ OpenGL available - 3D preview enabled")
    except Exception as gl_error:
        print(f"⚠️ OpenGL context test failed: {gl_error}")
        OPENGL_AVAILABLE = False
        
except ImportError:
    try:
        # Fallback to older location
        from PySide6.QtOpenGL import QOpenGLWidget
        from OpenGL.GL import *
        from OpenGL.GLU import *
        import OpenGL.GL as gl
        OPENGL_AVAILABLE = True
        print("✅ OpenGL available (legacy import) - 3D preview enabled")
    except ImportError:
        QOpenGLWidget = None
        OPENGL_AVAILABLE = False
        print("⚠️ OpenGL not available - using fallback mode for STL preview")


class LayerItemWidget(QtWidgets.QWidget):
    """Custom widget for each layer with hide/delete buttons"""
    
    def __init__(self, layer_name, layer_index, parent=None):
        super().__init__(parent)
        self.layer_index = layer_index
        self.is_hidden = False
        
        layout = QtWidgets.QHBoxLayout(self)
        layout.setContentsMargins(4, 2, 4, 2)
        layout.setSpacing(4)
        
        # Eye icon for hide/show with two-color design
        self.hide_btn = QtWidgets.QPushButton("●")  # Visible (eye open)
        self.hide_btn.setFixedSize(24, 20)
        self.hide_btn.setToolTip("Hide/Show layer")
        self.hide_btn.setStyleSheet("QPushButton { background-color: #4CAF50; color: white; border: none; border-radius: 3px; font-size: 12px; } QPushButton:hover { background-color: #45a049; }")
        self.hide_btn.clicked.connect(self.toggle_visibility)
        
        # Edit button
        self.edit_btn = QtWidgets.QPushButton("✏")  # Pencil icon
        self.edit_btn.setFixedSize(20, 20)
        self.edit_btn.setToolTip("Edit contour")
        self.edit_btn.setStyleSheet("QPushButton { background-color: #2196F3; color: white; border: none; border-radius: 3px; font-size: 12px; } QPushButton:hover { background-color: #1976D2; }")
        self.edit_btn.clicked.connect(self.edit_layer)
        
        # Layer name
        self.name_label = QtWidgets.QLabel(layer_name)
        self.name_label.setStyleSheet("QLabel { background: transparent; color: #EEE !important; font-weight: normal; }")  # Default light gray text
        
        # Delete button
        self.delete_btn = QtWidgets.QPushButton("🗑")
        self.delete_btn.setFixedSize(20, 20)
        self.delete_btn.setToolTip("Delete layer")
        self.delete_btn.clicked.connect(self.delete_layer)
        
        layout.addWidget(self.hide_btn)
        layout.addWidget(self.edit_btn)
        layout.addWidget(self.name_label, 1)  # Stretch
        layout.addWidget(self.delete_btn)
        
        self.setStyleSheet("LayerItemWidget { background: white; border: 1px solid #ccc; } LayerItemWidget:hover { background: #f0f0f0; }")
        
    def toggle_visibility(self):
        self.is_hidden = not self.is_hidden
        if self.is_hidden:
            self.hide_btn.setText("○")  # Open circle (hidden)
            self.hide_btn.setStyleSheet("QPushButton { background-color: #f44336; color: white; border: none; border-radius: 3px; font-size: 12px; } QPushButton:hover { background-color: #da190b; }")
            # Force gray text for hidden layers
            self.name_label.setStyleSheet("QLabel { background: transparent; color: #888 !important; font-weight: normal; }")
            self.setStyleSheet("LayerItemWidget { background: #f5f5f5; border: 1px solid #ccc; }")
        else:
            self.hide_btn.setText("●")  # Filled circle (visible)
            self.hide_btn.setStyleSheet("QPushButton { background-color: #4CAF50; color: white; border: none; border-radius: 3px; font-size: 12px; } QPushButton:hover { background-color: #45a049; }")
            # Force light gray text for visible unselected layers
            self.name_label.setStyleSheet("QLabel { background: transparent; color: #EEE !important; font-weight: normal; }")
            self.setStyleSheet("LayerItemWidget { background: white; border: 1px solid #ccc; } LayerItemWidget:hover { background: #f0f0f0; }")
            
        # Notify parent
        main_window = self.window()
        if hasattr(main_window, 'layer_visibility_changed'):
            main_window.layer_visibility_changed(self.layer_index, self.is_hidden)
            
    def edit_layer(self):
        # Select and start editing this layer
        main_window = self.window()
        if hasattr(main_window, 'layers_panel'):
            main_window.layers_panel.select_layer(self.layer_index)
            
    def delete_layer(self):
        # Notify parent
        main_window = self.window()
        if hasattr(main_window, 'delete_layer_by_index'):
            main_window.delete_layer_by_index(self.layer_index)
            
    def set_selected(self, selected):
        if selected:
            # Strong blue highlighting for selected layer
            self.setStyleSheet("LayerItemWidget { background: #e3f2fd; border: 2px solid #2196f3; font-weight: bold; }")
            self.name_label.setStyleSheet("QLabel { background: transparent; color: #1976d2; font-weight: bold; }")
        else:
            # Reset to normal state based on visibility
            if self.is_hidden:
                self.name_label.setStyleSheet("QLabel { background: transparent; color: #888 !important; font-weight: normal; }")
                self.setStyleSheet("LayerItemWidget { background: #f5f5f5; border: 1px solid #ccc; }")
            else:
                self.name_label.setStyleSheet("QLabel { background: transparent; color: #EEE !important; font-weight: normal; }")
                self.setStyleSheet("LayerItemWidget { background: white; border: 1px solid #ccc; } LayerItemWidget:hover { background: #f0f0f0; }")
        
        # Ensure eye icon colors are maintained
        if self.is_hidden:
            self.hide_btn.setStyleSheet("QPushButton { background-color: #f44336; color: white; border: none; border-radius: 3px; font-size: 12px; } QPushButton:hover { background-color: #da190b; }")
        else:
            self.hide_btn.setStyleSheet("QPushButton { background-color: #4CAF50; color: white; border: none; border-radius: 3px; font-size: 12px; } QPushButton:hover { background-color: #45a049; }")


class LayersPanel(QtWidgets.QWidget):
    """Custom layers panel with individual layer controls"""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.layer_widgets = []
        self.selected_layer = -1
        
        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.setSpacing(2)
        
        # Scroll area for layers (removed duplicate title)
        self.scroll_area = QtWidgets.QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarAlwaysOff)
        
        # Container for layer widgets
        self.layers_container = QtWidgets.QWidget()
        self.layers_layout = QtWidgets.QVBoxLayout(self.layers_container)
        self.layers_layout.setContentsMargins(0, 0, 0, 0)
        self.layers_layout.setSpacing(1)
        self.layers_layout.addStretch()  # Push items to top
        
        self.scroll_area.setWidget(self.layers_container)
        layout.addWidget(self.scroll_area)
        
    def add_layer(self, layer_name, layer_type='contour'):
        layer_index = len(self.layer_widgets)
        layer_widget = LayerItemWidget(layer_name, layer_index, self, layer_type)
        
        # Insert before stretch
        self.layers_layout.insertWidget(self.layers_layout.count() - 1, layer_widget)
        
        # Remove clickable selection - only Edit button should start editing
        # layer_widget.mousePressEvent = lambda event, idx=layer_index: self.select_layer(idx)
        
        self.layer_widgets.append(layer_widget)
        # Remove auto-selection - user must click to edit
        # self.select_layer(layer_index)  # Auto-select new layer
        
        return layer_widget
        
    def select_layer(self, layer_index):
        # Deselect previous
        if 0 <= self.selected_layer < len(self.layer_widgets):
            self.layer_widgets[self.selected_layer].set_selected(False)
            
        # Select new
        self.selected_layer = layer_index
        if 0 <= layer_index < len(self.layer_widgets):
            self.layer_widgets[layer_index].set_selected(True)
            
        # Notify viewport for blue highlighting and enable contour editing
        main_window = self.window()
        if hasattr(main_window, 'viewport'):
            # Enable contour editing for the selected layer
            if 0 <= layer_index < len(main_window.viewport.contours):
                main_window.viewport.set_editing_contour(layer_index)
            else:
                main_window.viewport.clear_editing_contour()
            main_window.viewport.update()
            
    def get_selected_layer(self):
        return self.selected_layer
        
    def remove_layer(self, layer_index):
        if 0 <= layer_index < len(self.layer_widgets):
            widget = self.layer_widgets[layer_index]
            self.layers_layout.removeWidget(widget)
            widget.deleteLater()
            self.layer_widgets.pop(layer_index)
            
            # Update indices of remaining widgets
            for i, w in enumerate(self.layer_widgets):
                w.layer_index = i
                
            # Update selection
            if self.selected_layer >= layer_index:
                self.selected_layer -= 1
            if self.selected_layer >= len(self.layer_widgets):
                self.selected_layer = len(self.layer_widgets) - 1
                
    def is_layer_hidden(self, layer_index):
        if 0 <= layer_index < len(self.layer_widgets):
            return self.layer_widgets[layer_index].is_hidden
        return False


def fix_self_intersections(contour_points):
    """
    Automatically fix self-intersections in a polygon contour.
    Returns a list of fixed contour points or None if fixing failed.
    """
    if Polygon is None:
        return None
    
    try:
        # Create polygon from points
        if len(contour_points) < 3:
            return None
            
        poly_coords = [(p.x(), p.y()) for p in contour_points]
        polygon = Polygon(poly_coords)
        
        # If already valid, return original
        if polygon.is_valid:
            return contour_points
            
        # Try to fix using buffer(0) technique
        fixed_polygon = polygon.buffer(0)
        
        # If fixed polygon is empty or not valid, try alternative methods
        if fixed_polygon.is_empty or not fixed_polygon.is_valid:
            # Try making polygon using convex hull as fallback
            fixed_polygon = polygon.convex_hull
            
        # Extract coordinates from fixed polygon
        if hasattr(fixed_polygon, 'exterior'):
            # Simple polygon
            coords = list(fixed_polygon.exterior.coords)[:-1]  # Remove duplicate last point
        elif hasattr(fixed_polygon, 'geoms'):
            # MultiPolygon - take the largest part
            largest_area = 0
            best_coords = None
            for geom in fixed_polygon.geoms:
                if hasattr(geom, 'exterior') and geom.area > largest_area:
                    largest_area = geom.area
                    best_coords = list(geom.exterior.coords)[:-1]
            coords = best_coords if best_coords else None
        else:
            coords = None
            
        if not coords or len(coords) < 3:
            return None
            
        # Convert back to QPointF
        fixed_points = [QtCore.QPointF(x, y) for x, y in coords]
        return fixed_points
        
    except Exception as e:
        print(f"Error fixing self-intersections: {e}")
        return None


class ViewportWidget(QtWidgets.QWidget):
    measurement_finished = QtCore.Signal(float)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.main_window = parent
        self.setMinimumSize(480, 320)
        self._pixmap = None
        self._zoom = 1.0
        self._offset = QtCore.QPoint(0, 0)
        self._drag_pos = None

        # quad
        self.quad = None
        self.dragging_handle = None
        self.handle_radius = 6
        # Manual dimensions for rectify (real-world units)
        self.quad_manual_width = None  # Right edge real size
        self.quad_manual_height = None  # Top edge real size

        # measuring
        self._measuring = False
        self._pending_measurement = False
        self._measure_start = None
        self._measure_end = None
        self._last_mouse_pos = None
        self._saved_measure_start = None
        self._saved_measure_end = None
        self._dragging_measure_point = None
        self._showing_saved_measure = False

        # ruler lines (measurement lines with real dimensions)
        self.ruler_lines = []  # List of ruler lines with start, end, and real_length_mm
        self._ruler_drawing = False
        self._ruler_start = None
        self._ruler_end = None
        # ruler editing
        self._editing_ruler_index = -1  # Index of ruler line being edited
        self._dragging_ruler_point = None  # 'start' or 'end'

        # contours
        self.contours = []
        self.current_contour = []
        self.corner_radii = []

        # contour editing
        self.editing_contour_index = -1
        self.dragging_vertex_index = -1
        self.dragging_side_index = -1  # For rectangle side editing
        self.dragging_contour = False
        self.drag_start_pos = None
        self.contour_edit_handles = []
        self.handle_size = 8

        # rounded-corner interaction
        self.hover_corner_index = -1
        self.dragging_round_corner = False
        self._rounding_vertex_index = -1
        self.dragging_corner_radius = False
        self.drag_contour_index = -1
        self.drag_corner_index = -1
        self.drag_start_pos = None

        # geometric shapes meta
        self.contour_types = []
        self.geometric_centers = []
        self.geometric_radii = []

        # tool/mode
        self.active_tool = None
        self.contour_mode = 'polygon'
        self.shape_start_point = None
        self.shape_current_point = None
        self._user_zoomed = False
        self.preserve_exact_size = False  # Flag to prevent auto-fitting after rectify
        self.setMouseTracking(True)
        self.setFocusPolicy(QtCore.Qt.StrongFocus)
        self._cursor_pos = None

    def update_editing_handles(self):
        """Update edit handles for the currently selected contour"""
        self.contour_edit_handles = []
        
        if self.editing_contour_index < 0 or self.editing_contour_index >= len(self.contours):
            return
            
        contour_type = self.contour_types[self.editing_contour_index] if self.editing_contour_index < len(self.contour_types) else 'polygon'
        
        if contour_type == 'circle':
            # Circle: center + 1 radius handle
            center = self.geometric_centers[self.editing_contour_index]
            radius_data = self.geometric_radii[self.editing_contour_index]
            
            if center and radius_data:
                center_widget = self.image_to_widget(center)
                self.contour_edit_handles.append(center_widget)  # Center (index 0)
                
                # Radius handle (index 1)
                radius = radius_data['radius']
                radius_point = QtCore.QPointF(center.x() + radius, center.y())
                radius_widget = self.image_to_widget(radius_point)
                self.contour_edit_handles.append(radius_widget)
                
        elif contour_type == 'ellipse':
            # Ellipse: center + 2 radius handles
            center = self.geometric_centers[self.editing_contour_index]
            radius_data = self.geometric_radii[self.editing_contour_index]
            
            if center and radius_data:
                center_widget = self.image_to_widget(center)
                self.contour_edit_handles.append(center_widget)  # Center (index 0)
                
                # RX handle (index 1)
                rx = radius_data['rx']
                rx_point = QtCore.QPointF(center.x() + rx, center.y())
                rx_widget = self.image_to_widget(rx_point)
                self.contour_edit_handles.append(rx_widget)
                
                # RY handle (index 2)
                ry = radius_data['ry']
                ry_point = QtCore.QPointF(center.x(), center.y() + ry)
                ry_widget = self.image_to_widget(ry_point)
                self.contour_edit_handles.append(ry_widget)
        else:
            # Regular polygon/rectangle: vertex handles
            contour = self.contours[self.editing_contour_index]
            for point in contour:
                widget_pt = self.image_to_widget(point)
                self.contour_edit_handles.append(widget_pt)
            
            # For rectangles, add midpoint handles for side editing
            if contour_type == 'rectangle' and len(contour) == 4:
                for i in range(len(contour)):
                    p1 = contour[i]
                    p2 = contour[(i + 1) % len(contour)]
                    # Calculate midpoint
                    midpoint = QtCore.QPointF((p1.x() + p2.x()) / 2, (p1.y() + p2.y()) / 2)
                    widget_pt = self.image_to_widget(midpoint)
                    self.contour_edit_handles.append(widget_pt)

    def set_editing_contour(self, contour_index):
        """Set which contour is being edited"""
        self.editing_contour_index = contour_index
        self.update_editing_handles()
        self.update()

    def get_handle_at_pos(self, pos):
        """Check if mouse position is over any edit handle. Returns handle index or -1."""
        if (self.editing_contour_index < 0 or 
            not self.contour_edit_handles):
            return -1
            
        for i, handle_pos in enumerate(self.contour_edit_handles):
            dist = QtCore.QLineF(pos, handle_pos).length()
            if dist <= self.handle_size:
                return i
        return -1

    def get_corner_at_pos(self, pos):
        """Hit-test green rounded-corner handles in edit mode.
        Returns (contour_index, corner_index) or (-1, -1).
        Only active for the currently edited polygon/rectangle.
        """
        if self.editing_contour_index < 0 or self.editing_contour_index >= len(self.contours):
            return (-1, -1)

        contour_idx = self.editing_contour_index
        contour = self.contours[contour_idx]
        if len(contour) < 3:
            return (-1, -1)

        # Larger hit area for comfort when grabbing the green dot
        detection_radius = 10

        for corner_idx, _corner_pt in enumerate(contour):
            widget_pt = self._rounded_corner_handle_widget_pos(contour, corner_idx, offset_px=10)
            dist = QtCore.QLineF(pos, widget_pt).length()
            if dist <= detection_radius:
                return (contour_idx, corner_idx)

        return (-1, -1)

    def _rounded_corner_handle_widget_pos(self, contour, idx: int, offset_px: float = 10.0) -> QtCore.QPointF:
        """Return the widget position for the green rounded-corner handle, offset from the corner along the angle bisector.
        Falls back to the corner position if direction cannot be determined."""
        n = len(contour)
        if n < 3 or idx < 0 or idx >= n:
            return self.image_to_widget(contour[idx if 0 <= idx < n else 0])

        # Compute bisector direction using widget-space vectors for exact pixel offset
        p0w = self.image_to_widget(contour[(idx - 1) % n])
        p1w = self.image_to_widget(contour[idx])
        p2w = self.image_to_widget(contour[(idx + 1) % n])

        v1 = QtCore.QPointF(p0w.x() - p1w.x(), p0w.y() - p1w.y())
        v2 = QtCore.QPointF(p2w.x() - p1w.x(), p2w.y() - p1w.y())

        len1 = math.hypot(v1.x(), v1.y())
        len2 = math.hypot(v2.x(), v2.y())
        if len1 < 1e-6 or len2 < 1e-6:
            return p1w

        u1 = QtCore.QPointF(v1.x()/len1, v1.y()/len1)
        u2 = QtCore.QPointF(v2.x()/len2, v2.y()/len2)
        bis = QtCore.QPointF(u1.x() + u2.x(), u1.y() + u2.y())
        bl = math.hypot(bis.x(), bis.y())
        if bl < 1e-6:
            # Fallback: use midpoint direction
            m = QtCore.QPointF((p0w.x() + p2w.x())/2 - p1w.x(), (p0w.y() + p2w.y())/2 - p1w.y())
            ml = math.hypot(m.x(), m.y())
            if ml < 1e-6:
                # Final fallback: fixed rightward offset
                return QtCore.QPointF(p1w.x() + offset_px, p1w.y())
            # Outward = away from midpoint direction
            bis = QtCore.QPointF(-m.x()/ml, -m.y()/ml)
        else:
            # Outward = opposite of interior bisector
            bis = QtCore.QPointF(-bis.x()/bl, -bis.y()/bl)

        return QtCore.QPointF(p1w.x() + bis.x()*offset_px, p1w.y() + bis.y()*offset_px)

    def _ensure_corner_radii(self, contour_index: int):
        if contour_index < 0 or contour_index >= len(self.contours):
            return
        # extend list to match contours length
        while len(self.corner_radii) < len(self.contours):
            self.corner_radii.append([])
        contour = self.contours[contour_index]
        if (not self.corner_radii[contour_index]) or (len(self.corner_radii[contour_index]) != len(contour)):
            self.corner_radii[contour_index] = [0.0 for _ in contour]

    def _clamp_corner_radius(self, contour, idx: int, r: float) -> float:
        n = len(contour)
        if n < 3:
            return 0.0
        p0 = contour[(idx - 1) % n]
        p1 = contour[idx]
        p2 = contour[(idx + 1) % n]
        v1 = QtCore.QPointF(p0.x() - p1.x(), p0.y() - p1.y())
        v2 = QtCore.QPointF(p2.x() - p1.x(), p2.y() - p1.y())
        len1 = math.hypot(v1.x(), v1.y())
        len2 = math.hypot(v2.x(), v2.y())
        if len1 < 1e-6 or len2 < 1e-6:
            return 0.0
        u1 = QtCore.QPointF(v1.x()/len1, v1.y()/len1)
        u2 = QtCore.QPointF(v2.x()/len2, v2.y()/len2)
        dot = max(-1.0, min(1.0, u1.x()*u2.x() + u1.y()*u2.y()))
        alpha = math.acos(dot)
        if alpha <= 1e-3 or alpha >= math.pi - 1e-3:
            return 0.0
        tan_half = math.tan(alpha/2.0)
        if tan_half <= 1e-6:
            return 0.0
        t_max = min(len1, len2) * 0.49
        r_max = t_max * tan_half
        return max(0.0, min(r, r_max))

    def _calculate_max_corner_radius(self, contour, idx: int) -> float:
        """Calculate maximum possible radius for a corner"""
        n = len(contour)
        if n < 3:
            return 0.0
        p0 = contour[(idx - 1) % n]
        p1 = contour[idx]
        p2 = contour[(idx + 1) % n]
        v1 = QtCore.QPointF(p0.x() - p1.x(), p0.y() - p1.y())
        v2 = QtCore.QPointF(p2.x() - p1.x(), p2.y() - p1.y())
        len1 = math.hypot(v1.x(), v1.y())
        len2 = math.hypot(v2.x(), v2.y())
        if len1 < 1e-6 or len2 < 1e-6:
            return 0.0
        u1 = QtCore.QPointF(v1.x()/len1, v1.y()/len1)
        u2 = QtCore.QPointF(v2.x()/len2, v2.y()/len2)
        dot = max(-1.0, min(1.0, u1.x()*u2.x() + u1.y()*u2.y()))
        alpha = math.acos(dot)
        if alpha <= 1e-3 or alpha >= math.pi - 1e-3:
            return 0.0
        tan_half = math.tan(alpha/2.0)
        if tan_half <= 1e-6:
            return 0.0
        t_max = min(len1, len2) * 0.49
        r_max = t_max * tan_half
        return max(0.0, r_max)

    def draw_corner_radius_handles(self, painter):
        """Draw green dots for rounded-corner editing when a polygon/rectangle is in edit mode."""
        if self.editing_contour_index < 0 or self.editing_contour_index >= len(self.contours):
            return
        contour_idx = self.editing_contour_index
        ctype = self.contour_types[contour_idx] if contour_idx < len(self.contour_types) else 'polygon'
        if ctype not in ['polygon', 'rectangle']:
            return
        contour = self.contours[contour_idx]
        for corner_idx, _corner_pt in enumerate(contour):
            # Offset the green dot 10px along the angle bisector to avoid overlapping with edit handle
            widget_pos = self._rounded_corner_handle_widget_pos(contour, corner_idx, offset_px=10)

            # Different colors for different states
            if (self.dragging_corner_radius and 
                self.drag_contour_index == contour_idx and 
                self.drag_corner_index == corner_idx):
                painter.setBrush(QtGui.QBrush(QtGui.QColor(255, 100, 100)))
                painter.setPen(QtGui.QPen(QtGui.QColor(200, 50, 50), 2))
                dot_size = 8
            elif corner_idx == self.hover_corner_index:
                painter.setBrush(QtGui.QBrush(QtGui.QColor(255, 200, 100)))
                painter.setPen(QtGui.QPen(QtGui.QColor(200, 150, 50), 2))
                dot_size = 6
            else:
                painter.setBrush(QtGui.QBrush(QtGui.QColor(100, 255, 100)))
                painter.setPen(QtGui.QPen(QtGui.QColor(50, 200, 50), 2))
                dot_size = 7.5

            painter.drawEllipse(
                widget_pos.x() - dot_size/2,
                widget_pos.y() - dot_size/2,
                dot_size,
                dot_size
            )

    def _compute_fillet_arc(self, contour, idx: int, r: float):
        # returns (a_point, b_point, [arc_points]) in image coords or None
        n = len(contour)
        if n < 3 or r <= 0:
            return None
        p0 = contour[(idx - 1) % n]
        p1 = contour[idx]
        p2 = contour[(idx + 1) % n]
        v1x, v1y = (p0.x() - p1.x(), p0.y() - p1.y())
        v2x, v2y = (p2.x() - p1.x(), p2.y() - p1.y())
        len1 = math.hypot(v1x, v1y)
        len2 = math.hypot(v2x, v2y)
        if len1 < 1e-6 or len2 < 1e-6:
            return None
        u1x, u1y = (v1x/len1, v1y/len1)
        u2x, u2y = (v2x/len2, v2y/len2)
        dot = max(-1.0, min(1.0, u1x*u2x + u1y*u2y))
        alpha = math.acos(dot)
        if alpha <= 1e-3 or alpha >= math.pi - 1e-3:
            return None
        tan_half = math.tan(alpha/2.0)
        if tan_half <= 1e-6:
            return None
        t = r / tan_half
        if t >= len1 or t >= len2:
            return None
        ax, ay = (p1.x() + u1x*t, p1.y() + u1y*t)
        bx, by = (p1.x() + u2x*t, p1.y() + u2y*t)
        bisx, bisy = (u1x + u2x, u1y + u2y)
        bis_len = math.hypot(bisx, bisy)
        if bis_len < 1e-6:
            return None
        bisx, bisy = (bisx/bis_len, bisy/bis_len)
        d = r / math.sin(alpha/2.0)
        cx, cy = (p1.x() + bisx*d, p1.y() + bisy*d)
        ang_a = math.atan2(ay - cy, ax - cx)
        ang_b = math.atan2(by - cy, bx - cx)
        # shortest sweep
        def ang_diff(a, b):
            d = b - a
            while d <= -math.pi:
                d += 2*math.pi
            while d > math.pi:
                d -= 2*math.pi
            return d
        sweep = ang_diff(ang_a, ang_b)
        segs = max(6, int(abs(sweep) * max(8, r/4)))
        pts = []
        for i in range(segs + 1):
            tpar = i / segs
            ang = ang_a + sweep * tpar
            pts.append(QtCore.QPointF(cx + r*math.cos(ang), cy + r*math.sin(ang)))
        return (QtCore.QPointF(ax, ay), QtCore.QPointF(bx, by), pts)

    def get_effective_contours(self):
        """Return contours with rounded corners applied where radii > 0 (for polygons/rectangles)."""
        result = []
        for idx, contour in enumerate(self.contours):
            ctype = self.contour_types[idx] if idx < len(self.contour_types) else 'polygon'
            if ctype in ['polygon', 'rectangle'] and idx < len(self.corner_radii) and any(r > 0 for r in self.corner_radii[idx]):
                n = len(contour)
                radii = self.corner_radii[idx]
                new_pts = []
                for vi in range(n):
                    r = radii[vi] if vi < len(radii) else 0.0
                    r = self._clamp_corner_radius(contour, vi, r)
                    arc = self._compute_fillet_arc(contour, vi, r) if r > 0 else None
                    prev_idx = (vi - 1) % n
                    if arc:
                        a_pt, b_pt, arc_pts = arc
                        # add previous edge end (a_pt) and arc points
                        new_pts.append(a_pt)
                        new_pts.extend(arc_pts[1:-1])  # avoid duplicating endpoints
                        new_pts.append(b_pt)
                    else:
                        # keep original vertex
                        new_pts.append(contour[vi])
                result.append(new_pts)
            else:
                result.append(contour)
        return result

    def widget_to_image_delta(self, delta_widget):
        """Convert a delta (movement) from widget coordinates to image coordinates"""
        return QtCore.QPointF(delta_widget.x() / self._zoom, delta_widget.y() / self._zoom)

    @property
    def zoom_factor(self) -> float:
        """Current widget-to-image scale factor (alias for _zoom)."""
        return max(1e-6, float(self._zoom))

    def is_point_in_contour(self, pos):
        """Check if point is inside the currently edited contour (for whole contour dragging)"""
        if (self.editing_contour_index < 0 or 
            self.editing_contour_index >= len(self.contours)):
            return False
            
        # Convert position to image coordinates
        img_pos = self.widget_to_image(pos)
        contour = self.contours[self.editing_contour_index]
        
        # Simple point-in-polygon test using Qt
        pts = [self.image_to_widget(q) for q in contour]
        poly = QtGui.QPolygonF([QtCore.QPointF(pt.x(), pt.y()) for pt in pts])
        return poly.containsPoint(pos, QtCore.Qt.OddEvenFill)

    def clear_editing_contour(self):
        """Clear contour editing mode"""
        self.editing_contour_index = -1
        self.contour_edit_handles = []
        self.dragging_vertex_index = -1
        self.dragging_side_index = -1
        self.dragging_contour = False
        self.update()

    def load_image(self, qimg: QtGui.QImage, preserve_dimensions=False):
        self._pixmap = QtGui.QPixmap.fromImage(qimg)
        self._zoom = 1.0
        self._offset = QtCore.QPoint(0, 0)
        self._user_zoomed = False
        self.preserve_exact_size = preserve_dimensions  # Set flag for resizeEvent
        if not preserve_dimensions:
            self.fit_to_view()
        else:
            # Keep actual image size (1:1 pixel ratio) - don't auto-fit to viewport
            print(f"Preserving exact dimensions: {qimg.width()}x{qimg.height()}")
            # Center the image in viewport without scaling
            widget_size = self.size()
            img_w, img_h = qimg.width(), qimg.height()
            self._offset = QtCore.QPoint((widget_size.width() - img_w) // 2, (widget_size.height() - img_h) // 2)
        self.update()

    def paintEvent(self, event):
        p = QtGui.QPainter(self)
        p.fillRect(self.rect(), QtGui.QColor(24, 24, 24))
        if not self._pixmap:
            return

        w = int(self._pixmap.width() * self._zoom)
        h = int(self._pixmap.height() * self._zoom)
        p.drawPixmap(QtCore.QRect(self._offset, QtCore.QSize(w, h)), self._pixmap)

        # Debug: Gold border when in drawing mode (ready to draw)
        if (self.is_in_drawing_mode() and not self.is_in_shape_editing_mode()):
            gold_pen = QtGui.QPen(QtGui.QColor(255, 215, 0), 1)  # Gold color
            p.setPen(gold_pen)
            p.setBrush(QtCore.Qt.NoBrush)
            image_rect = QtCore.QRect(self._offset, QtCore.QSize(w, h))
            p.drawRect(image_rect)
        
    # Visual: Green border when in set measure mode (ready to measure)
    # Darker green when cursor outside image, lighter green when cursor inside image
        if (self.active_tool == 'set_size'):
            # Check if cursor is over image area for dynamic color
            cursor_over_image = (self._last_mouse_pos and 
                               self.is_point_over_image(self._last_mouse_pos))
            
            if cursor_over_image:
                # Lighter green when cursor is over image (ready to measure)
                green_pen = QtGui.QPen(QtGui.QColor(144, 238, 144), 2)  # Light green, thicker
            else:
                # Darker green when cursor is outside image
                green_pen = QtGui.QPen(QtGui.QColor(34, 139, 34), 1)  # Forest green, thinner
            
            p.setPen(green_pen)
            p.setBrush(QtCore.Qt.NoBrush)
            image_rect = QtCore.QRect(self._offset, QtCore.QSize(w, h))
            p.drawRect(image_rect)
        
        # Debug: Red border when in editing mode (actively drawing/editing)
        if self.is_in_shape_editing_mode():
            red_pen = QtGui.QPen(QtGui.QColor(255, 80, 80), 2)  # Red color, thicker
            p.setPen(red_pen)
            p.setBrush(QtCore.Qt.NoBrush)
            image_rect = QtCore.QRect(self._offset, QtCore.QSize(w, h))
            p.drawRect(image_rect)

        # quad
        if self.quad and len(self.quad) == 4:
            pen = QtGui.QPen(QtGui.QColor(0, 200, 255), 2)
            p.setPen(pen)
            pts = [self.image_to_widget(q) for q in self.quad]
            poly = QtGui.QPolygonF([QtCore.QPointF(pt.x(), pt.y()) for pt in pts])
            p.drawPolygon(poly)
            p.setBrush(QtGui.QColor(0, 200, 255))
            for pt in pts:
                p.drawEllipse(QtCore.QPointF(pt.x(), pt.y()), self.handle_radius, self.handle_radius)

        # contours with layer highlighting (use effective geometry with rounded corners)
        if self.contours:
            effective_contours = self.get_effective_contours()
            pen = QtGui.QPen(QtGui.QColor(220, 80, 80), 2)
            brush = QtGui.QBrush(QtGui.QColor(220, 80, 80, 60))
            p.setPen(pen)
            p.setBrush(brush)
            for i, c in enumerate(effective_contours):
                # Check if this layer is hidden
                try:
                    mw = self.window()
                    is_hidden = mw.layers_panel.is_layer_hidden(i) if hasattr(mw, 'layers_panel') else False
                except Exception:
                    is_hidden = False
                
                # Skip hidden layers
                if is_hidden:
                    continue
                
                # Check if this layer is selected in the layers panel
                try:
                    mw = self.window()
                    selected_row = mw.layers_panel.get_selected_layer() if hasattr(mw, 'layers_panel') else -1
                    is_selected = (i == selected_row)
                except Exception:
                    is_selected = False
                
                if is_selected:
                    # Blue highlighting for selected layer
                    pen = QtGui.QPen(QtGui.QColor(80, 160, 255), 3)
                    brush = QtGui.QBrush(QtGui.QColor(80, 160, 255, 80))
                else:
                    # Normal red coloring
                    pen = QtGui.QPen(QtGui.QColor(220, 80, 80), 2)
                    brush = QtGui.QBrush(QtGui.QColor(220, 80, 80, 60))
                
                p.setPen(pen)
                p.setBrush(brush)
                pts = [self.image_to_widget(q) for q in c]
                poly = QtGui.QPolygonF([QtCore.QPointF(pt.x(), pt.y()) for pt in pts])
                p.drawPolygon(poly)

    # Render edit handles for selected contour (always on top)
        if (self.editing_contour_index >= 0 and 
            self.editing_contour_index < len(self.contours) and
            self.contour_edit_handles):

            # Update handles in case zoom/pan changed
            self.update_editing_handles()

            contour_type = self.contour_types[self.editing_contour_index] if self.editing_contour_index < len(self.contour_types) else 'polygon'

            # Draw edit handles
            handle_pen = QtGui.QPen(QtGui.QColor(255, 255, 255), 2)
            p.setPen(handle_pen)

            for i, handle_pos in enumerate(self.contour_edit_handles):
                # Highlight currently dragged vertex or side
                active_side_index = (self.dragging_side_index + len(self.contours[self.editing_contour_index]) if self.dragging_side_index >= 0 else -999)
                if i == self.dragging_vertex_index or i == active_side_index:
                    p.setBrush(QtGui.QBrush(QtGui.QColor(255, 200, 0)))  # Gold for active
                else:
                    # Different colors for vertex vs side handles on rectangles
                    if contour_type == 'rectangle' and len(self.contours[self.editing_contour_index]) == 4:
                        if i < 4:  # Vertex handles
                            p.setBrush(QtGui.QBrush(QtGui.QColor(80, 160, 255)))  # Blue for vertices
                        else:
                            p.setBrush(QtGui.QBrush(QtGui.QColor(120, 255, 120)))  # Green for sides
                    else:
                        p.setBrush(QtGui.QBrush(QtGui.QColor(80, 160, 255)))  # Blue for normal

                # Special rendering for geometric shapes
                if contour_type in ['circle', 'ellipse'] and i == 0:
                    # Draw center as crosshair (X)
                    p.setBrush(QtCore.Qt.NoBrush)
                    crosshair_size = 6
                    p.drawLine(
                        handle_pos.x() - crosshair_size, handle_pos.y() - crosshair_size,
                        handle_pos.x() + crosshair_size, handle_pos.y() + crosshair_size
                    )
                    p.drawLine(
                        handle_pos.x() - crosshair_size, handle_pos.y() + crosshair_size,
                        handle_pos.x() + crosshair_size, handle_pos.y() - crosshair_size
                    )
                else:
                    # Different shapes for vertex vs side handles on rectangles
                    if contour_type == 'rectangle' and len(self.contours[self.editing_contour_index]) == 4 and i >= 4:
                        # Draw side handles as squares
                        handle_rect = QtCore.QRectF(
                            handle_pos.x() - self.handle_size/2,
                            handle_pos.y() - self.handle_size/2,
                            self.handle_size,
                            self.handle_size
                        )
                        p.drawRect(handle_rect)
                    else:
                        # Regular handle as circle
                        handle_rect = QtCore.QRectF(
                            handle_pos.x() - self.handle_size/2,
                            handle_pos.y() - self.handle_size/2,
                            self.handle_size,
                            self.handle_size
                        )
                        p.drawEllipse(handle_rect)

            # Draw corner radius handles while editing polygon/rectangle
            self.draw_corner_radius_handles(p)

            # If dragging a corner radius, draw the live arc preview for that corner
            if self.dragging_corner_radius and self.drag_contour_index >= 0 and self.drag_corner_index >= 0:
                ci = self.drag_contour_index
                vi = self.drag_corner_index
                if ci < len(self.contours):
                    contour = self.contours[ci]
                    self._ensure_corner_radii(ci)
                    r = 0.0
                    if ci < len(self.corner_radii) and vi < len(self.corner_radii[ci]):
                        r = self.corner_radii[ci][vi]
                    r = self._clamp_corner_radius(contour, vi, r)
                    arc = self._compute_fillet_arc(contour, vi, r)
                    if arc:
                        a_pt, b_pt, arc_pts = arc
                        pen = QtGui.QPen(QtGui.QColor(0, 255, 200), 2, QtCore.Qt.DashLine)
                        p.setPen(pen)
                        p.setBrush(QtCore.Qt.NoBrush)
                        wpts = [self.image_to_widget(pt) for pt in arc_pts]
                        if wpts:
                            path = QtGui.QPainterPath()
                            path.moveTo(wpts[0])
                            for pt in wpts[1:]:
                                path.lineTo(pt)
                            p.drawPath(path)

            # Draw the selected contour on top again to ensure visibility
            if (self.editing_contour_index < len(self.contours)):
                selected_effective = self.get_effective_contours()[self.editing_contour_index]
                pen = QtGui.QPen(QtGui.QColor(80, 160, 255), 4)  # Thicker blue outline
                brush = QtGui.QBrush(QtGui.QColor(80, 160, 255, 40))  # Semi-transparent fill
                p.setPen(pen)
                p.setBrush(brush)
                pts = [self.image_to_widget(q) for q in selected_effective]
                poly = QtGui.QPolygonF([QtCore.QPointF(pt.x(), pt.y()) for pt in pts])
                p.drawPolygon(poly)

        # Ghost rounded-corner preview on hover while editing polygon/rectangle
        if self.editing_contour_index >= 0 and self.hover_corner_index >= 0:
            ctype = self.contour_types[self.editing_contour_index] if self.editing_contour_index < len(self.contour_types) else 'polygon'
            if ctype in ['polygon', 'rectangle']:
                self._ensure_corner_radii(self.editing_contour_index)
                contour = self.contours[self.editing_contour_index]
                r = self.corner_radii[self.editing_contour_index][self.hover_corner_index] if (self.editing_contour_index < len(self.corner_radii) and len(self.corner_radii[self.editing_contour_index])>self.hover_corner_index) else 0.0
                if r <= 0:
                    r = 10.0
                r = self._clamp_corner_radius(contour, self.hover_corner_index, r)
                arc = self._compute_fillet_arc(contour, self.hover_corner_index, r)
                if arc:
                    a_pt, b_pt, arc_pts = arc
                    pen = QtGui.QPen(QtGui.QColor(0, 255, 200), 2, QtCore.Qt.DashLine)
                    p.setPen(pen)
                    p.setBrush(QtCore.Qt.NoBrush)
                    wpts = [self.image_to_widget(pt) for pt in arc_pts]
                    if wpts:
                        path = QtGui.QPainterPath()
                        path.moveTo(wpts[0])
                        for pt in wpts[1:]:
                            path.lineTo(pt)
                        p.drawPath(path)

        # in-progress contour
        if self.current_contour:
            pen = QtGui.QPen(QtGui.QColor(80, 160, 200), 2, QtCore.Qt.DashLine)
            p.setPen(pen)
            pts = [self.image_to_widget(q) for q in self.current_contour]
            if self._last_mouse_pos is not None:
                pts.append(QtCore.QPointF(self._last_mouse_pos.x(), self._last_mouse_pos.y()))
            poly = QtGui.QPolygonF(pts)
            p.drawPolyline(poly)

        # geometric shape preview
        if (self.active_tool == 'add_contour' and 
            self.contour_mode in ['circle', 'ellipse', 'rectangle'] and 
            self.shape_start_point is not None and 
            self.shape_current_point is not None):
            
            pen = QtGui.QPen(QtGui.QColor(80, 160, 200), 2, QtCore.Qt.DashLine)
            p.setPen(pen)
            p.setBrush(QtGui.QBrush(QtGui.QColor(80, 160, 200, 30)))
            
            if self.contour_mode == 'circle':
                preview_points = self.generate_circle_contour(self.shape_start_point, self.shape_current_point)
            elif self.contour_mode == 'ellipse':
                preview_points = self.generate_ellipse_contour(self.shape_start_point, self.shape_current_point)
            elif self.contour_mode == 'rectangle':
                preview_points = self.generate_rectangle_contour(self.shape_start_point, self.shape_current_point)
            
            if preview_points:
                pts = [self.image_to_widget(q) for q in preview_points]
                poly = QtGui.QPolygonF([QtCore.QPointF(pt.x(), pt.y()) for pt in pts])
                p.drawPolygon(poly)

        # measuring - show line when actively measuring or when showing saved line for editing
        if (self._measuring or self._showing_saved_measure) and self._measure_start and self._measure_end:
            sp = self.image_to_widget(self._measure_start)
            ep = self.image_to_widget(self._measure_end)
            pen = QtGui.QPen(QtGui.QColor(255, 200, 0), 2)
            p.setPen(pen)
            p.drawLine(QtCore.QPointF(sp.x(), sp.y()), QtCore.QPointF(ep.x(), ep.y()))
            p.setBrush(QtGui.QColor(255, 200, 0))
            p.drawEllipse(QtCore.QPointF(sp.x(), sp.y()), 5, 5)
            p.drawEllipse(QtCore.QPointF(ep.x(), ep.y()), 5, 5)

        # ruler - show current drawing line
        if self._ruler_drawing and self._ruler_start and self._ruler_end:
            sp = self.image_to_widget(self._ruler_start)
            ep = self.image_to_widget(self._ruler_end)
            pen = QtGui.QPen(QtGui.QColor(255, 120, 60), 2)  # Orange color for ruler
            p.setPen(pen)
            p.drawLine(QtCore.QPointF(sp.x(), sp.y()), QtCore.QPointF(ep.x(), ep.y()))
            p.setBrush(QtGui.QColor(255, 120, 60))
            p.drawEllipse(QtCore.QPointF(sp.x(), sp.y()), 4, 4)
            p.drawEllipse(QtCore.QPointF(ep.x(), ep.y()), 4, 4)

        # ruler lines - show all saved ruler lines with dimensions
        for i, ruler_line in enumerate(self.ruler_lines):
            # Check if this ruler line is hidden
            try:
                mw = self.window()
                # Find ruler line index in layers (rulers come after contours)
                ruler_layer_index = len(self.contours) + i
                is_hidden = mw.layers_panel.is_layer_hidden(ruler_layer_index) if hasattr(mw, 'layers_panel') else False
            except Exception:
                is_hidden = False
            
            # Skip hidden ruler lines
            if is_hidden:
                continue
                
            sp = self.image_to_widget(ruler_line['start'])
            ep = self.image_to_widget(ruler_line['end'])
            
            # Highlight the line being edited
            if i == self._editing_ruler_index:
                pen = QtGui.QPen(QtGui.QColor(255, 150, 0), 3)  # Brighter/thicker for editing
                p.setBrush(QtGui.QColor(255, 150, 0))
                # Draw larger handles for editing
                p.setPen(pen)
                p.drawLine(QtCore.QPointF(sp.x(), sp.y()), QtCore.QPointF(ep.x(), ep.y()))
                p.drawEllipse(QtCore.QPointF(sp.x(), sp.y()), 6, 6)
                p.drawEllipse(QtCore.QPointF(ep.x(), ep.y()), 6, 6)
            else:
                pen = QtGui.QPen(QtGui.QColor(255, 80, 40), 2)  # Normal color for saved lines
                p.setPen(pen)
                p.drawLine(QtCore.QPointF(sp.x(), sp.y()), QtCore.QPointF(ep.x(), ep.y()))
            
            # Draw dimension text
            mid_x = (sp.x() + ep.x()) / 2
            mid_y = (sp.y() + ep.y()) / 2
            real_length = ruler_line['real_length_mm']
            
            # Format dimension text
            if real_length >= 1000:
                dim_text = f"{real_length/1000:.2f}m"
            elif real_length >= 1:
                dim_text = f"{real_length:.1f}mm"
            else:
                dim_text = f"{real_length:.2f}mm"
            
            # Draw text background for readability
            font = QtGui.QFont('Arial', 9)
            p.setFont(font)
            text_rect = p.boundingRect(QtCore.QRect(), QtCore.Qt.AlignCenter, dim_text)
            text_rect.moveCenter(QtCore.QPoint(int(mid_x), int(mid_y - 15)))
            
            p.setBrush(QtGui.QColor(0, 0, 0, 150))  # Semi-transparent black background
            p.setPen(QtCore.Qt.NoPen)
            p.drawRect(text_rect.adjusted(-3, -1, 3, 1))
            
            # Draw text
            p.setPen(QtGui.QColor(255, 255, 255))  # White text
            p.drawText(text_rect, QtCore.Qt.AlignCenter, dim_text)

        # loupe: show during handle drag, drawing mode (when over image), measurement
        show_loupe_basic = (self.dragging_handle is not None) or self._measuring
        # Drawing mode: show loupe only when cursor is inside gold region (image area)
        show_loupe_drawing = (self.is_in_drawing_mode() and 
                             self._last_mouse_pos and 
                             self.is_point_over_image(self._last_mouse_pos))
        # Shape editing mode: show loupe during active editing
        show_loupe_editing = self.is_in_shape_editing_mode()
        # Set Measure mode: show loupe when mode is active and cursor is over image (like drawing mode)
        # Include both when measuring and when just in set_size mode
        show_loupe_set_measure = (self.active_tool == 'set_size' and 
                                 self._last_mouse_pos and 
                                 self.is_point_over_image(self._last_mouse_pos))
        # Edit measure mode: show loupe when editing existing measurement line or waiting for dialog
        show_loupe_edit_measure = (self._dragging_measure_point is not None or 
                                  self._pending_measurement or
                                  (self._showing_saved_measure and self._last_mouse_pos is not None))
        # Ruler mode: show loupe when drawing ruler lines
        show_loupe_ruler = (self.active_tool == 'ruler' and 
                           self._last_mouse_pos and 
                           self.is_point_over_image(self._last_mouse_pos))
        # Edit ruler mode: show loupe when editing existing ruler line points
        show_loupe_edit_ruler = (self._dragging_ruler_point is not None)
        
        # Combine all loupe conditions - Set Measure mode should always show loupe when over image
        show_loupe = (show_loupe_basic or show_loupe_drawing or show_loupe_editing or 
                     show_loupe_set_measure or show_loupe_edit_measure or show_loupe_ruler or show_loupe_edit_ruler)
        
        # For loupe positioning: use actual mouse position, with fallback for editing mode
        loupe_pos = self._last_mouse_pos
        
        # Special loupe positioning for geometric shape editing
        if (self.dragging_contour and 
            self.editing_contour_index >= 0 and 
            self.editing_contour_index < len(self.contour_types)):
            
            contour_type = self.contour_types[self.editing_contour_index]
            if contour_type in ['circle', 'ellipse'] and self.editing_contour_index < len(self.geometric_centers):
                center = self.geometric_centers[self.editing_contour_index]
                if center:
                    # Show loupe at center position (where the X crosshair is)
                    loupe_pos = self.image_to_widget(center)
        
        if show_loupe_editing and not loupe_pos:
            # In editing mode, if no mouse position, use center of image area
            if self._pixmap:
                img_center_x = self._offset.x() + (self._pixmap.width() * self._zoom) / 2
                img_center_y = self._offset.y() + (self._pixmap.height() * self._zoom) / 2
                loupe_pos = QtCore.QPointF(img_center_x, img_center_y)
            else:
                loupe_pos = QtCore.QPointF(self.width() / 2, self.height() / 2)
        
        if (loupe_pos is not None) and (self._pixmap is not None) and show_loupe:
            try:
                src_radius = 32
                mag = 4
                img_pt = self.widget_to_image(loupe_pos)
                cx, cy = int(img_pt.x()), int(img_pt.y())
                pix = self._pixmap
                
                # Create virtual expanded source with margin for consistent loupe behavior
                margin_size = src_radius
                expanded_rect = QtCore.QRect(cx - src_radius, cy - src_radius, src_radius * 2, src_radius * 2)
                
                # Create expanded pixmap with black margins
                expanded_pixmap = QtGui.QPixmap(expanded_rect.size())
                expanded_pixmap.fill(QtCore.Qt.black)
                
                # Calculate intersection with actual image
                actual_rect = expanded_rect.intersected(pix.rect())
                
                # If no intersection (point outside image), show center of image instead
                if actual_rect.isEmpty():
                    # Fallback: show center of image
                    center_x = pix.width() // 2
                    center_y = pix.height() // 2
                    expanded_rect = QtCore.QRect(center_x - src_radius, center_y - src_radius, src_radius * 2, src_radius * 2)
                    actual_rect = expanded_rect.intersected(pix.rect())
                
                if not actual_rect.isEmpty():
                    # Copy actual image data to expanded pixmap
                    painter = QtGui.QPainter(expanded_pixmap)
                    painter.setRenderHint(QtGui.QPainter.SmoothPixmapTransform, True)
                    
                    # Calculate offset where to place the actual image data
                    offset_x = actual_rect.x() - expanded_rect.x()
                    offset_y = actual_rect.y() - expanded_rect.y()
                    
                    actual_sub = pix.copy(actual_rect)
                    painter.drawPixmap(offset_x, offset_y, actual_sub)
                    painter.end()
                
                # Fixed loupe size
                fixed_size = src_radius * 2 * mag
                tw, th = fixed_size, fixed_size
                margin = 12
                
                # Smart positioning: avoid cursor overlap
                cursor_x = loupe_pos.x() if hasattr(loupe_pos, 'x') else loupe_pos.x()
                cursor_y = loupe_pos.y() if hasattr(loupe_pos, 'y') else loupe_pos.y()
                
                # Default to bottom-right
                x = self.width() - tw - margin
                y = self.height() - th - margin
                
                # Check if cursor overlaps with loupe region
                loupe_rect = QtCore.QRectF(x - 4, y - 4, tw + 8, th + 8)
                if loupe_rect.contains(cursor_x, cursor_y):
                    # Move to opposite corner (top-left)
                    x = margin
                    y = margin

                outer = QtCore.QRectF(x - 4, y - 4, tw + 8, th + 8)
                p.setRenderHint(QtGui.QPainter.Antialiasing, True)
                p.setBrush(QtGui.QColor(10, 10, 10, 200))
                p.setPen(QtGui.QPen(QtGui.QColor(200, 200, 200), 1))
                p.drawEllipse(outer)

                # Scale the expanded pixmap to loupe size
                loupe_content = expanded_pixmap.scaled(fixed_size, fixed_size, QtCore.Qt.IgnoreAspectRatio, QtCore.Qt.SmoothTransformation)

                clip_path = QtGui.QPainterPath()
                clip_path.addEllipse(QtCore.QRectF(x, y, tw, th))
                p.setClipPath(clip_path)
                p.drawPixmap(QtCore.QRect(x, y, tw, th), loupe_content)
                
                # Draw contours in loupe with transparency
                if self.contours:
                    # Get the image region that corresponds to the loupe area
                    image_region_x = expanded_rect.x()
                    image_region_y = expanded_rect.y()
                    loupe_scale = fixed_size / (src_radius * 2)
                    
                    for contour in self.contours:
                        if len(contour) < 2:
                            continue
                        
                        # Convert contour points to loupe coordinates
                        loupe_points = []
                        for pt in contour:
                            # Transform from image coordinates to loupe coordinates
                            loupe_pt_x = (pt.x() - image_region_x) * loupe_scale + x
                            loupe_pt_y = (pt.y() - image_region_y) * loupe_scale + y
                            loupe_points.append(QtCore.QPointF(loupe_pt_x, loupe_pt_y))
                        
                        if len(loupe_points) >= 2:
                            # Draw contour with 30% transparency
                            contour_pen = QtGui.QPen(QtGui.QColor(255, 165, 0, int(255 * 0.3)), 2)
                            p.setPen(contour_pen)
                            
                            # Draw lines between points
                            for i in range(len(loupe_points)):
                                next_i = (i + 1) % len(loupe_points)
                                p.drawLine(loupe_points[i], loupe_points[next_i])
                
                p.setClipping(False)

                frame_pen = QtGui.QPen(QtGui.QColor(220, 220, 220), 2)
                p.setPen(frame_pen)
                p.setBrush(QtCore.Qt.NoBrush)
                p.drawEllipse(QtCore.QRectF(x, y, tw, th))

                # Crosshair always in center - cursor is always centered in virtual expanded rect
                cxw = x + tw / 2
                cyw = y + th / 2
                ch_pen = QtGui.QPen(QtGui.QColor(255, 80, 80), 1)
                p.setPen(ch_pen)
                hl = max(6, tw * 0.08)
                p.drawLine(QtCore.QPointF(cxw - hl, cyw), QtCore.QPointF(cxw + hl, cyw))
                p.drawLine(QtCore.QPointF(cxw, cyw - hl), QtCore.QPointF(cxw, cyw + hl))
                p.setBrush(QtGui.QColor(255, 80, 80))
                p.drawEllipse(QtCore.QPointF(cxw, cyw), 2.5, 2.5)
            except Exception as e:
                # Keep error logging for troubleshooting
                print(f"❌ LOUPE DRAW ERROR: {e}")
                pass

    def paint_scale_reference(self, p: QtGui.QPainter):
        """Paint scale reference bar in top-right corner"""
        if not self.main_window or not hasattr(self.main_window, 'pixels_per_mm') or self.main_window.pixels_per_mm is None:
            return
            
    # Silent in normal use; no debug print
        
        pixels_per_mm = self.main_window.pixels_per_mm
        
        # Calculate reference scale (approximately 1/10 of last set measurement)
        # Smart scaling: 1mm, 2mm, 5mm, 10mm, 20mm, 50mm, 100mm etc.
        if hasattr(self.main_window, 'last_measurement_mm') and self.main_window.last_measurement_mm:
            base_size = self.main_window.last_measurement_mm / 10.0
        else:
            base_size = 10.0  # Default 10mm
            
        # Round to nice values
        if base_size >= 100:
            reference_mm = round(base_size / 100) * 100
        elif base_size >= 10:
            reference_mm = round(base_size / 10) * 10
        elif base_size >= 1:
            reference_mm = round(base_size)
        else:
            reference_mm = round(base_size * 10) / 10
            
        # Ensure minimum 1mm
        reference_mm = max(1.0, reference_mm)
        
        # Calculate pixel length for this reference
        reference_pixels = reference_mm * pixels_per_mm
        
        # Position in top-right corner
        margin = 20
        bar_height = 4
        text_height = 16
        
        widget_rect = self.rect()
        bar_end_x = widget_rect.width() - margin
        bar_start_x = bar_end_x - reference_pixels
        bar_y = margin + text_height
        
        # Only draw if bar fits on screen and is reasonable size
        if reference_pixels > 10 and bar_start_x > margin:
            # Background
            bg_rect = QtCore.QRectF(bar_start_x - 5, margin - 2, reference_pixels + 10, text_height + bar_height + 4)
            p.fillRect(bg_rect, QtGui.QColor(0, 0, 0, 120))
            
            # Scale bar
            bar_pen = QtGui.QPen(QtGui.QColor(255, 255, 255), bar_height)
            bar_pen.setCapStyle(QtCore.Qt.FlatCap)
            p.setPen(bar_pen)
            p.drawLine(QtCore.QPointF(bar_start_x, bar_y), QtCore.QPointF(bar_end_x, bar_y))
            
            # End marks
            mark_pen = QtGui.QPen(QtGui.QColor(255, 255, 255), 1)
            p.setPen(mark_pen)
            p.drawLine(QtCore.QPointF(bar_start_x, bar_y - 3), QtCore.QPointF(bar_start_x, bar_y + 3))
            p.drawLine(QtCore.QPointF(bar_end_x, bar_y - 3), QtCore.QPointF(bar_end_x, bar_y + 3))
            
            # Text label
            text_pen = QtGui.QPen(QtGui.QColor(255, 255, 255))
            p.setPen(text_pen)
            p.setFont(QtGui.QFont("Arial", 10, QtGui.QFont.Bold))
            
            # Format text nicely
            if reference_mm >= 1000:
                text = f"{reference_mm/1000:.0f}m"
            elif reference_mm >= 1:
                if reference_mm == int(reference_mm):
                    text = f"{int(reference_mm)}mm"
                else:
                    text = f"{reference_mm:.1f}mm"
            else:
                text = f"{reference_mm:.1f}mm"
                
            text_rect = QtCore.QRectF(bar_start_x, margin - 2, reference_pixels, text_height)
            p.drawText(text_rect, QtCore.Qt.AlignCenter, text)

        # cursor reticle
        try:
            self.paint_cursor_reticle(p)
        except Exception:
            pass
            
        # scale reference bar (after scale is set)
        try:
            self.paint_scale_reference(p)
        except Exception:
            pass
        
        # CRITICAL: Always close QPainter to avoid "cannot destroy paint device" errors
        p.end()

    def wheelEvent(self, event):
        if not self._pixmap:
            return
        delta = event.angleDelta().y() / 120.0
        factor = 1.0 + 0.15 * delta
        old = self._zoom
        self._zoom = max(0.01, min(100.0, self._zoom * factor))
        self._user_zoomed = True
        pos = event.position()
        img_before = self.widget_to_image(pos)
        self._offset = QtCore.QPoint(self._offset.x() - int((self._zoom - old) * img_before.x()),
                                     self._offset.y() - int((self._zoom - old) * img_before.y()))
        self.update()

    def resizeEvent(self, event):
        # Only auto-fit if user hasn't manually zoomed AND we don't need to preserve exact size
        if not self._user_zoomed and not self.preserve_exact_size:
            self.fit_to_view()
        super().resizeEvent(event)

    def mousePressEvent(self, event):
        try:
            self._last_mouse_pos = event.position()
        except Exception:
            self._last_mouse_pos = event.pos()
        try:
            self._cursor_pos = event.position()
        except Exception:
            self._cursor_pos = QtCore.QPointF(event.pos().x(), event.pos().y())

        if event.button() == QtCore.Qt.MiddleButton:
            self._drag_pos = event.pos()
            self.setCursor(QtCore.Qt.ClosedHandCursor)
            return

        if event.button() == QtCore.Qt.LeftButton:
            # Priority: Rounded corners green-dot drag when editing polygon/rectangle
            if self.editing_contour_index >= 0:
                contour_index, corner_index = self.get_corner_at_pos(event.pos())
                if contour_index >= 0 and corner_index >= 0:
                    self.dragging_corner_radius = True
                    self.drag_contour_index = contour_index
                    self.drag_corner_index = corner_index
                    self.drag_start_pos = event.pos()

                    self.hover_corner_index = corner_index

                    self._ensure_corner_radii(contour_index)
                    contour = self.contours[contour_index]
                    corner_pt = contour[corner_index]
                    corner_widget = self.image_to_widget(corner_pt)
                    initial_dist = QtCore.QLineF(corner_widget, event.pos()).length()
                    image_distance = initial_dist / max(1e-6, self.zoom_factor)
                    initial_r = self._clamp_corner_radius(contour, corner_index, max(0.0, image_distance))
                    if corner_index < len(self.corner_radii[contour_index]):
                        self.corner_radii[contour_index][corner_index] = initial_r

                    self.update_editing_handles()
                    self.update()
                    return
            # Handle contour editing mode
            if self.editing_contour_index >= 0:
                # Check if clicking on a vertex handle
                handle_index = self.get_handle_at_pos(event.pos())
                if handle_index >= 0:
                    contour = self.contours[self.editing_contour_index]
                    ctype = self.contour_types[self.editing_contour_index] if self.editing_contour_index < len(self.contour_types) else 'polygon'
                    
                    # For rectangles, distinguish between vertex handles (0-3) and midpoint handles (4-7)
                    if ctype == 'rectangle' and len(contour) == 4:
                        if handle_index < 4:
                            # Vertex handle - normal vertex dragging
                            self.dragging_vertex_index = handle_index
                        else:
                            # Midpoint handle - side editing mode
                            self.dragging_side_index = handle_index - 4  # Side index 0-3
                            self.dragging_vertex_index = -1  # Not dragging a vertex
                    else:
                        # Regular polygon or other shape
                        self.dragging_vertex_index = handle_index
                    
                    # Ctrl + click on a polygon/rectangle vertex to start rounding drag
                    if (event.button() == QtCore.Qt.LeftButton and 
                        (event.modifiers() & QtCore.Qt.ControlModifier) and 
                        ctype in ['polygon', 'rectangle'] and
                        handle_index < len(contour)):  # Only for vertex handles, not midpoints
                        self.dragging_round_corner = True
                        self._rounding_vertex_index = handle_index
                        self._ensure_corner_radii(self.editing_contour_index)
                        if self.main_window:
                            self.main_window.update_corner_label_visible(True)
                    self.update()
                    return
                
                # Check if clicking inside contour for whole contour dragging
                if self.is_point_in_contour(event.pos()):
                    self.dragging_contour = True
                    self.drag_start_pos = event.pos()
                    self.setCursor(QtCore.Qt.ClosedHandCursor)
                    return
                
                # Click outside - exit editing mode
                self.clear_editing_contour()
                self.update()
                return

            # No separate rounded-corners mode anymore

            if self.active_tool == 'quad' and self.quad:
                for i, q in enumerate(self.quad):
                    wpt = self.image_to_widget(q)
                    if QtCore.QLineF(event.pos(), wpt).length() <= self.handle_radius + 4:
                        self.dragging_handle = i
                        return
                
                # Right click on quad to set manual dimensions
                if event.button() == QtCore.Qt.RightButton:
                    self.show_quad_dimensions_dialog()
                    return

            if self.active_tool == 'set_size':
                img_pt = self.widget_to_image(event.pos())
                
                # Check if we're clicking on existing measure points (for editing saved line)
                if self._showing_saved_measure and self._measure_start and self._measure_end:
                    start_widget = self.image_to_widget(self._measure_start)
                    end_widget = self.image_to_widget(self._measure_end)
                    
                    # Check if clicking near start point
                    if QtCore.QLineF(event.pos(), start_widget).length() <= self.handle_radius + 4:
                        self._dragging_measure_point = 'start'
                        self._measuring = True  # Enable measuring mode for dragging
                        return
                    # Check if clicking near end point  
                    elif QtCore.QLineF(event.pos(), end_widget).length() <= self.handle_radius + 4:
                        self._dragging_measure_point = 'end'
                        self._measuring = True  # Enable measuring mode for dragging
                        return
                
                # Start new measurement (either first time or clicking elsewhere when showing saved line)
                self._measuring = True
                self._showing_saved_measure = False
                self._measure_start = QtCore.QPointF(img_pt.x(), img_pt.y())
                self._measure_end = QtCore.QPointF(img_pt.x(), img_pt.y())
                self._dragging_measure_point = None
                if self.main_window:
                    self.main_window.update_mode_label()
                self.update()
                return

            if self.active_tool == 'ruler':
                # Check if we have pixels_per_mm calibration from Set Measure
                parent_window = self.parent()
                if not (parent_window and hasattr(parent_window, 'pixels_per_mm') and parent_window.pixels_per_mm):
                    QtWidgets.QMessageBox.warning(self, 'Ruler Tool', 
                        'Please use "Set Measure" first to calibrate the scale before using the Ruler tool.')
                    return
                
                img_pt = self.widget_to_image(event.pos())
                
                # Check if we're clicking on existing ruler line endpoints (for editing)
                for i, ruler_line in enumerate(self.ruler_lines):
                    start_widget = self.image_to_widget(ruler_line['start'])
                    end_widget = self.image_to_widget(ruler_line['end'])
                    
                    # Right click to delete ruler line
                    if event.button() == QtCore.Qt.RightButton:
                        # Check if clicking on the line (within reasonable distance)
                        line_widget = QtCore.QLineF(start_widget, end_widget)
                        distance_to_line = self.distance_point_to_line(event.pos(), line_widget)
                        if distance_to_line <= 10:  # 10 pixel tolerance
                            reply = QtWidgets.QMessageBox.question(
                                self, 'Delete Ruler Line', 
                                f'Delete ruler line ({ruler_line["real_length_mm"]:.1f}mm)?',
                                QtWidgets.QMessageBox.Yes | QtWidgets.QMessageBox.No,
                                QtWidgets.QMessageBox.No
                            )
                            if reply == QtWidgets.QMessageBox.Yes:
                                self.ruler_lines.pop(i)
                                self.update()
                            return
                    
                    # Left click to edit endpoints
                    elif event.button() == QtCore.Qt.LeftButton:
                        # Check if clicking near start point
                        if QtCore.QLineF(event.pos(), start_widget).length() <= self.handle_radius + 4:
                            self._editing_ruler_index = i
                            self._dragging_ruler_point = 'start'
                            if self.main_window:
                                self.main_window.update_mode_label()
                            return
                        # Check if clicking near end point  
                        elif QtCore.QLineF(event.pos(), end_widget).length() <= self.handle_radius + 4:
                            self._editing_ruler_index = i
                            self._dragging_ruler_point = 'end'
                            if self.main_window:
                                self.main_window.update_mode_label()
                            return
                
                # Start drawing new ruler line (if not clicking on existing endpoints)
                self._ruler_drawing = True
                self._ruler_start = QtCore.QPointF(img_pt.x(), img_pt.y())
                self._ruler_end = QtCore.QPointF(img_pt.x(), img_pt.y())
                self.update()
                return

            if self.active_tool == 'add_contour':
                img_pt = self.widget_to_image(event.pos())
                
                if self.contour_mode == 'polygon':
                    # Original polygon drawing logic
                    if event.modifiers() & QtCore.Qt.ControlModifier:
                        if self.current_contour:
                            self.current_contour.pop()
                            self.update()
                        return

                    new_pt = QtCore.QPointF(img_pt.x(), img_pt.y())
                    if self.current_contour:
                        start = self.current_contour[0]
                        sx, sy = self.image_to_widget(start).x(), self.image_to_widget(start).y()
                        dist_px = QtCore.QLineF(event.pos(), QtCore.QPointF(sx, sy)).length()
                        if dist_px <= 12:
                            poly_px = [(p.x(), p.y()) for p in self.current_contour]
                            valid = True
                            reason = ''
                            fixed_contour = None
                            
                            if Polygon is not None and len(poly_px) >= 4:
                                shp = Polygon(poly_px)
                                if not shp.is_valid:
                                    # Try to automatically fix self-intersections
                                    fixed_contour = fix_self_intersections(self.current_contour)
                                    if fixed_contour:
                                        # Show success message
                                        reply = QtWidgets.QMessageBox.information(
                                            self, 'Contour Fixed', 
                                            'Self-intersections detected and automatically fixed!\n\nWould you like to use the corrected contour?',
                                            QtWidgets.QMessageBox.Yes | QtWidgets.QMessageBox.No,
                                            QtWidgets.QMessageBox.Yes
                                        )
                                        if reply == QtWidgets.QMessageBox.Yes:
                                            # Use the fixed contour
                                            self.contours.append(fixed_contour)
                                            
                                            # Store contour type (polygon)
                                            self.contour_types.append('polygon')
                                            self.geometric_centers.append(None)
                                            self.geometric_radii.append(None)
                                            
                                            self.current_contour = []
                                            # Update mode label to exit editing mode
                                            if hasattr(self, 'main_window') and self.main_window:
                                                self.main_window.update_mode_label()
                                            self._last_mouse_pos = None
                                            try:
                                                mw = self.window()
                                                if hasattr(mw, 'add_layer'):
                                                    mw.add_layer(self.contours[-1])
                                            except Exception as e:
                                                print(f"Layer add error: {e}")
                                            self.update()
                                            return
                                        else:
                                            # User rejected fix, show original error
                                            valid = False
                                            reason = explain_validity(shp) if explain_validity else 'Self-intersections detected'
                                    else:
                                        # Auto-fix failed
                                        valid = False
                                        reason = f"Self-intersections detected and could not be automatically fixed: {explain_validity(shp) if explain_validity else 'Invalid polygon'}"
                                elif shp.area <= 0.0:
                                    valid = False
                                    reason = 'Zero area'
                            else:
                                if len(poly_px) < 3:
                                    valid = False
                                    reason = 'Need at least 3 vertices'
                                else:
                                    a = 0.0
                                    for i in range(len(poly_px)):
                                        x1, y1 = poly_px[i]
                                        x2, y2 = poly_px[(i + 1) % len(poly_px)]
                                        a += x1 * y2 - x2 * y1
                                    area = abs(a) * 0.5
                                    if area <= 1e-6:
                                        valid = False
                                        reason = 'Area too small'

                            if not valid:
                                QtWidgets.QMessageBox.warning(self, 'Contour', f'Invalid contour: {reason}')
                                return

                            self.contours.append(self.current_contour.copy())
                            
                            # Store contour type (polygon)
                            self.contour_types.append('polygon')
                            self.geometric_centers.append(None)
                            self.geometric_radii.append(None)
                            
                            self.current_contour = []
                            # Update mode label to exit editing mode
                            if hasattr(self, 'main_window') and self.main_window:
                                self.main_window.update_mode_label()
                            self._last_mouse_pos = None
                            try:
                                mw = self.window()
                                if hasattr(mw, 'add_layer'):
                                    mw.add_layer(self.contours[-1])
                            except Exception:
                                pass
                            self.update()
                            return

                    self.current_contour.append(new_pt)
                    # Update mode label to show editing mode
                    if hasattr(self, 'main_window') and self.main_window:
                        self.main_window.update_mode_label()
                    self.update()
                    return
                    
                elif self.contour_mode in ['circle', 'ellipse', 'rectangle']:
                    # Geometric shapes: first click sets start point
                    if self.shape_start_point is None:
                        self.shape_start_point = QtCore.QPointF(img_pt.x(), img_pt.y())
                        self.shape_current_point = self.shape_start_point
                        # Update mode label to show editing mode
                        if hasattr(self, 'main_window') and self.main_window:
                            self.main_window.update_mode_label()
                        self.update()
                        return

        super().mousePressEvent(event)

    def enterEvent(self, event):
        """Ensure _last_mouse_pos is set when mouse enters widget"""
        cursor_pos = self.mapFromGlobal(QtGui.QCursor.pos())
        self._last_mouse_pos = QtCore.QPointF(cursor_pos.x(), cursor_pos.y())
        self.update()
        super().enterEvent(event)

    def keyPressEvent(self, event):
        """Handle key press events, especially ESC for canceling editing"""
        if event.key() == QtCore.Qt.Key_Escape:
            # Cancel editing mode for polygon
            if self.is_in_shape_editing_mode():
                if self.contour_mode == 'polygon' and len(self.current_contour) > 0:
                    # Cancel polygon drawing
                    self.current_contour = []
                    # Update mode label to exit editing mode
                    if hasattr(self, 'main_window') and self.main_window:
                        self.main_window.update_mode_label()
                    self.update()
                    return
                elif self.contour_mode in ['circle', 'ellipse', 'rectangle'] and self.shape_start_point is not None:
                    # Cancel geometric shape drawing
                    self.shape_start_point = None
                    self.shape_current_point = None
                    # Update mode label to exit editing mode
                    if hasattr(self, 'main_window') and self.main_window:
                        self.main_window.update_mode_label()
                    self.update()
                    return
        
        super().keyPressEvent(event)

    def mouseMoveEvent(self, event):
        try:
            self._last_mouse_pos = event.position()
        except Exception:
            self._last_mouse_pos = event.pos()
        try:
            self._cursor_pos = event.position()
        except Exception:
            self._cursor_pos = QtCore.QPointF(event.pos().x(), event.pos().y())

        # Handle contour editing
        if event.buttons() & QtCore.Qt.LeftButton:
            # Handle dragging corner radius
            if self.dragging_corner_radius:
                if (self.drag_contour_index >= 0 and self.drag_corner_index >= 0 and 
                    self.drag_start_pos is not None):
                    
                    # Calculate radius based on distance from corner to current mouse position
                    contour = self.contours[self.drag_contour_index]
                    corner_pos = contour[self.drag_corner_index]
                    corner_widget = self.image_to_widget(corner_pos)
                    
                    # Calculate distance from corner to current mouse position
                    distance = QtCore.QLineF(corner_widget, event.pos()).length()
                    
                    # Convert widget distance to image distance
                    zoom = self.zoom_factor
                    image_distance = distance / zoom
                    
                    # Calculate radius (distance represents the desired radius)
                    radius = max(0.0, image_distance)
                    radius = self._clamp_corner_radius(contour, self.drag_corner_index, radius)
                    
                    # Apply radius in real-time
                    self._ensure_corner_radii(self.drag_contour_index)
                    self.corner_radii[self.drag_contour_index][self.drag_corner_index] = radius
                    
                    # Update status display
                    if self.main_window:
                        if self.main_window.pixels_per_mm:
                            mm = radius / float(self.main_window.pixels_per_mm)
                            self.main_window.update_corner_label(f"Corner r: {mm:.2f} mm")
                        else:
                            self.main_window.update_corner_label(f"Corner r: {radius:.1f} px")
                        self.main_window.update_corner_label_visible(radius > 0)
                    
                    self.update()
                    return
            
            # Dragging a vertex
            if self.dragging_vertex_index >= 0:
                if (self.editing_contour_index >= 0 and 
                    self.editing_contour_index < len(self.contours)):
                    
                    img_pt = self.widget_to_image(event.pos())
                    contour_type = self.contour_types[self.editing_contour_index] if self.editing_contour_index < len(self.contour_types) else 'polygon'
                    
                    if contour_type == 'circle':
                        if self.dragging_vertex_index == 0:
                            # Moving center - move entire circle
                            old_center = self.geometric_centers[self.editing_contour_index]
                            new_center = QtCore.QPointF(img_pt.x(), img_pt.y())
                            delta = QtCore.QPointF(new_center.x() - old_center.x(), new_center.y() - old_center.y())
                            
                            # Update center
                            self.geometric_centers[self.editing_contour_index] = new_center
                            
                            # Move all contour points
                            for i, point in enumerate(self.contours[self.editing_contour_index]):
                                self.contours[self.editing_contour_index][i] = QtCore.QPointF(point.x() + delta.x(), point.y() + delta.y())
                            # Schedule STL preview refresh (moving center changes geometry)
                            if self.main_window:
                                self.main_window.schedule_auto_refresh_stl_preview()
                        elif self.dragging_vertex_index == 1:
                            # Moving radius handle - resize circle
                            center = self.geometric_centers[self.editing_contour_index]
                            dx = img_pt.x() - center.x()
                            dy = img_pt.y() - center.y()
                            new_radius = math.hypot(dx, dy)
                            
                            # Update radius data
                            self.geometric_radii[self.editing_contour_index]['radius'] = new_radius
                            
                            # Regenerate circle contour
                            radius_point = QtCore.QPointF(center.x() + new_radius, center.y())
                            new_contour = self.generate_circle_contour(center, radius_point)
                            self.contours[self.editing_contour_index] = new_contour
                            # Schedule STL preview refresh (radius change)
                            if self.main_window:
                                self.main_window.schedule_auto_refresh_stl_preview()
                            
                    elif contour_type == 'ellipse':
                        center = self.geometric_centers[self.editing_contour_index]
                        if self.dragging_vertex_index == 0:
                            # Moving center - move entire ellipse
                            new_center = QtCore.QPointF(img_pt.x(), img_pt.y())
                            delta = QtCore.QPointF(new_center.x() - center.x(), new_center.y() - center.y())
                            
                            # Update center
                            self.geometric_centers[self.editing_contour_index] = new_center
                            
                            # Move all contour points
                            for i, point in enumerate(self.contours[self.editing_contour_index]):
                                self.contours[self.editing_contour_index][i] = QtCore.QPointF(point.x() + delta.x(), point.y() + delta.y())
                            # Schedule STL preview refresh (moving center changes geometry)
                            if self.main_window:
                                self.main_window.schedule_auto_refresh_stl_preview()
                        elif self.dragging_vertex_index == 1:
                            # Moving RX handle
                            new_rx = abs(img_pt.x() - center.x())
                            ry = self.geometric_radii[self.editing_contour_index]['ry']
                            
                            # Update radius data
                            self.geometric_radii[self.editing_contour_index]['rx'] = new_rx
                            
                            # Regenerate ellipse
                            end_point = QtCore.QPointF(center.x() + new_rx, center.y() + ry)
                            new_contour = self.generate_ellipse_contour(center, end_point)
                            self.contours[self.editing_contour_index] = new_contour
                            # Schedule STL preview refresh (rx change)
                            if self.main_window:
                                self.main_window.schedule_auto_refresh_stl_preview()
                        elif self.dragging_vertex_index == 2:
                            # Moving RY handle
                            rx = self.geometric_radii[self.editing_contour_index]['rx']
                            new_ry = abs(img_pt.y() - center.y())
                            
                            # Update radius data
                            self.geometric_radii[self.editing_contour_index]['ry'] = new_ry
                            
                            # Regenerate ellipse
                            end_point = QtCore.QPointF(center.x() + rx, center.y() + new_ry)
                            new_contour = self.generate_ellipse_contour(center, end_point)
                            self.contours[self.editing_contour_index] = new_contour
                            # Schedule STL preview refresh (ry change)
                            if self.main_window:
                                self.main_window.schedule_auto_refresh_stl_preview()
                    else:
                        # Regular polygon/rectangle vertex editing
                        if self.dragging_vertex_index < len(self.contours[self.editing_contour_index]):
                            self.contours[self.editing_contour_index][self.dragging_vertex_index] = QtCore.QPointF(img_pt.x(), img_pt.y())
                            # Schedule STL preview refresh (vertex move)
                            if self.main_window:
                                self.main_window.schedule_auto_refresh_stl_preview()
                    
                    self.update_editing_handles()
                    self.update()
                return
            
            # Dragging a rectangle side
            if self.dragging_side_index >= 0:
                if (self.editing_contour_index >= 0 and 
                    self.editing_contour_index < len(self.contours)):
                    
                    contour_type = self.contour_types[self.editing_contour_index] if self.editing_contour_index < len(self.contour_types) else 'polygon'
                    
                    if contour_type == 'rectangle' and len(self.contours[self.editing_contour_index]) == 4:
                        img_pt = self.widget_to_image(event.pos())
                        contour = self.contours[self.editing_contour_index]
                        side_idx = self.dragging_side_index
                        
                        # Get the two vertices of the side being dragged
                        v1_idx = side_idx
                        v2_idx = (side_idx + 1) % 4
                        v1 = contour[v1_idx]
                        v2 = contour[v2_idx]
                        
                        # Calculate the side vector and its perpendicular
                        side_vec = QtCore.QPointF(v2.x() - v1.x(), v2.y() - v1.y())
                        side_len = math.hypot(side_vec.x(), side_vec.y())
                        if side_len > 1e-6:
                            # Normalized side vector
                            side_unit = QtCore.QPointF(side_vec.x() / side_len, side_vec.y() / side_len)
                            # Perpendicular vector (normal to the side)
                            perp = QtCore.QPointF(-side_unit.y(), side_unit.x())
                            
                            # Calculate how far to move the side
                            midpoint = QtCore.QPointF((v1.x() + v2.x()) / 2, (v1.y() + v2.y()) / 2)
                            to_mouse = QtCore.QPointF(img_pt.x() - midpoint.x(), img_pt.y() - midpoint.y())
                            move_dist = to_mouse.x() * perp.x() + to_mouse.y() * perp.y()
                            
                            # Move the two vertices of this side
                            new_v1 = QtCore.QPointF(v1.x() + move_dist * perp.x(), v1.y() + move_dist * perp.y())
                            new_v2 = QtCore.QPointF(v2.x() + move_dist * perp.x(), v2.y() + move_dist * perp.y())
                            contour[v1_idx] = new_v1
                            contour[v2_idx] = new_v2
                            
                            # Schedule STL preview refresh (side move)
                            if self.main_window:
                                self.main_window.schedule_auto_refresh_stl_preview()
                    
                    self.update_editing_handles()
                    self.update()
                return
            
            # Dragging entire contour
            if self.dragging_contour and self.drag_start_pos:
                delta = event.pos() - self.drag_start_pos
                delta_img = self.widget_to_image_delta(delta)
                
                if (self.editing_contour_index >= 0 and 
                    self.editing_contour_index < len(self.contours)):
                    
                    contour_type = self.contour_types[self.editing_contour_index] if self.editing_contour_index < len(self.contour_types) else 'polygon'
                    
                    # Update geometric center if it's a geometric shape
                    if contour_type in ['circle', 'ellipse'] and self.editing_contour_index < len(self.geometric_centers):
                        center = self.geometric_centers[self.editing_contour_index]
                        if center:
                            new_center = QtCore.QPointF(center.x() + delta_img.x(), center.y() + delta_img.y())
                            self.geometric_centers[self.editing_contour_index] = new_center
                    
                    # Move all points in the contour
                    contour = self.contours[self.editing_contour_index]
                    for i, point in enumerate(contour):
                        contour[i] = QtCore.QPointF(point.x() + delta_img.x(), point.y() + delta_img.y())
                    # Schedule STL preview refresh (whole contour move)
                    if self.main_window:
                        self.main_window.schedule_auto_refresh_stl_preview()
                    
                    self.drag_start_pos = event.pos()
                    self.update_editing_handles()
                    self.update()
                return

        if self._drag_pos is not None and (event.buttons() & QtCore.Qt.MiddleButton):
            delta = event.pos() - self._drag_pos
            self._offset += delta
            self._drag_pos = event.pos()
            self.update()
            return

        if self.dragging_handle is not None and (event.buttons() & QtCore.Qt.LeftButton):
            img_pt = self.widget_to_image(event.pos())
            self.quad[self.dragging_handle] = QtCore.QPointF(img_pt.x(), img_pt.y())
            self.update()
            return

        if self._dragging_measure_point is not None and (event.buttons() & QtCore.Qt.LeftButton):
            img_pt = self.widget_to_image(event.pos())
            if self._dragging_measure_point == 'start':
                self._measure_start = QtCore.QPointF(img_pt.x(), img_pt.y())
            elif self._dragging_measure_point == 'end':
                self._measure_end = QtCore.QPointF(img_pt.x(), img_pt.y())
            self.update()
            return

        if self._dragging_ruler_point is not None and (event.buttons() & QtCore.Qt.LeftButton):
            img_pt = self.widget_to_image(event.pos())
            if self._editing_ruler_index >= 0 and self._editing_ruler_index < len(self.ruler_lines):
                ruler_line = self.ruler_lines[self._editing_ruler_index]
                if self._dragging_ruler_point == 'start':
                    ruler_line['start'] = QtCore.QPointF(img_pt.x(), img_pt.y())
                elif self._dragging_ruler_point == 'end':
                    ruler_line['end'] = QtCore.QPointF(img_pt.x(), img_pt.y())
                
                # Recalculate real length
                dx = ruler_line['end'].x() - ruler_line['start'].x()
                dy = ruler_line['end'].y() - ruler_line['start'].y()
                dist_pixels = math.hypot(dx, dy)
                parent_window = self.parent()
                if parent_window and hasattr(parent_window, 'pixels_per_mm') and parent_window.pixels_per_mm:
                    ruler_line['real_length_mm'] = dist_pixels / parent_window.pixels_per_mm
                
            self.update()
            return

        if self._measuring:
            img_pt = self.widget_to_image(event.pos())
            self._measure_end = QtCore.QPointF(img_pt.x(), img_pt.y())
            self.update()
            return

        if self._ruler_drawing:
            img_pt = self.widget_to_image(event.pos())
            self._ruler_end = QtCore.QPointF(img_pt.x(), img_pt.y())
            self.update()
            return

        if self.active_tool == 'add_contour':
            if self.contour_mode == 'polygon' and self.current_contour:
                self.update()
                return
            elif self.contour_mode in ['circle', 'ellipse', 'rectangle'] and self.shape_start_point is not None:
                # Update preview for geometric shapes
                img_pt = self.widget_to_image(event.pos())
                self.shape_current_point = QtCore.QPointF(img_pt.x(), img_pt.y())
                self.update()
                return
            else:
                # Update for drawing tools
                self.update()
                return

        # Rounded-corner hover detection when editing polygon/rectangle
        self.hover_corner_index = -1
        if self.editing_contour_index >= 0 and self.editing_contour_index < len(self.contours):
            ctype = self.contour_types[self.editing_contour_index] if self.editing_contour_index < len(self.contour_types) else 'polygon'
            if ctype in ['polygon', 'rectangle']:
                # Prefer green-dot hover detection instead of blue vertex handles
                idx_pair = self.get_corner_at_pos(event.pos())
                if idx_pair[0] == self.editing_contour_index:
                    self.hover_corner_index = idx_pair[1]
                else:
                    self.hover_corner_index = -1

        # Update radius while dragging rounded corner (Ctrl-drag)
        if self.dragging_round_corner and self._rounding_vertex_index >= 0 and self.editing_contour_index >= 0:
            ci = self.editing_contour_index
            vi = self._rounding_vertex_index
            contour = self.contours[ci]
            n = len(contour)
            if n >= 3:
                p0 = contour[(vi - 1) % n]; p1 = contour[vi]; p2 = contour[(vi + 1) % n]
                v1 = QtCore.QPointF(p0.x() - p1.x(), p0.y() - p1.y())
                v2 = QtCore.QPointF(p2.x() - p1.x(), p2.y() - p1.y())
                len1 = math.hypot(v1.x(), v1.y()); len2 = math.hypot(v2.x(), v2.y())
                if len1 > 1e-6 and len2 > 1e-6:
                    u1 = QtCore.QPointF(v1.x()/len1, v1.y()/len1)
                    u2 = QtCore.QPointF(v2.x()/len2, v2.y()/len2)
                    dot = max(-1.0, min(1.0, u1.x()*u2.x() + u1.y()*u2.y()))
                    alpha = math.acos(dot)
                    if 1e-3 < alpha < math.pi - 1e-3:
                        bis = QtCore.QPointF(u1.x()+u2.x(), u1.y()+u2.y())
                        bl = math.hypot(bis.x(), bis.y())
                        if bl > 1e-6:
                            bis = QtCore.QPointF(bis.x()/bl, bis.y()/bl)
                            img_pos = self.widget_to_image(event.pos())
                            mvec = QtCore.QPointF(img_pos.x() - p1.x(), img_pos.y() - p1.y())
                            proj = mvec.x()*bis.x() + mvec.y()*bis.y()
                            r = max(0.0, proj * math.sin(alpha/2.0))
                            r = self._clamp_corner_radius(contour, vi, r)
                            self._ensure_corner_radii(ci)
                            self.corner_radii[ci][vi] = r
                            self.update()
                            if self.main_window:
                                if self.main_window.pixels_per_mm:
                                    mm = r / float(self.main_window.pixels_per_mm)
                                    self.main_window.update_corner_label(f"Corner r: {mm:.2f} mm")
                                else:
                                    self.main_window.update_corner_label(f"Corner r: {r:.1f} px")
                                self.main_window.schedule_auto_refresh_stl_preview(150)

        # Update status bar mode label during mouse movement
        if self.main_window:
            self.main_window.update_mode_label()

        # Ensure loupe responsiveness in Set Size mode even when not measuring
        if self.active_tool == 'set_size':
            # Always repaint so border + loupe update with cursor
            self.update()
            return

        super().mouseMoveEvent(event)

    def leaveEvent(self, event):
        """Handle mouse leaving the viewport - reset mouse position for proper border color"""
        self._last_mouse_pos = None
        
        # Force repaint to update border color when cursor leaves viewport
        if self.main_window:
            self.main_window.update_mode_label()
        self.update()
        
        super().leaveEvent(event)

    def mouseReleaseEvent(self, event):
        try:
            self._last_mouse_pos = event.position()
        except Exception:
            self._last_mouse_pos = event.pos()
        try:
            self._cursor_pos = event.position()
        except Exception:
            self._cursor_pos = QtCore.QPointF(event.pos().x(), event.pos().y())

        if event.button() == QtCore.Qt.MiddleButton:
            self._drag_pos = None
            self.setCursor(QtCore.Qt.ArrowCursor)
            return

        # Handle contour editing release
        if event.button() == QtCore.Qt.LeftButton:
            if self.dragging_corner_radius:
                # Finish dragging corner radius
                final_radius = 0.0
                if (self.drag_contour_index >= 0 and self.drag_corner_index >= 0 and
                    self.drag_contour_index < len(self.corner_radii) and
                    self.drag_corner_index < len(self.corner_radii[self.drag_contour_index])):
                    final_radius = self.corner_radii[self.drag_contour_index][self.drag_corner_index]
                
                # Trigger STL refresh
                if self.main_window:
                    self.main_window.schedule_auto_refresh_stl_preview(150)
                
                # Reset drag state
                self.dragging_corner_radius = False
                self.drag_contour_index = -1
                self.drag_corner_index = -1
                self.drag_start_pos = None
                self.update()
                return
            
            if self.dragging_vertex_index >= 0:
                self.dragging_vertex_index = -1
                self.update()
                return
            
            if self.dragging_side_index >= 0:
                self.dragging_side_index = -1
                self.update()
                return
            
            if self.dragging_contour:
                self.dragging_contour = False
                self.drag_start_pos = None
                self.setCursor(QtCore.Qt.ArrowCursor)
                self.update()
                # Schedule a final refresh after drag ends
                if self.main_window:
                    self.main_window.schedule_auto_refresh_stl_preview(50)
                return

        if self.dragging_handle is not None and event.button() == QtCore.Qt.LeftButton:
            self.dragging_handle = None
            self.update()  # Force repaint to hide loupe
            return

        # End rounded-corner drag state and hide label
        if event.button() == QtCore.Qt.LeftButton and self.dragging_round_corner:
            self.dragging_round_corner = False
            self._rounding_vertex_index = -1
            if self.main_window:
                self.main_window.update_corner_label_visible(False)

        if self._dragging_measure_point is not None and event.button() == QtCore.Qt.LeftButton:
            self._dragging_measure_point = None
            # After dragging measure point, finish measurement and save the line
            if self._measure_start and self._measure_end:
                dx = self._measure_end.x() - self._measure_start.x()
                dy = self._measure_end.y() - self._measure_start.y()
                dist = math.hypot(dx, dy)
                # Save the current line for future editing
                self._saved_measure_start = QtCore.QPointF(self._measure_start)
                self._saved_measure_end = QtCore.QPointF(self._measure_end)
                try:
                    self.measurement_finished.emit(float(dist))
                except Exception:
                    pass
            # Keep measuring mode active until dialog is confirmed
            self._pending_measurement = True
            self._showing_saved_measure = True
            if self.main_window:
                self.main_window.update_mode_label()
            self.update()
            return

        if self._dragging_ruler_point is not None and event.button() == QtCore.Qt.LeftButton:
            self._dragging_ruler_point = None
            self._editing_ruler_index = -1
            if self.main_window:
                self.main_window.update_mode_label()
            self.update()
            return

        if self._measuring and event.button() == QtCore.Qt.LeftButton:
            self._pending_measurement = True  # Keep Edit Measure mode until dialog confirmation
            if self.main_window:
                self.main_window.update_mode_label()
            if self._measure_start and self._measure_end:
                dx = self._measure_end.x() - self._measure_start.x()
                dy = self._measure_end.y() - self._measure_start.y()
                dist = math.hypot(dx, dy)
                # Save the current line for future editing
                self._saved_measure_start = QtCore.QPointF(self._measure_start)
                self._saved_measure_end = QtCore.QPointF(self._measure_end)
                try:
                    self.measurement_finished.emit(float(dist))
                except Exception:
                    pass
            self._measure_start = None
            self._measure_end = None
            self.update()
            return

        if self._ruler_drawing and event.button() == QtCore.Qt.LeftButton:
            # Complete ruler line and calculate real length
            if self._ruler_start and self._ruler_end:
                dx = self._ruler_end.x() - self._ruler_start.x()
                dy = self._ruler_end.y() - self._ruler_start.y()
                dist_pixels = math.hypot(dx, dy)
                
                # Convert to real world dimensions using pixels_per_mm from Set Measure
                parent_window = self.parent()
                if parent_window and hasattr(parent_window, 'pixels_per_mm') and parent_window.pixels_per_mm:
                    real_length_mm = dist_pixels / parent_window.pixels_per_mm
                    
                    # Store the ruler line with real dimensions
                    ruler_line = {
                        'start': QtCore.QPointF(self._ruler_start),
                        'end': QtCore.QPointF(self._ruler_end),
                        'real_length_mm': real_length_mm
                    }
                    self.ruler_lines.append(ruler_line)
                    
                    # Add ruler line to layers panel
                    if hasattr(self.window(), 'add_ruler_layer'):
                        self.window().add_ruler_layer(len(self.ruler_lines) - 1, real_length_mm)
                    
            # Clear drawing state
            self._ruler_drawing = False
            self._ruler_start = None
            self._ruler_end = None
            self.update()
            return

        # Handle geometric shape completion
        if (self.active_tool == 'add_contour' and 
            self.contour_mode in ['circle', 'ellipse', 'rectangle'] and 
            self.shape_start_point is not None and 
            self.shape_current_point is not None and
            event.button() == QtCore.Qt.LeftButton):
            
            # Generate the appropriate shape
            if self.contour_mode == 'circle':
                shape_points = self.generate_circle_contour(self.shape_start_point, self.shape_current_point)
            elif self.contour_mode == 'ellipse':
                shape_points = self.generate_ellipse_contour(self.shape_start_point, self.shape_current_point)
            elif self.contour_mode == 'rectangle':
                shape_points = self.generate_rectangle_contour(self.shape_start_point, self.shape_current_point)
            
            # Validate the shape and ignore zero-size clicks
            if len(shape_points) >= 3:
                add_shape = True
                # For circle: ensure radius > 0
                if self.contour_mode == 'circle' and self.geometric_radii:
                    try:
                        # radius was computed and appended below; compute candidate radius
                        dx = self.shape_current_point.x() - self.shape_start_point.x()
                        dy = self.shape_current_point.y() - self.shape_start_point.y()
                        radius = math.hypot(dx, dy)
                        if radius <= 0.0:
                            add_shape = False
                    except Exception:
                        pass
                # For ellipse: ensure rx and ry > 0
                if self.contour_mode == 'ellipse':
                    try:
                        rx = abs(self.shape_current_point.x() - self.shape_start_point.x())
                        ry = abs(self.shape_current_point.y() - self.shape_start_point.y())
                        if rx <= 0.0 or ry <= 0.0:
                            add_shape = False
                    except Exception:
                        pass
                # For rectangle: ensure width and height > 0
                if self.contour_mode == 'rectangle':
                    try:
                        w = abs(self.shape_current_point.x() - self.shape_start_point.x())
                        h = abs(self.shape_current_point.y() - self.shape_start_point.y())
                        if w <= 0.0 or h <= 0.0:
                            add_shape = False
                    except Exception:
                        pass

                if add_shape:
                    self.contours.append(shape_points)
                
                # Store contour type and geometric data
                self.contour_types.append(self.contour_mode)
                if self.contour_mode in ['circle', 'ellipse']:
                    # Store center and radius data for geometric shapes
                    center = QtCore.QPointF(self.shape_start_point)
                    self.geometric_centers.append(center)
                    
                    if self.contour_mode == 'circle':
                        # For circle: store single radius
                        dx = self.shape_current_point.x() - self.shape_start_point.x()
                        dy = self.shape_current_point.y() - self.shape_start_point.y()
                        radius = math.hypot(dx, dy)
                        self.geometric_radii.append({'radius': radius})
                    elif self.contour_mode == 'ellipse':
                        # For ellipse: store both radii
                        rx = abs(self.shape_current_point.x() - self.shape_start_point.x())
                        ry = abs(self.shape_current_point.y() - self.shape_start_point.y())
                        self.geometric_radii.append({'rx': rx, 'ry': ry})
                else:
                    # Regular polygon/rectangle
                    self.geometric_centers.append(None)
                    self.geometric_radii.append(None)
                
                try:
                    mw = self.window()
                    if hasattr(mw, 'add_layer'):
                        mw.add_layer(self.contours[-1])
                        # STL preview auto-refresh will be triggered by add_layer
                except Exception:
                    pass
            
            # Reset shape state
            self.shape_start_point = None
            self.shape_current_point = None
            # Update mode label to exit editing mode
            if hasattr(self, 'main_window') and self.main_window:
                self.main_window.update_mode_label()
            self.update()
            return

        super().mouseReleaseEvent(event)

    def paint_cursor_reticle(self, p: QtGui.QPainter):
        if not self._cursor_pos:
            return
        try:
            pos = QtCore.QPointF(self._cursor_pos.x(), self._cursor_pos.y())
            pen = QtGui.QPen(QtGui.QColor(255, 200, 80), 1)
            pen.setCosmetic(True)
            p.setPen(pen)
            hl = 8
            p.drawLine(QtCore.QPointF(pos.x() - hl, pos.y()), QtCore.QPointF(pos.x() + hl, pos.y()))
            p.drawLine(QtCore.QPointF(pos.x(), pos.y() - hl), QtCore.QPointF(pos.x(), pos.y() + hl))
        except Exception:
            pass

    def fit_to_view(self):
        if not self._pixmap:
            return
        widget_size = self.size()
        img_w = self._pixmap.width()
        img_h = self._pixmap.height()
        if img_w == 0 or img_h == 0:
            return
        scale_x = widget_size.width() / img_w
        scale_y = widget_size.height() / img_h
        self._zoom = min(scale_x, scale_y) * 0.95
        
        # Debug: Check if viewport preserves proportions
        print(f"Viewport fit: widget={widget_size.width()}x{widget_size.height()}, image={img_w}x{img_h}")
        print(f"Scale factors: x={scale_x:.3f}, y={scale_y:.3f}, chosen={self._zoom:.3f}")
        print(f"Image aspect ratio: {img_w/img_h:.3f}")
        
        w = int(img_w * self._zoom)
        h = int(img_h * self._zoom)
        self._offset = QtCore.QPoint((widget_size.width() - w) // 2, (widget_size.height() - h) // 2)
        self.update()

    def widget_to_image(self, pt: QtCore.QPointF) -> QtCore.QPointF:
        if not self._pixmap:
            return QtCore.QPointF(0.0, 0.0)
        px = (pt.x() - self._offset.x()) / self._zoom
        py = (pt.y() - self._offset.y()) / self._zoom
        return QtCore.QPointF(px, py)

    def is_point_over_image(self, widget_point: QtCore.QPointF) -> bool:
        """Check if widget point is over the image area"""
        if not self._pixmap:
            return False
        
        img_pt = self.widget_to_image(widget_point)
        result = (0 <= img_pt.x() < self._pixmap.width() and 
                 0 <= img_pt.y() < self._pixmap.height())
        
        return result

    def distance_point_to_line(self, point: QtCore.QPointF, line: QtCore.QLineF) -> float:
        """Calculate the perpendicular distance from a point to a line"""
        # Vector from line start to point
        px = point.x() - line.x1()
        py = point.y() - line.y1()
        
        # Line direction vector
        dx = line.x2() - line.x1()
        dy = line.y2() - line.y1()
        
        # Line length squared
        line_length_sq = dx * dx + dy * dy
        
        if line_length_sq == 0:
            # Line is a point, return distance to that point
            return math.hypot(px, py)
        
        # Project point onto line (parameter t)
        t = (px * dx + py * dy) / line_length_sq
        
        # Clamp t to line segment
        t = max(0, min(1, t))
        
        # Find closest point on line segment
        closest_x = line.x1() + t * dx
        closest_y = line.y1() + t * dy
        
        # Return distance from point to closest point on line
        return math.hypot(point.x() - closest_x, point.y() - closest_y)

    def is_in_drawing_mode(self) -> bool:
        """Tryb rysowania: gdy Add Contour tool jest aktywny i pojawiają się ikonki"""
        return self.active_tool == 'add_contour'
    
    def is_in_shape_editing_mode(self) -> bool:
        """Tryb edycji kształtu: gdy już rysujemy/edytujemy konkretny kształt"""
        if not self.is_in_drawing_mode():
            return False
        
        # Polygon: editing when has points
        if self.contour_mode == 'polygon':
            return len(self.current_contour) > 0
            
        # Geometric shapes: editing when started
        if self.contour_mode in ['circle', 'ellipse', 'rectangle']:
            return self.shape_start_point is not None
            
        return False

    def image_to_widget(self, ipt: QtCore.QPointF) -> QtCore.QPointF:
        return QtCore.QPointF(ipt.x() * self._zoom + self._offset.x(), ipt.y() * self._zoom + self._offset.y())

    def set_contour_mode(self, mode: str):
        """Set the contour drawing mode: 'polygon', 'circle', 'ellipse', 'rectangle'"""
            
        # Exit any current contour editing when switching modes
        if self.editing_contour_index >= 0:
            self.clear_editing_contour()
            
        self.contour_mode = mode
        # Clear any in-progress shape
        self.current_contour = []
        self.shape_start_point = None
        self.shape_current_point = None
        self.update()
        # Update mode label
        if hasattr(self, 'main_window') and self.main_window:
            self.main_window.update_mode_label()
        return True

    def generate_circle_contour(self, center: QtCore.QPointF, radius_point: QtCore.QPointF) -> List[QtCore.QPointF]:
        """Generate a circle contour from center and radius point"""
        radius = math.sqrt((radius_point.x() - center.x())**2 + (radius_point.y() - center.y())**2)
        points = []
        num_points = max(16, int(radius / 2))  # More points for larger circles
        for i in range(num_points):
            angle = 2 * math.pi * i / num_points
            x = center.x() + radius * math.cos(angle)
            y = center.y() + radius * math.sin(angle)
            points.append(QtCore.QPointF(x, y))
        return points

    def generate_ellipse_contour(self, center: QtCore.QPointF, edge_point: QtCore.QPointF) -> List[QtCore.QPointF]:
        """Generate an ellipse contour from center and edge point"""
        dx = abs(edge_point.x() - center.x())
        dy = abs(edge_point.y() - center.y())
        points = []
        num_points = max(20, int((dx + dy) / 2))  # More points for larger ellipses
        for i in range(num_points):
            angle = 2 * math.pi * i / num_points
            x = center.x() + dx * math.cos(angle)
            y = center.y() + dy * math.sin(angle)
            points.append(QtCore.QPointF(x, y))
        return points

    def generate_rectangle_contour(self, corner1: QtCore.QPointF, corner2: QtCore.QPointF) -> List[QtCore.QPointF]:
        """Generate a rectangle contour from two opposite corners"""
        x1, y1 = corner1.x(), corner1.y()
        x2, y2 = corner2.x(), corner2.y()
        min_x, max_x = min(x1, x2), max(x1, x2)
        min_y, max_y = min(y1, y2), max(y1, y2)
        return [
            QtCore.QPointF(min_x, min_y),
            QtCore.QPointF(max_x, min_y),
            QtCore.QPointF(max_x, max_y),
            QtCore.QPointF(min_x, max_y)
        ]

    def set_active_tool(self, tool_name: Optional[str]):
        prev = getattr(self, 'active_tool', None)
        self.active_tool = tool_name
        if prev == 'set_size' and tool_name != 'set_size':
            self._measuring = False
            self._measure_start = None
            self._measure_end = None
            self._last_mouse_pos = None
            self._dragging_measure_point = None
            self._showing_saved_measure = False
        if prev == 'ruler' and tool_name != 'ruler':
            # Clear ruler drawing state when exiting ruler mode
            self._ruler_drawing = False
            self._ruler_start = None
            self._ruler_end = None
            self._editing_ruler_index = -1
            self._dragging_ruler_point = None
        if prev == 'add_contour' and tool_name != 'add_contour':
            self.current_contour = []
            self.shape_start_point = None
            self.shape_current_point = None
            # Update mode label when exiting drawing/editing mode
            if hasattr(self, 'main_window') and self.main_window:
                self.main_window.update_mode_label()
        if tool_name == 'set_size':
            # If switching to Set Size and we have saved measurement + scale exists, restore the line
            parent_window = self.parent()
            has_scale = parent_window and hasattr(parent_window, 'pixels_per_mm') and parent_window.pixels_per_mm is not None
            if has_scale and self._saved_measure_start and self._saved_measure_end:
                self._measure_start = QtCore.QPointF(self._saved_measure_start)
                self._measure_end = QtCore.QPointF(self._saved_measure_end)
                self._showing_saved_measure = True  # Show saved line for editing
                self._measuring = False  # Not actively drawing, just showing for editing
            # Ensure mouse position is available for loupe
            cursor_pos = self.mapFromGlobal(QtGui.QCursor.pos())
            self._last_mouse_pos = QtCore.QPointF(cursor_pos.x(), cursor_pos.y())
        if tool_name == 'quad' and self.quad is None and self._pixmap:
            img_w = self._pixmap.width()
            img_h = self._pixmap.height()
            inset_x = img_w * 0.05
            inset_y = img_h * 0.05
            quad = [(inset_x, inset_y), (img_w - inset_x, inset_y), (img_w - inset_x, img_h - inset_y), (inset_x, img_h - inset_y)]
            self.set_quad(quad)
            # clear last mouse pos so loupe doesn't cover handles immediately
            self._last_mouse_pos = None
        self.update()
        
        # Notify main window to update mode label
        if hasattr(self, 'main_window') and self.main_window:
            self.main_window.update_mode_label()

    def set_quad(self, quad_points: List[Tuple[float, float]]):
        self.quad = [QtCore.QPointF(float(x), float(y)) for (x, y) in quad_points]
        # Reset manual dimensions when quad changes
        self.quad_manual_width = None
        self.quad_manual_height = None
        self.update()

    def get_quad(self) -> Optional[List[Tuple[float, float]]]:
        if not self.quad:
            return None
        return [(p.x(), p.y()) for p in self.quad]

    def set_quad_manual_dimensions(self, width_mm: Optional[float], height_mm: Optional[float]):
        """Set manual real-world dimensions for quad edges"""
        self.quad_manual_width = width_mm if width_mm and width_mm > 0 else None
        self.quad_manual_height = height_mm if height_mm and height_mm > 0 else None
        print(f"Manual quad dimensions set: width={self.quad_manual_width}mm, height={self.quad_manual_height}mm")

    def get_quad_manual_dimensions(self) -> Tuple[Optional[float], Optional[float]]:
        """Get manual dimensions for quad edges"""
        return (self.quad_manual_width, self.quad_manual_height)

    def get_viewport_snapshot(self):
        """Return a QImage snapshot of the viewport for use in previews.
        
        Creates a rendered snapshot of the widget that includes all overlays
        (contours, handles, etc.) as they appear in the viewport.
        """
        try:
            if self._pixmap is None:
                return None

            # Create offscreen image at widget size
            widget_size = self.size()
            img = QtGui.QImage(widget_size, QtGui.QImage.Format_ARGB32)
            img.fill(QtCore.Qt.transparent)

            # Render the entire widget to the image
            painter = QtGui.QPainter(img)
            painter.setRenderHint(QtGui.QPainter.Antialiasing, True)
            
            try:
                # Render the widget exactly as it appears on screen
                self.render(painter)
            except Exception as e:
                print(f"Widget render failed: {e}")
                # Fallback: manually paint similar to paintEvent
                painter.fillRect(img.rect(), QtGui.QColor(24, 24, 24))
                if self._pixmap:
                    w = int(self._pixmap.width() * self._zoom)
                    h = int(self._pixmap.height() * self._zoom)
                    painter.drawPixmap(QtCore.QRect(self._offset, QtCore.QSize(w, h)), self._pixmap)
            finally:
                painter.end()

            # Crop to just the image area if possible
            if self._pixmap and not img.isNull():
                try:
                    # Calculate image bounds in widget coordinates
                    w = int(self._pixmap.width() * self._zoom)
                    h = int(self._pixmap.height() * self._zoom)
                    image_rect = QtCore.QRect(self._offset, QtCore.QSize(w, h))
                    
                    # Ensure rect is within widget bounds
                    widget_rect = QtCore.QRect(0, 0, widget_size.width(), widget_size.height())
                    crop_rect = image_rect.intersected(widget_rect)
                    
                    if not crop_rect.isEmpty() and crop_rect.width() > 10 and crop_rect.height() > 10:
                        # Crop and scale back to original image size
                        cropped = img.copy(crop_rect)
                        if not cropped.isNull():
                            # Scale to original image dimensions for consistent texture size
                            scaled = cropped.scaled(
                                self._pixmap.width(), 
                                self._pixmap.height(),
                                QtCore.Qt.IgnoreAspectRatio,
                                QtCore.Qt.SmoothTransformation
                            )
                            return scaled
                except Exception as e:
                    print(f"Crop failed: {e}")
                    pass

            return img

        except Exception as e:
            print(f"Snapshot failed: {e}")
            # Final fallback to raw pixmap
            try:
                if isinstance(self._pixmap, QtGui.QPixmap):
                    return self._pixmap.toImage()
                return QtGui.QPixmap(self._pixmap).toImage()
            except Exception:
                return None

    def show_quad_dimensions_dialog(self):
        """Show dialog to input manual dimensions for quad edges"""
        if not self.quad or len(self.quad) != 4:
            return
            
        dialog = QtWidgets.QDialog(self)
        dialog.setWindowTitle("Set Quad Dimensions")
        dialog.setFixedSize(300, 200)
        
        layout = QtWidgets.QVBoxLayout(dialog)
        
        # Current values
        curr_width, curr_height = self.get_quad_manual_dimensions()
        
        # Width input
        layout.addWidget(QtWidgets.QLabel("Right edge real width (mm):"))
        width_input = QtWidgets.QDoubleSpinBox()
        width_input.setRange(0.1, 10000.0)
        width_input.setDecimals(2)
        width_input.setSuffix(" mm")
        if curr_width:
            width_input.setValue(curr_width)
        layout.addWidget(width_input)
        
        # Height input
        layout.addWidget(QtWidgets.QLabel("Top edge real height (mm):"))
        height_input = QtWidgets.QDoubleSpinBox()
        height_input.setRange(0.1, 10000.0)
        height_input.setDecimals(2)
        height_input.setSuffix(" mm")
        if curr_height:
            height_input.setValue(curr_height)
        layout.addWidget(height_input)
        
        # Buttons
        buttons = QtWidgets.QDialogButtonBox(
            QtWidgets.QDialogButtonBox.Ok | QtWidgets.QDialogButtonBox.Cancel | QtWidgets.QDialogButtonBox.Reset
        )
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        
        # Reset button
        reset_btn = buttons.button(QtWidgets.QDialogButtonBox.Reset)
        def on_reset():
            width_input.setValue(0.0)
            height_input.setValue(0.0)
        reset_btn.clicked.connect(on_reset)
        
        layout.addWidget(buttons)
        
        if dialog.exec() == QtWidgets.QDialog.Accepted:
            width_val = width_input.value() if width_input.value() > 0 else None
            height_val = height_input.value() if height_input.value() > 0 else None
            self.set_quad_manual_dimensions(width_val, height_val)
            
            # Update status
            if self.main_window:
                if width_val or height_val:
                    self.main_window.status.showMessage(f"Manual quad dimensions: {width_val or 'auto'}mm × {height_val or 'auto'}mm")
                else:
                    self.main_window.status.showMessage("Manual quad dimensions cleared")


class MainWindow(QtWidgets.QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle('Image Rectifier & Ruler')
        self.resize(1000, 700)
        
        # Set application icon
        icon_path = get_resource_path('app_icon.png')
        if os.path.exists(icon_path):
            self.setWindowIcon(QtGui.QIcon(icon_path))

        # app state
        self.image_original = None
        self.image_rectified = None
        self.pixels_per_mm = None
        self.last_measurement_mm = None  # For scale reference bar
        self.stl_preview_window = None  # STL preview window
        # Debounce timer for STL auto-refresh
        self._stl_refresh_timer = QtCore.QTimer(self)
        self._stl_refresh_timer.setSingleShot(True)
        self._stl_refresh_timer.timeout.connect(self.auto_refresh_stl_preview)

        # UI
        self._setup_ui()
        # load persisted calibration if present
        try:
            self._load_calibration()
        except Exception:
            pass

    def _setup_ui(self):
        # central viewport
        self.viewport = ViewportWidget(self)
        self.setCentralWidget(self.viewport)

        # left toolbar with text labels under icons - made wider for better layout
        left_toolbar = QtWidgets.QToolBar('Tools')
        left_toolbar.setOrientation(QtCore.Qt.Vertical)
        left_toolbar.setIconSize(QtCore.QSize(32, 32))  # Smaller icons
        left_toolbar.setToolButtonStyle(QtCore.Qt.ToolButtonIconOnly)  # No text under icons
        left_toolbar.setMinimumWidth(40)  # Compact toolbar width
        left_toolbar.setContentsMargins(0, 0, 0, 0)  # No padding
        
        # Set toolbar button style to match system theme
        left_toolbar.setStyleSheet("""
            QToolBar {
                border: none;
                background: transparent;
                padding: 0px;
            }
            QToolButton {
                border: none;
                background: transparent;
                margin: 2px;
                padding: 4px;
                border-radius: 4px;
            }
            QToolButton:hover {
                background: rgba(0, 0, 0, 0.1);
            }
            QToolButton:checked {
                background: rgba(0, 0, 0, 0.2);
            }
        """)
        
        self.addToolBar(QtCore.Qt.LeftToolBarArea, left_toolbar)

        def make_blender_style_icon(symbol: str, color: str, bg_color: str = 'transparent', size=32):  # Transparent background for system theme
            """Create Blender-style minimalist icons"""
            pix = QtGui.QPixmap(size, size)
            if bg_color == 'transparent':
                pix.fill(QtCore.Qt.transparent)
            else:
                pix.fill(QtGui.QColor(bg_color))
            
            p = QtGui.QPainter(pix)
            p.setRenderHint(QtGui.QPainter.Antialiasing)
            
            # Set color and pen
            pen = QtGui.QPen(QtGui.QColor(color))
            pen.setWidth(2)  # Thinner lines for smaller icons
            p.setPen(pen)
            
            margin = 6  # Smaller margin for 32px icons
            inner_size = size - 2 * margin
            
            # Draw different symbols based on tool type
            if symbol == 'load_image':
                # Load image tool - folder with image icon
                pen.setWidth(1)
                p.setPen(pen)
                # Folder outline
                folder_margin = margin + 2
                folder_width = inner_size - 4
                folder_height = inner_size - 6
                p.drawRect(folder_margin, folder_margin + 3, folder_width, folder_height)
                # Folder tab
                tab_width = folder_width // 3
                p.drawLine(folder_margin, folder_margin + 3, folder_margin + tab_width, folder_margin + 3)
                p.drawLine(folder_margin + tab_width, folder_margin + 3, folder_margin + tab_width, folder_margin)
                p.drawLine(folder_margin + tab_width, folder_margin, folder_margin + tab_width + 4, folder_margin)
                # Image rectangle inside
                img_margin = folder_margin + 3
                img_size = folder_width - 6
                p.drawRect(img_margin, img_margin + 2, img_size, img_size - 4)
                # Small mountain/landscape icon inside
                peak_y = img_margin + (img_size - 4) // 2
                p.drawLine(img_margin + 2, peak_y + 2, img_margin + img_size//2, peak_y - 2)
                p.drawLine(img_margin + img_size//2, peak_y - 2, img_margin + img_size - 2, peak_y + 2)
                
            elif symbol == 'quad':
                # Four corner selection tool - small squares at corners
                corner_size = 4  # Smaller corners for 32px icons
                # Top-left
                p.fillRect(margin, margin, corner_size, corner_size, QtGui.QColor(color))
                # Top-right
                p.fillRect(size - margin - corner_size, margin, corner_size, corner_size, QtGui.QColor(color))
                # Bottom-left  
                p.fillRect(margin, size - margin - corner_size, corner_size, corner_size, QtGui.QColor(color))
                # Bottom-right
                p.fillRect(size - margin - corner_size, size - margin - corner_size, corner_size, corner_size, QtGui.QColor(color))
                # Connecting lines
                pen.setWidth(1)  # Thinner connecting lines
                p.setPen(pen)
                p.drawLine(margin + corner_size, margin + corner_size//2, size - margin - corner_size, margin + corner_size//2)
                p.drawLine(margin + corner_size, size - margin - corner_size//2, size - margin - corner_size, size - margin - corner_size//2)
                p.drawLine(margin + corner_size//2, margin + corner_size, margin + corner_size//2, size - margin - corner_size)
                p.drawLine(size - margin - corner_size//2, margin + corner_size, size - margin - corner_size//2, size - margin - corner_size)
                
            elif symbol == 'rectify':
                # Perspective correction - grid/straighten icon
                pen.setWidth(1)  # Thinner lines
                p.setPen(pen)
                # Perspective grid - adjusted for smaller size
                p.drawLine(margin, margin + 4, size - margin, margin)
                p.drawLine(margin, size - margin - 4, size - margin, size - margin)
                p.drawLine(margin + 2, margin, margin, size - margin)
                p.drawLine(size - margin - 2, margin, size - margin, size - margin)
                # Arrow showing straightening - smaller
                arrow_y = size // 2
                p.drawLine(size//2 - 4, arrow_y, size//2 + 4, arrow_y)
                p.drawLine(size//2 + 2, arrow_y - 2, size//2 + 4, arrow_y)
                p.drawLine(size//2 + 2, arrow_y + 2, size//2 + 4, arrow_y)
                
            elif symbol == 'ruler':
                # Measurement tool - ruler icon
                pen.setWidth(2)  # Thinner main line
                p.setPen(pen)
                # Main ruler line
                p.drawLine(margin, size - margin, size - margin, margin)
                # Tick marks - smaller
                pen.setWidth(1)
                p.setPen(pen)
                for i in range(3):
                    t = (i + 1) / 4.0
                    x1 = margin + t * inner_size
                    y1 = size - margin - t * inner_size
                    offset = 2 if i % 2 == 0 else 1  # Smaller tick marks
                    # Perpendicular tick marks
                    dx = offset * 0.707  # cos(45°)
                    dy = offset * 0.707  # sin(45°)
                    p.drawLine(x1 - dx, y1 - dy, x1 + dx, y1 + dy)
                
            elif symbol == 'polygon':
                # Polygon tool - pentagon shape
                pen.setWidth(1)  # Thinner lines
                p.setPen(pen)
                center_x, center_y = size // 2, size // 2
                radius = inner_size // 2 - 2  # Smaller radius
                import math
                points = []
                for i in range(5):
                    angle = -math.pi/2 + (2 * math.pi * i / 5)
                    x = center_x + radius * math.cos(angle)
                    y = center_y + radius * math.sin(angle)
                    points.append(QtCore.QPoint(int(x), int(y)))
                
                for i in range(5):
                    p.drawLine(points[i], points[(i + 1) % 5])
                    
            elif symbol == 'circle':
                # Circle tool
                pen.setWidth(1)  # Thinner line
                p.setPen(pen)
                p.drawEllipse(margin, margin, inner_size, inner_size)
                # Center point - smaller
                center = size // 2
                p.fillRect(center - 1, center - 1, 2, 2, QtGui.QColor(color))
                
            elif symbol == 'ellipse':
                # Ellipse tool - flattened circle
                pen.setWidth(1)  # Thinner line
                p.setPen(pen)
                ellipse_margin = margin + 2  # Smaller margin
                p.drawEllipse(ellipse_margin, margin + inner_size//4, inner_size - 4, inner_size//2)
                # Center point - smaller
                center_x, center_y = size // 2, size // 2
                p.fillRect(center_x - 1, center_y - 1, 2, 2, QtGui.QColor(color))
                
            elif symbol == 'rectangle':
                # Rectangle tool
                pen.setWidth(1)  # Thinner line
                p.setPen(pen)
                rect_margin = margin + 2  # Smaller margin
                p.drawRect(rect_margin, rect_margin, inner_size - 4, inner_size - 4)
                
            elif symbol == 'rounded':
                # Rounded corners tool - rectangle with rounded corners
                pen.setWidth(1)  # Thinner line
                p.setPen(pen)
                rect_margin = margin + 2  # Smaller margin
                corner_radius = 3  # Small corner radius
                rect_size = inner_size - 4
                
                # Draw rounded rectangle using arcs and lines
                path = QtGui.QPainterPath()
                path.addRoundedRect(rect_margin, rect_margin, rect_size, rect_size, corner_radius, corner_radius)
                p.drawPath(path)
                
            elif symbol == 'tape_measure':
                # Tape measure / ruler tool - measuring tape icon
                pen.setWidth(2)
                p.setPen(pen)
                # Main diagonal line 
                p.drawLine(margin + 4, size - margin - 4, size - margin - 4, margin + 4)
                
                pen.setWidth(1)
                p.setPen(pen)
                # Measurement marks along the line
                for i in range(4):
                    t = (i + 1) / 5.0
                    x = margin + 4 + t * (inner_size - 8)
                    y = size - margin - 4 - t * (inner_size - 8)
                    offset = 3 if i % 2 == 0 else 2  # Alternating tick sizes
                    # Perpendicular tick marks
                    dx = offset * 0.707  # cos(45°)
                    dy = offset * 0.707  # sin(45°)
                    p.drawLine(x - dx, y - dy, x + dx, y + dy)
                
                # Small dimension text indicator
                mid_x = size // 2 + 2
                mid_y = size // 2 - 2
                p.drawLine(mid_x - 3, mid_y, mid_x + 3, mid_y)
                p.drawLine(mid_x, mid_y - 2, mid_x, mid_y + 2)
                
            p.end()
            return QtGui.QIcon(pix)

        # Create Blender-style icons with thematic grouping
        # FILE OPERATIONS (Purple tones)
        icon_load = make_blender_style_icon('load_image', '#9C27B0')  # Purple - file operations
        
        # IMAGE PROCESSING TOOLS (Blue tones)
        icon_quad = make_blender_style_icon('quad', '#4FC3F7')      # Light blue - selection
        icon_rectify = make_blender_style_icon('rectify', '#29B6F6') # Blue - transformation
        
        # MEASUREMENT TOOLS (Orange/Yellow tones) 
        icon_set_size = make_blender_style_icon('ruler', '#FFB74D')  # Orange - measurement
        icon_ruler = make_blender_style_icon('tape_measure', '#FF8A65')  # Light orange - ruler lines
        
    # CONTOUR TOOLS (Green tones)
        icon_add = make_blender_style_icon('polygon', '#66BB6A')     # Green - polygon
        icon_circle = make_blender_style_icon('circle', '#4CAF50')   # Green - circle
        icon_ellipse = make_blender_style_icon('ellipse', '#388E3C') # Dark green - ellipse
        icon_rect = make_blender_style_icon('rectangle', '#2E7D32')  # Dark green - rectangle

        # actions with text-only tooltips
        self.action_load = QtGui.QAction(icon_load, 'Load', self)
        self.action_load.setToolTip('Load image file')
        self.action_load.triggered.connect(self.load_image_dialog)
        
        self.action_quad = QtGui.QAction(icon_quad, 'Quad', self)
        self.action_quad.setToolTip('Select perspective corners')
        self.action_quad.setCheckable(True)

        self.action_rectify = QtGui.QAction(icon_rectify, 'Rectify', self)
        self.action_rectify.setToolTip('Correct perspective distortion')
        self.action_rectify.triggered.connect(self.on_rectify)

        self.action_set_size = QtGui.QAction(icon_set_size, 'Set Measure', self)
        self.action_set_size.setToolTip('Measure and set scale')
        self.action_set_size.setCheckable(True)

        self.action_ruler = QtGui.QAction(icon_ruler, 'Ruler', self)
        self.action_ruler.setToolTip('Draw measurement lines with real dimensions')
        self.action_ruler.setCheckable(True)
        self.action_ruler.setEnabled(False)  # Disabled until Set Measure is done

        self.action_add_contour = QtGui.QAction(icon_add, 'Polygon', self)
        self.action_add_contour.setToolTip('Draw polygon contour')
        self.action_add_contour.setCheckable(True)
        self.action_add_contour.setEnabled(False)

        self.action_add_circle = QtGui.QAction(icon_circle, 'Circle', self)
        self.action_add_circle.setToolTip('Draw circle contour')
        self.action_add_circle.setCheckable(True)
        self.action_add_circle.setEnabled(False)

        self.action_add_ellipse = QtGui.QAction(icon_ellipse, 'Ellipse', self)
        self.action_add_ellipse.setToolTip('Draw ellipse contour')
        self.action_add_ellipse.setCheckable(True)
        self.action_add_ellipse.setEnabled(False)

        self.action_add_rect = QtGui.QAction(icon_rect, 'Rectangle', self)
        self.action_add_rect.setToolTip('Draw rectangle contour')
        self.action_add_rect.setCheckable(True)
        self.action_add_rect.setEnabled(False)


        mode_group = QtGui.QActionGroup(self)
        mode_group.setExclusive(True)
        mode_group.addAction(self.action_quad)
        mode_group.addAction(self.action_set_size)
        mode_group.addAction(self.action_ruler)
        mode_group.addAction(self.action_add_contour)
        mode_group.addAction(self.action_add_circle)
        mode_group.addAction(self.action_add_ellipse)
        mode_group.addAction(self.action_add_rect)
    # No dedicated "Round Corners" action; rounding is available in edit mode

        # Connect actions to contour mode switching
        self.action_quad.toggled.connect(lambda checked: self.viewport.set_active_tool('quad' if checked else None))
        self.action_set_size.toggled.connect(lambda checked: self.viewport.set_active_tool('set_size' if checked else None))
        self.action_ruler.toggled.connect(lambda checked: self.viewport.set_active_tool('ruler' if checked else None))
        
        def set_contour_mode(mode, checked):
            if checked:
                self.viewport.set_active_tool('add_contour')
                self.viewport.set_contour_mode(mode)
            else:
                self.viewport.set_active_tool(None)
        
        self.action_add_contour.toggled.connect(lambda checked: set_contour_mode('polygon', checked))
        self.action_add_circle.toggled.connect(lambda checked: set_contour_mode('circle', checked))
        self.action_add_ellipse.toggled.connect(lambda checked: set_contour_mode('ellipse', checked))
        self.action_add_rect.toggled.connect(lambda checked: set_contour_mode('rectangle', checked))

        left_toolbar.addAction(self.action_load)
        left_toolbar.addSeparator()  # Visual separator after file operations
        left_toolbar.addAction(self.action_quad)
        left_toolbar.addAction(self.action_rectify)
        left_toolbar.addAction(self.action_set_size)
        left_toolbar.addAction(self.action_ruler)
        left_toolbar.addSeparator()  # Visual separator for contour tools
        left_toolbar.addAction(self.action_add_contour)
        left_toolbar.addAction(self.action_add_circle)
        left_toolbar.addAction(self.action_add_ellipse)
        left_toolbar.addAction(self.action_add_rect)
    # No separate rounded-corners toolbar action

        # keyboard shortcuts
        self.action_load.setShortcut('Ctrl+O')
        self.action_quad.setShortcut('1')
        self.action_rectify.setShortcut('2')
        self.action_set_size.setShortcut('3')
        self.action_ruler.setShortcut('R')
        self.action_add_contour.setShortcut('4')
        self.action_add_circle.setShortcut('5')
        self.action_add_ellipse.setShortcut('6')
        self.action_add_rect.setShortcut('7')
    # Shortcut '8' previously used for rounded corners is removed

        # right dock: layers with enhanced controls
        self.layers_panel = LayersPanel(self)
        
        right_dock = QtWidgets.QDockWidget('Layers', self)
        right_dock.setAllowedAreas(QtCore.Qt.RightDockWidgetArea)
        right_dock.setWidget(self.layers_panel)
        right_dock.setMinimumWidth(200)  # Make layers panel wider
        self.addDockWidget(QtCore.Qt.RightDockWidgetArea, right_dock)
        
        # Track hidden layers
        self.hidden_layers = set()
        self.hidden_rulers = set()  # Track hidden ruler lines by index

        # file menu
        file_menu = self.menuBar().addMenu('&File')
        open_action = QtGui.QAction('Load Image', self)
        open_action.setShortcut('Ctrl+O')
        open_action.triggered.connect(self.load_image_dialog)
        file_menu.addAction(open_action)

        reopen_action = QtGui.QAction('Re-open original', self)
        reopen_action.triggered.connect(self.reopen_original)
        file_menu.addAction(reopen_action)

        export_action = QtGui.QAction('Export STL', self)
        export_action.setShortcut('Ctrl+E')
        export_action.triggered.connect(self.export_stl)
        file_menu.addAction(export_action)

        preview_action = QtGui.QAction('STL Preview', self)
        preview_action.setShortcut('Ctrl+P')
        preview_action.triggered.connect(self.show_stl_preview)
        file_menu.addAction(preview_action)

        # help menu
        help_menu = self.menuBar().addMenu('&Help')
        about_action = QtGui.QAction('About', self)
        about_action.triggered.connect(self.show_about)
        help_menu.addAction(about_action)

        # status bar
        self.status = self.statusBar()
        self.status.showMessage('Ready')
        
        # Mode label on the right side of status bar
        self.mode_label = QtWidgets.QLabel()
        self.mode_label.setAlignment(QtCore.Qt.AlignCenter)
        self.mode_label.setMinimumWidth(120)
        self.mode_label.setStyleSheet("QLabel { color: #888; font-weight: bold; }")
        self.status.addPermanentWidget(self.mode_label)
        
        # Corner radius label (initially hidden)
        self.corner_label = QtWidgets.QLabel()
        self.corner_label.setAlignment(QtCore.Qt.AlignCenter)
        self.corner_label.setMinimumWidth(100)
        self.corner_label.setStyleSheet("QLabel { color: #FF5722; font-weight: bold; background: rgba(255, 87, 34, 0.1); padding: 2px; border-radius: 3px; }")
        self.corner_label.setVisible(False)
        self.status.addPermanentWidget(self.corner_label)
        
        self.update_mode_label()

        # connect signals
        self.viewport.measurement_finished.connect(self.on_measurement_finished)

    def schedule_auto_refresh_stl_preview(self, delay_ms: int = 150):
        """Debounced auto-refresh trigger for STL preview window"""
        # Only schedule if preview exists; auto_refresh_stl_preview will recheck visibility & scale
        if hasattr(self, 'stl_preview_window') and self.stl_preview_window is not None:
            try:
                self._stl_refresh_timer.start(max(0, int(delay_ms)))
            except Exception:
                # Fallback: refresh immediately if timer had an issue
                self.auto_refresh_stl_preview()

    def update_mode_label(self):
        """Update the mode label in status bar"""
        if not hasattr(self, 'mode_label'):
            return
            
        if self.viewport.is_in_shape_editing_mode():
            shape_name = self.viewport.contour_mode.title()
            self.mode_label.setText(f"📝 Editing {shape_name}")
            self.mode_label.setStyleSheet("QLabel { color: #4CAF50; font-weight: bold; }")
        elif self.viewport._measuring or self.viewport._pending_measurement or self.viewport._dragging_measure_point is not None:
            self.mode_label.setText("📐 Edit Measure")
            self.mode_label.setStyleSheet("QLabel { color: #E91E63; font-weight: bold; }")
        elif self.viewport._dragging_ruler_point is not None or self.viewport._editing_ruler_index >= 0:
            self.mode_label.setText("📏 Edit Ruler")
            self.mode_label.setStyleSheet("QLabel { color: #FF6D00; font-weight: bold; }")
        elif self.viewport.is_in_drawing_mode():
            self.mode_label.setText("✏️ Drawing Mode")
            self.mode_label.setStyleSheet("QLabel { color: #2196F3; font-weight: bold; }")
        elif self.viewport.active_tool == 'set_size':
            self.mode_label.setText("📏 Set Measure")
            self.mode_label.setStyleSheet("QLabel { color: #FF9800; font-weight: bold; }")
        elif self.viewport.active_tool == 'ruler':
            self.mode_label.setText("📐 Ruler")
            self.mode_label.setStyleSheet("QLabel { color: #FF8A65; font-weight: bold; }")
        elif self.viewport.active_tool == 'quad':
            self.mode_label.setText("🔳 Rectify")
            self.mode_label.setStyleSheet("QLabel { color: #9C27B0; font-weight: bold; }")
        else:
            self.mode_label.setText("🖱️ View Mode")
            self.mode_label.setStyleSheet("QLabel { color: #888; font-weight: bold; }")

    def update_corner_label(self, text: str):
        """Update corner radius label text"""
        if hasattr(self, 'corner_label'):
            self.corner_label.setText(text)

    def update_corner_label_visible(self, visible: bool):
        """Show/hide corner radius label"""
        if not hasattr(self, 'corner_label'):
            # Create corner label if it doesn't exist
            self.corner_label = QtWidgets.QLabel()
            self.corner_label.setAlignment(QtCore.Qt.AlignCenter)
            self.corner_label.setMinimumWidth(100)
            self.corner_label.setStyleSheet("QLabel { color: #FF5722; font-weight: bold; background: rgba(255, 87, 34, 0.1); padding: 2px; border-radius: 3px; }")
            self.status.addPermanentWidget(self.corner_label)
        
        self.corner_label.setVisible(visible)
        if not visible:
            self.corner_label.setText("")

    def _enable_contour_actions(self, enabled: bool):
        """Enable or disable all contour drawing actions"""
        self.action_add_contour.setEnabled(enabled)
        self.action_add_circle.setEnabled(enabled)
        self.action_add_ellipse.setEnabled(enabled)
        self.action_add_rect.setEnabled(enabled)
        # Enable ruler when contours are enabled (after Set Measure is done)
        self.action_ruler.setEnabled(enabled)
    # No dedicated rounded corners action anymore

    def load_image_dialog(self):
        path, _ = QtWidgets.QFileDialog.getOpenFileName(self, 'Open image', '', 'Images (*.png *.jpg *.jpeg *.bmp)')
        if not path:
            return
        qimg = QtGui.QImage(path)
        if qimg.isNull():
            QtWidgets.QMessageBox.warning(self, 'Load image', 'Failed to load image')
            return
        self.image_original = qimg.copy()
        self.image_rectified = None
        self.pixels_per_mm = None
        
        # Re-enable perspective tools when loading new image
        self.action_quad.setEnabled(True)
        self.action_rectify.setEnabled(True)
        
        # disable add_contour until rectified and sized
        self._enable_contour_actions(False)
        self.action_set_size.setChecked(False)
        self.action_quad.setChecked(False)
        self.viewport.contours = []
        self.viewport.current_contour = []
        self.viewport.load_image(qimg)
        # Auto-refresh STL preview if open (will clear preview since no contours)
        self.auto_refresh_stl_preview()

    def reopen_original(self):
        if self.image_original is None:
            QtWidgets.QMessageBox.information(self, 'Re-open', 'No original image loaded')
            return
        self.image_rectified = None
        self.pixels_per_mm = None
        
        # Re-enable perspective tools when reopening original
        self.action_quad.setEnabled(True)
        self.action_rectify.setEnabled(True)
        
        self._enable_contour_actions(False)
        self.action_set_size.setChecked(False)
        self.action_quad.setChecked(False)
        self.viewport.contours = []
        self.viewport.current_contour = []
        self.viewport.load_image(self.image_original)
        # Auto-refresh STL preview if open (will clear preview since no contours)  
        self.auto_refresh_stl_preview()

    def show_stl_preview(self):
        """Show STL preview window"""
        if not self.viewport.contours:
            QtWidgets.QMessageBox.information(self, 'STL Preview', 'No contours to preview. Add some contours first.')
            return
        if self.pixels_per_mm is None:
            QtWidgets.QMessageBox.information(self, 'STL Preview', 'Set Size to calibrate scale before STL preview.')
            return
            
        # Create or show existing preview window
        if not hasattr(self, 'stl_preview_window') or self.stl_preview_window is None:
            self.stl_preview_window = STLPreviewWindow(self)
        # Use effective contours (with rounded corners) when opening preview
        effective_contours = self.viewport.get_effective_contours()
        self.stl_preview_window.set_contours(effective_contours, self.pixels_per_mm, self.hidden_layers)
        self.stl_preview_window.show()
        self.stl_preview_window.raise_()
        self.stl_preview_window.activateWindow()

    def show_about(self):
        """Show About dialog with application information"""
        about_text = """
<h3>Image Rectifier & Ruler</h3>
<p><b>Author:</b> Uss Developer</p>
<p><b>Date:</b> 08.2025</p>
<p><b>GitHub:</b> <a href="https://github.com/ussdeveloper/3d-dimensions-capture">https://github.com/ussdeveloper/3d-dimensions-capture</a></p>
<br>
<p>Application for image rectification and creating 3D models from contours.</p>
<p>Features:</p>
<ul>
<li>Image perspective rectification</li>
<li>Measurement scale calibration</li>
<li>Drawing contours (polygons, circles, ellipses, rectangles)</li>
<li>STL file export</li>
<li>3D model preview</li>
</ul>
        """
        
        # Create custom dialog with donation button
        dialog = QtWidgets.QDialog(self)
        dialog.setWindowTitle("About - Image Rectifier & Ruler")
        dialog.setModal(True)
        dialog.resize(500, 400)
        
        # Set application icon for the dialog
        icon_path = get_resource_path('app_icon.png')
        if os.path.exists(icon_path):
            dialog.setWindowIcon(QtGui.QIcon(icon_path))
        
        layout = QtWidgets.QVBoxLayout(dialog)
        
        # About text
        text_label = QtWidgets.QLabel(about_text)
        text_label.setTextFormat(QtCore.Qt.RichText)
        text_label.setWordWrap(True)
        text_label.setOpenExternalLinks(True)
        layout.addWidget(text_label)
        
        # Add some spacing
        layout.addSpacing(10)
        
        # Support Development label
        support_label = QtWidgets.QLabel("<b>Support Development:</b>")
        support_label.setTextFormat(QtCore.Qt.RichText)
        layout.addWidget(support_label)
        
        # Button layout
        button_layout = QtWidgets.QHBoxLayout()
        
        # Copy BTC address button
        btc_button = QtWidgets.QPushButton("📋 Copy BTC Address")
        btc_button.clicked.connect(lambda: self.copy_btc_address())
        button_layout.addWidget(btc_button)
        
        button_layout.addStretch()
        
        # Close button
        close_button = QtWidgets.QPushButton("Close")
        close_button.clicked.connect(dialog.accept)
        close_button.setDefault(True)
        button_layout.addWidget(close_button)
        
        layout.addLayout(button_layout)
        
        dialog.exec()
    
    def copy_btc_address(self):
        """Copy Bitcoin address to clipboard"""
        btc_address = "bc1qnnwxfqw6sfrmtvzav0ec366uf8xdc3ukytmjtw"
        clipboard = QtWidgets.QApplication.clipboard()
        clipboard.setText(btc_address)
        
        # Show confirmation message
        QtWidgets.QMessageBox.information(self, "Copied", 
                                        f"Bitcoin address copied to clipboard:\n{btc_address}")

    def auto_refresh_stl_preview(self):
        """Automatically refresh STL preview if window is open and visible"""
        if (hasattr(self, 'stl_preview_window') and 
            self.stl_preview_window is not None and 
            self.stl_preview_window.isVisible() and
            self.pixels_per_mm is not None):
            try:
                # Use effective contours (with rounded corners) for preview
                effective_contours = self.viewport.get_effective_contours()
                print(f"Auto-refreshing STL preview: {len(effective_contours)} contours, ppm={self.pixels_per_mm}")
                
                # Get viewport snapshot for background plane
                try:
                    viewport_snapshot = self.viewport.get_viewport_snapshot()
                    if viewport_snapshot is not None:
                        print(f"Got viewport snapshot: {viewport_snapshot.width()}x{viewport_snapshot.height()}")
                    else:
                        print("No viewport snapshot available")
                except Exception as e:
                    print(f"Failed to get viewport snapshot: {e}")
                    viewport_snapshot = None
                
                # Pass snapshot as viewport_image to set_contours
                if viewport_snapshot is not None:
                    self.stl_preview_window.set_contours((effective_contours, viewport_snapshot), self.pixels_per_mm, self.hidden_layers)
                else:
                    self.stl_preview_window.set_contours(effective_contours, self.pixels_per_mm, self.hidden_layers)
            except Exception as e:
                print(f"Auto-refresh STL preview failed: {e}")

    def add_layer(self, contour: List[QtCore.QPointF]):
            # Accept either a contour object (list of QPointF) or a string layer name.
            name = None
            try:
                # Prefer to derive the type name from viewport.contour_types when available
                if hasattr(self, 'viewport') and hasattr(self.viewport, 'contour_types') and len(self.viewport.contour_types) > 0:
                    # Use the most-recent contour type (the one that was just added)
                    type_name = self.viewport.contour_types[-1]
                    idx = len(self.viewport.contours)
                    name = f"{type_name} {idx}"
                else:
                    # Fallback: if caller passed a string like 'Contour N', use it; otherwise fallback to generic label
                    if isinstance(contour, str):
                        name = contour
                    else:
                        name = f"Contour {len(self.viewport.contours) if hasattr(self, 'viewport') else 0}"
            except Exception:
                name = f"Contour {len(self.viewport.contours) if hasattr(self, 'viewport') else 0}"

            self.layers_panel.add_layer(name)
            # Auto-refresh STL preview if open
            self.auto_refresh_stl_preview()

    def add_ruler_layer(self, ruler_index: int):
        """Add ruler line to layers panel"""
        if ruler_index < len(self.viewport.ruler_lines):
            ruler_line = self.viewport.ruler_lines[ruler_index]
            real_length = ruler_line['real_length_mm']
            
            # Format name with dimension
            if real_length >= 1000:
                dim_text = f"{real_length/1000:.2f}m"
            elif real_length >= 1:
                dim_text = f"{real_length:.1f}mm"
            else:
                dim_text = f"{real_length:.2f}mm"
            
            name = f"📏 Ruler {ruler_index + 1} ({dim_text})"
            self.layers_panel.add_layer(name, layer_type='ruler')

    def layer_visibility_changed(self, layer_index, is_hidden):
        """Called when layer visibility is toggled"""
        total_contours = len(self.viewport.contours)
        
        if layer_index < total_contours:
            # This is a contour layer
            if is_hidden:
                self.hidden_layers.add(layer_index)
            else:
                self.hidden_layers.discard(layer_index)
        else:
            # This is a ruler layer
            ruler_index = layer_index - total_contours
            if is_hidden:
                self.hidden_rulers.add(ruler_index)
            else:
                self.hidden_rulers.discard(ruler_index)
                
        self.viewport.update()
        # Auto-refresh STL preview if open
        self.auto_refresh_stl_preview()
        
    def delete_layer_by_index(self, layer_index):
        """Called when layer delete button is clicked"""
        try:
            total_contours = len(self.viewport.contours)
            
            if layer_index < total_contours:
                # Deleting a contour layer
                del self.viewport.contours[layer_index]
                
                # Update indices of remaining contours
                for i in range(layer_index, len(self.viewport.contours)):
                    contour = self.viewport.contours[i]
                    # Update contour index in LayerItemWidget
                    if i < len(self.layers_panel.layer_widgets):
                        widget = self.layers_panel.layer_widgets[i]
                        widget.layer_index = i
                        # Update layer name to reflect new index and preserve type name when possible
                        if hasattr(self.viewport, 'contour_types') and i < len(self.viewport.contour_types):
                            type_name = self.viewport.contour_types[i]
                            widget.name_label.setText(f'{type_name} {i+1}')
                        else:
                            widget.name_label.setText(f'Contour {i+1}')
                
                # Update hidden layers set after deletion (contours only)
                self.hidden_layers = {i-1 if i > layer_index else i for i in self.hidden_layers if i != layer_index}
                
                # Update ruler layer indices in widgets (they shift down by 1)
                ruler_start_index = len(self.viewport.contours)
                for i, widget in enumerate(self.layers_panel.layer_widgets[ruler_start_index:], ruler_start_index):
                    widget.layer_index = i
                    
            else:
                # Deleting a ruler layer
                ruler_index = layer_index - total_contours
                if 0 <= ruler_index < len(self.viewport.ruler_lines):
                    del self.viewport.ruler_lines[ruler_index]
                    
                    # Update ruler layer indices in widgets
                    ruler_start_index = len(self.viewport.contours)
                    for i, widget in enumerate(self.layers_panel.layer_widgets[ruler_start_index:], ruler_start_index):
                        widget.layer_index = i
                        # Update ruler name with new index
                        if i >= ruler_start_index:
                            ruler_idx = i - ruler_start_index
                            if ruler_idx < len(self.viewport.ruler_lines):
                                real_length = self.viewport.ruler_lines[ruler_idx]['real_length_mm']
                                if real_length >= 1000:
                                    dim_text = f"{real_length/1000:.2f}m"
                                elif real_length >= 1:
                                    dim_text = f"{real_length:.1f}mm"
                                else:
                                    dim_text = f"{real_length:.2f}mm"
                                widget.name_label.setText(f'Ruler {ruler_idx+1} ({dim_text})')
                    
                    # Update hidden rulers set after deletion
                    self.hidden_rulers = {i-1 if i > ruler_index else i for i in self.hidden_rulers if i != ruler_index}
            
            # Remove from layers panel
            self.layers_panel.remove_layer(layer_index)
            
            self.viewport.update()
            # Auto-refresh STL preview if open
            self.auto_refresh_stl_preview()
        except Exception as e:
            print(f"Error deleting layer: {e}")

    def _on_layer_selection_changed(self):
        # Legacy method - keeping for compatibility but not used with new LayersPanel
        pass

    def _on_hide_layer(self):
        # Legacy method - keeping for compatibility but not used with new LayersPanel  
        pass

    def _on_delete_layer(self):
        # Legacy method - keeping for compatibility but not used with new LayersPanel
        pass

    def _on_layer_context(self, pos):
        # Legacy context menu - no longer used with new LayersPanel
        pass
        

    def on_measurement_finished(self, pixels: float):
        # Use previous measurement as default value if available
        default_value = self.last_measurement_mm if self.last_measurement_mm is not None else 10.0
        mm, ok = QtWidgets.QInputDialog.getDouble(
            self, 'Set Size', 
            'Enter real length in mm for measured segment:', 
            value=default_value,
            decimals=3
        )
        
        # Reset measurement state after dialog (whether OK or Cancel)
        self.viewport._measuring = False
        self.viewport._pending_measurement = False
        self.update_mode_label()
        
        if ok and mm > 0:
            pixels_per_mm = pixels / mm
            self.pixels_per_mm = pixels_per_mm
            self.last_measurement_mm = mm  # Store for scale reference bar
            self.status.showMessage(f'Calibrated: {pixels_per_mm:.4f} px/mm')
            
            # Disable perspective tools after scale is set - no going back without reload
            self.action_quad.setEnabled(False)
            self.action_rectify.setEnabled(False)
            
            # enable Add Contour only if image is rectified
            if self.image_rectified is not None:
                self._enable_contour_actions(True)
            # save calibration to disk
            try:
                self._save_calibration()
            except Exception:
                pass
            # Update display to show scale reference
            self.viewport.update()

    def on_rectify(self):
        if cv2 is None or np is None:
            QtWidgets.QMessageBox.warning(self, 'Rectify', 'OpenCV is not available')
            return

        quad = self.viewport.get_quad()
        if not quad:
            QtWidgets.QMessageBox.warning(self, 'Rectify', 'No quad selection found')
            return

        print(f"DEBUG: Raw quad coordinates: {quad}")

        # Reset contours since geometry changes after rectify
        self.viewport.contours = []
        self.viewport.current_contour = []
        self.auto_refresh_stl_preview()

        # 1) Order quad points TL,TR,BR,BL using enhanced centroid and angle method (Variant S Enhanced)
        def _order_points_variant_s_enhanced(pts):
            """Enhanced 4-point ordering with better precision"""
            pts = np.asarray(pts, dtype=np.float32)
            if len(pts) != 4:
                raise ValueError("Expected exactly 4 points")
            
            print(f"Input points: {pts}")
            
            # Calculate centroid
            cx = np.mean(pts[:, 0])
            cy = np.mean(pts[:, 1])
            print(f"Centroid: ({cx:.1f}, {cy:.1f})")
            
            # Calculate angles from centroid to each point
            angles = []
            for pt in pts:
                angle = np.arctan2(pt[1] - cy, pt[0] - cx)
                angles.append(angle)
            
            # Sort points by angle (starting from top-left quadrant)
            sorted_indices = np.argsort(angles)
            sorted_pts = pts[sorted_indices]
            sorted_angles = np.array(angles)[sorted_indices]
            
            print(f"Sorted by angle: {sorted_angles}")
            
            # Find the most top-left point (smallest x+y sum)
            sums = [pt[0] + pt[1] for pt in sorted_pts]
            top_left_idx = np.argmin(sums)
            
            # Reorder starting from top-left, going clockwise
            rect = np.zeros((4, 2), dtype=np.float32)
            for i in range(4):
                rect[i] = sorted_pts[(top_left_idx + i) % 4]
            
            # Verify order: TL should have smallest x+y, BR should have largest x+y
            tl_sum = rect[0][0] + rect[0][1]  # top-left
            br_sum = rect[2][0] + rect[2][1]  # bottom-right
            
            if tl_sum > br_sum:
                # Order is reversed, flip it
                rect = rect[::-1]
                print("Reversed point order for correct TL->BR sequence")
            
            print(f"Enhanced ordered: TL={rect[0]}, TR={rect[1]}, BR={rect[2]}, BL={rect[3]}")
            
            # Validation: check if this makes a reasonable rectangle
            # Calculate side lengths for validation
            top_len = np.linalg.norm(rect[1] - rect[0])
            right_len = np.linalg.norm(rect[2] - rect[1])
            bottom_len = np.linalg.norm(rect[3] - rect[2])
            left_len = np.linalg.norm(rect[0] - rect[3])
            
            print(f"Side lengths: top={top_len:.1f}, right={right_len:.1f}, bottom={bottom_len:.1f}, left={left_len:.1f}")
            
            # Check if opposite sides are roughly similar (perspective tolerance)
            width_ratio = min(top_len, bottom_len) / max(top_len, bottom_len)
            height_ratio = min(left_len, right_len) / max(left_len, right_len)
            
            if width_ratio < 0.3 or height_ratio < 0.3:
                print(f"Warning: Extreme perspective distortion detected (ratios: {width_ratio:.2f}, {height_ratio:.2f})")
            
            return rect

        # 2) Quad with 5% framing offset
        src = _order_points_variant_s_enhanced(np.array(quad, dtype=np.float32))
        
        # Add 5% offset for better framing (expand from center)
        quad_center = np.mean(src, axis=0)
        framed_src = []
        
        for point in src:
            # Vector from center to point
            direction = point - quad_center
            # Expand by 5% for framing
            framed_point = quad_center + direction * 1.05
            framed_src.append(framed_point)
        
        src = np.array(framed_src, dtype=np.float32)
        
        print(f"Quad framing: 5% offset from center")
        print(f"Framed points: TL={src[0]}, TR={src[1]}, BR={src[2]}, BL={src[3]}")

        # 3) GEOMETRIC LOCAL COORDINATE SYSTEM based on bottom edge (metodologia lokalna)
        # Extract points in order: TL, TR, BR, BL
        TL, TR, BR, BL = src[0], src[1], src[2], src[3]
        
        # 1) Define local coordinate system based on bottom edge
        b = BR - BL  # base vector
        b_norm = np.linalg.norm(b)
        if b_norm < 1e-6:
            raise ValueError("Bottom edge is degenerate")
        
        # Unit direction vectors
        e_x = b / b_norm  # X axis along bottom edge
        e_y = np.array([-e_x[1], e_x[0]])  # Y axis perpendicular to X
        
        print(f"Local coordinate system:")
        print(f"  Base vector b = {b}")
        print(f"  Unit X axis e_x = {e_x}")
        print(f"  Unit Y axis e_y = {e_y}")
        
        # 2) Transform all points to local coordinates
        def to_local(p):
            rel = p - BL
            x_prime = np.dot(rel, e_x)
            y_prime = np.dot(rel, e_y)
            return np.array([x_prime, y_prime])
        
        TL_local = to_local(TL)
        TR_local = to_local(TR)
        BR_local = to_local(BR)
        BL_local = to_local(BL)
        
        print(f"Local coordinates:")
        print(f"  TL' = {TL_local}")
        print(f"  TR' = {TR_local}")
        print(f"  BR' = {BR_local}")
        print(f"  BL' = {BL_local}")
        
        # 3) Calculate dimensions in local coordinate system
        w_bot = BR_local[0] - BL_local[0]  # bottom width
        w_top = TR_local[0] - TL_local[0]  # top width
        h_left = TL_local[1] - BL_local[1]  # left height
        h_right = TR_local[1] - BR_local[1]  # right height
        
        print(f"Local dimensions:")
        print(f"  w_bot = {w_bot:.1f}, w_top = {w_top:.1f}")
        print(f"  h_left = {h_left:.1f}, h_right = {h_right:.1f}")
        
        # 4) Calculate side slopes (tangent of angle relative to base)
        x_diff_L = abs(TL_local[0] - BL_local[0])
        x_diff_R = abs(TR_local[0] - BR_local[0])
        
        # Prevent division by zero, cap at reasonable max slope
        m_L = abs(h_left / max(x_diff_L, 1e-3)) if x_diff_L > 1e-3 else 10.0
        m_R = abs(h_right / max(x_diff_R, 1e-3)) if x_diff_R > 1e-3 else 10.0
        
        # Cap slopes at reasonable maximum
        m_L = min(m_L, 10.0)
        m_R = min(m_R, 10.0)
        
        print(f"Side slopes:")
        print(f"  m_L = {m_L:.2f}, m_R = {m_R:.2f}")
        
        # 5) Calculate horizontal expansion needed for top
        delta_x = (w_bot - w_top) / 2.0
        
        # 6) Calculate vertical expansion using geometric slope analysis
        # Use conservative approach (worst case slope)
        delta_H_conservative = max(abs(m_L), abs(m_R)) * delta_x
        # Use averaged approach
        delta_H_averaged = (abs(m_L) + abs(m_R)) / 2.0 * delta_x
        
        # Choose conservative approach for better results
        delta_H = delta_H_conservative
        
        print(f"Perspective correction calculation:")
        print(f"  Horizontal expansion: delta_x = {delta_x:.1f}")
        print(f"  Vertical correction: delta_H = {delta_H:.1f}")
        print(f"  Conservative vs Averaged: {delta_H_conservative:.1f} vs {delta_H_averaged:.1f}")

        # 7) ENHANCED: Calculate proper rectangle with edge averaging and rotation correction
        
        # DEBUGGING: Add option to disable averaging temporarily
        use_edge_averaging = False  # Set to False to debug deformation
        apply_rotation_correction = False  # Set to False to disable rotation
        
        if use_edge_averaging:
            # Average opposite edges for better alignment
            w_avg = (w_bot + w_top) / 2.0
            h_avg = (abs(h_left) + abs(h_right)) / 2.0
            
            print(f"Edge averaging ENABLED:")
            print(f"  Original: w_bot={w_bot:.1f}, w_top={w_top:.1f}")
            print(f"  Original: h_left={h_left:.1f}, h_right={h_right:.1f}")
            print(f"  Averaged: w_avg={w_avg:.1f}, h_avg={h_avg:.1f}")
            
            W = int(abs(w_avg))
            base_height = h_avg + delta_H
        else:
            # Use original method (no averaging)
            print(f"Edge averaging DISABLED (using original method):")
            print(f"  Using: w_bot={w_bot:.1f}, max(h_left, h_right)={max(abs(h_left), abs(h_right)):.1f}")
            
            W = int(abs(w_bot))
            base_height = max(abs(h_left), abs(h_right)) + delta_H
        
        # Fine-tuning multiplier for better perception
        scale_y = 1.05  # Adjust this for fine-tuning (1.0-1.2 range)
        
        # Add 10% offset + scale multiplier
        height_offset = base_height * 0.10
        H = int((base_height + height_offset) * scale_y)
        
        print(f"Final dimensions calculation:")
        print(f"  Base calculation: W={W}, H_base={int(base_height)}")
        print(f"  10% height offset: +{height_offset:.1f}")
        print(f"  Scale_y multiplier: {scale_y}")
        print(f"  Final enhanced: W={W}, H={H} (ratio {W/H:.3f})")

        # 8) ROTATION CORRECTION: Ensure alignment to viewport axes
        # Calculate rotation angle of bottom edge relative to horizontal
        bottom_vector = BR - BL
        rotation_angle = np.arctan2(bottom_vector[1], bottom_vector[0])  # in radians
        rotation_degrees = np.degrees(rotation_angle)
        
        print(f"Rotation analysis:")
        print(f"  Bottom edge vector: {bottom_vector}")
        print(f"  Rotation angle: {rotation_degrees:.2f}°")
        
        # If rotation is significant (> 2 degrees), apply correction
        should_apply_rotation = abs(rotation_degrees) > 2.0 and apply_rotation_correction
        
        if should_apply_rotation:
            print(f"  Applying rotation correction: {-rotation_degrees:.2f}°")
            
            # Create rotation matrix
            rotation_matrix = cv2.getRotationMatrix2D(
                center=(W/2, H/2),  # rotate around center
                angle=-rotation_degrees,  # negative to correct
                scale=1.0
            )
        else:
            if not apply_rotation_correction:
                print(f"  Rotation correction DISABLED")
            else:
                print(f"  Rotation is minimal, no correction needed")
            rotation_matrix = None
            should_apply_rotation = False

        # 8) Check for manual dimensions override
        manual_width, manual_height = self.viewport.get_quad_manual_dimensions()
        
        if manual_width and manual_height:
            # Use manual dimensions (in mm, convert to pixels)
            print(f"Manual override: {manual_width}mm × {manual_height}mm")
            if self.pixels_per_mm:
                W = max(1, int(round(manual_width * self.pixels_per_mm)))
                H = max(1, int(round(manual_height * self.pixels_per_mm)))
                print(f"Manual dimensions in pixels: {W}x{H}")
            else:
                print("Warning: No calibration found, using manual dimensions as pixel values")
                W = max(1, int(round(manual_width)))
                H = max(1, int(round(manual_height)))
        
        print(f"Final enhanced-geometry dimensions: {W}x{H} (ratio {W/H:.3f})")
        
        # 5) Build destination rectangle using REAL proportions
        # This preserves the actual shape instead of arbitrary dimensions
        dst = np.array([
            [0, 0],
            [W - 1, 0], 
            [W - 1, H - 1],
            [0, H - 1]
        ], dtype=np.float32)

        try:
            qimg = self.viewport._pixmap.toImage().convertToFormat(QtGui.QImage.Format.Format_RGBA8888)
            w0, h0 = qimg.width(), qimg.height()
            bpl = qimg.bytesPerLine()
            buf = bytes(qimg.constBits())
            arr2d = np.frombuffer(buf, dtype=np.uint8).reshape((h0, bpl))
            rgba = arr2d[:, : w0 * 4].reshape((h0, w0, 4))
            bgr = cv2.cvtColor(rgba, cv2.COLOR_RGBA2BGR)
            
            # Apply homography transformation
            M = cv2.getPerspectiveTransform(src, dst)
            warped = cv2.warpPerspective(bgr, M, (W, H))
            
            # Apply rotation correction if needed
            if should_apply_rotation and rotation_matrix is not None:
                print(f"Applying post-warp rotation correction: {-rotation_degrees:.2f}°")
                warped = cv2.warpAffine(warped, rotation_matrix, (W, H), 
                                       borderMode=cv2.BORDER_CONSTANT, 
                                       borderValue=(0, 0, 0))
            
            rgba = cv2.cvtColor(warped, cv2.COLOR_BGR2RGBA)
            h2, w2, _ = rgba.shape

            print(f"Enhanced Variant S rectification:")
            print(f"  Original image: {w0}x{h0}")
            print(f"  Target dimensions: {W}x{H}")
            print(f"  Warped result: {w2}x{h2}")
            print(f"  Aspect ratios: original={w0/h0:.3f}, target={W/H:.3f}, result={w2/h2:.3f}")
            if should_apply_rotation:
                print(f"  Rotation correction applied: {-rotation_degrees:.2f}°")
            
            qimg2 = QtGui.QImage(rgba.data, w2, h2, QtGui.QImage.Format.Format_RGBA8888).copy()
            self.image_rectified = qimg2.copy()
            self.viewport.load_image(qimg2, preserve_dimensions=True)  # Keep exact rectified size
            # Save rectified image to application working directory
            try:
                out_path = os.path.join(os.getcwd(), 'ract.temp.png')
                saved = qimg2.save(out_path, 'PNG')
                if saved and hasattr(self, 'status'):
                    self.status.showMessage(f'Rectified saved: {out_path}')
            except Exception as save_err:
                print(f"Failed to save ract.temp.png: {save_err}")
            self.viewport.quad = None
            if self.pixels_per_mm is not None:
                self._enable_contour_actions(True)
        except Exception as e:
            QtWidgets.QMessageBox.warning(self, 'Rectify', f'Failed: {e}')

    def _save_calibration(self):
        if self.pixels_per_mm is None:
            return
        cfg = {'pixels_per_mm': float(self.pixels_per_mm)}
        try:
            path = os.path.join(os.path.dirname(__file__), 'calibration.json')
            with open(path, 'w', encoding='utf-8') as f:
                json.dump(cfg, f)
        except Exception:
            pass

    def _load_calibration(self):
        path = os.path.join(os.path.dirname(__file__), 'calibration.json')
        if not os.path.exists(path):
            return
        try:
            with open(path, 'r', encoding='utf-8') as f:
                cfg = json.load(f)
            v = cfg.get('pixels_per_mm')
            if v:
                self.pixels_per_mm = float(v)
                self.status.showMessage(f'Loaded calibration: {self.pixels_per_mm:.4f} px/mm')
        except Exception:
            pass

    def export_stl(self):
        """Export contours as STL file"""
        if not self.viewport.contours:
            QtWidgets.QMessageBox.information(self, 'Export STL', 'No contours to export')
            return
        if self.pixels_per_mm is None:
            QtWidgets.QMessageBox.warning(self, 'Export STL', 'Set Size to calibrate scale before exporting')
            return
            
        filename, _ = QtWidgets.QFileDialog.getSaveFileName(
            self, 'Export STL', 'contours.stl', 'STL Files (*.stl)')
        if not filename:
            return
            
        try:
            # Use effective contours (with rounded corners) for export
            effective_contours = self.viewport.get_effective_contours()
            mesh = self.generate_stl_for_export(effective_contours, self.pixels_per_mm, getattr(self, 'hidden_layers', set()))
            if mesh:
                mesh.export(filename)
                self.status.showMessage(f'STL exported: {filename}')
                QtWidgets.QMessageBox.information(self, "Export STL", f"STL successfully exported to:\n{filename}")
            else:
                QtWidgets.QMessageBox.warning(self, 'Export STL', 'Failed to generate mesh')
        except Exception as e:
            QtWidgets.QMessageBox.warning(self, 'Export STL', f'Export failed: {e}\n\nTry:\n1. Check contour validity\n2. Ensure scale is set\n3. Install trimesh: pip install trimesh')
            
    def generate_stl_for_export(self, contours, pixels_per_mm, hidden_layers=None):
        """Generate STL mesh for export without requiring OpenGL context"""
        if not trimesh:
            raise ImportError("trimesh library not available. Install with: pip install trimesh")
            
        import numpy as np
        
        if hidden_layers is None:
            hidden_layers = set()
        
        all_vertices = []
        all_faces = []
        vertex_offset = 0
        
        layer_height = 1.0  # 1mm per layer
        
        for layer_idx, contour in enumerate(contours):
            # Skip hidden layers for export (or include with note)
            # if layer_idx in hidden_layers:
            #     continue
                
            # Convert contour points to mm coordinates
            points_mm = []
            for pt in contour:
                x_mm = pt.x() / pixels_per_mm
                y_mm = pt.y() / pixels_per_mm
                points_mm.append([x_mm, y_mm])
                
            if len(points_mm) < 3:
                continue
                
            # Create bottom and top vertices for this layer
            z_bottom = layer_idx * layer_height
            z_top = (layer_idx + 1) * layer_height
            
            layer_vertices = []
            # Bottom vertices
            for x, y in points_mm:
                layer_vertices.append([x, y, z_bottom])
            # Top vertices  
            for x, y in points_mm:
                layer_vertices.append([x, y, z_top])
                
            n_points = len(points_mm)
            
            # Side faces (connect bottom to top)
            for i in range(n_points):
                next_i = (i + 1) % n_points
                
                # Two triangles per side face
                # Triangle 1: bottom[i], bottom[next_i], top[i]
                face1 = [vertex_offset + i, vertex_offset + next_i, vertex_offset + n_points + i]
                # Triangle 2: bottom[next_i], top[next_i], top[i]  
                face2 = [vertex_offset + next_i, vertex_offset + n_points + next_i, vertex_offset + n_points + i]
                
                all_faces.extend([face1, face2])
                
            # Top and bottom faces (triangulate polygon)
            try:
                # Simple fan triangulation
                for i in range(1, n_points - 1):
                    # Bottom face (clockwise)
                    bottom_face = [vertex_offset, vertex_offset + i + 1, vertex_offset + i]
                    # Top face (counter-clockwise)
                    top_face = [vertex_offset + n_points, vertex_offset + n_points + i, vertex_offset + n_points + i + 1]
                    all_faces.extend([bottom_face, top_face])
            except Exception as tri_error:
                print(f"Triangulation error for layer {layer_idx}: {tri_error}")
                
            all_vertices.extend(layer_vertices)
            vertex_offset += len(layer_vertices)
        
        if not all_vertices or not all_faces:
            raise ValueError("No valid geometry generated from contours")
            
        # Create trimesh object
        try:
            vertices_array = np.array(all_vertices, dtype=np.float64)
            faces_array = np.array(all_faces, dtype=np.int32)
            
            mesh = trimesh.Trimesh(vertices=vertices_array, faces=faces_array)
            
            # Validate and fix mesh if needed
            if not mesh.is_watertight:
                mesh.fill_holes()
                
            return mesh
        except Exception as mesh_error:
            raise ValueError(f"Mesh creation failed: {mesh_error}")


class STLPreviewWidget(QOpenGLWidget if OPENGL_AVAILABLE else QtWidgets.QWidget):
    """3D STL preview widget with OpenGL rendering"""
    
    def __init__(self):
        super().__init__()
        self.setMinimumSize(400, 300)
        self.mesh = None
        self.rotation_x = 15.0
        self.rotation_y = 45.0
        self.zoom = 1.0
        self.last_pos = None
        self.setMouseTracking(True)
        
        if OPENGL_AVAILABLE:
            # OpenGL is available - use proper 3D rendering
            self.vertices = []
            self.faces = []
            # Background image support
            self.bg_qimage = None
            self.bg_pixels_per_mm = None
            self.bg_texture = None
        
    def set_mesh(self, mesh):
        self.mesh = mesh
        if OPENGL_AVAILABLE and mesh and hasattr(mesh, 'vertices') and hasattr(mesh, 'faces'):
            # Prepare mesh data for OpenGL
            self.vertices = mesh.vertices.flatten().astype('float32')
            self.faces = mesh.faces.flatten().astype('uint32')
        self.update()

    def set_background_image(self, qimage, pixels_per_mm=None):
        """Set background image (Qt QImage) and pixels_per_mm used to map image size to mesh coords.
        Only used for preview (not export)."""
        if qimage is None:
            self.bg_qimage = None
            self.bg_pixels_per_mm = None
            if self.bg_texture is not None:
                try:
                    # Clean up OpenGL texture if it exists
                    if isinstance(self.bg_texture, int):
                        glDeleteTextures(1, [self.bg_texture])
                except Exception:
                    pass
                self.bg_texture = None
            self.update()
            return

        # Accept QPixmap, QImage, or numpy array (as HxWx3/4)
        if isinstance(qimage, QtGui.QPixmap):
            qimage = qimage.toImage()
        
        self.bg_qimage = qimage
        self.bg_pixels_per_mm = pixels_per_mm

        # Clear existing texture
        if self.bg_texture is not None:
            try:
                if isinstance(self.bg_texture, int):
                    glDeleteTextures(1, [self.bg_texture])
            except Exception:
                pass
            self.bg_texture = None

        # Create texture immediately if OpenGL context is current
        if OPENGL_AVAILABLE and self.bg_qimage is not None:
            try:
                if QtGui.QOpenGLContext.currentContext() is not None:
                    print("Creating texture immediately - context available")
                    self._create_bg_texture()
                else:
                    print("Cannot create texture now - no OpenGL context, will create in paintGL")
            except Exception as e:
                print(f"Immediate texture creation failed: {e}")
        
        self.update()

    def _create_bg_texture(self):
        """Create OpenGL texture from bg_qimage using pure OpenGL calls"""
        if not OPENGL_AVAILABLE or self.bg_qimage is None:
            print(f"Cannot create texture: OPENGL_AVAILABLE={OPENGL_AVAILABLE}, bg_qimage={self.bg_qimage is not None}")
            return
            
        try:
            if QtGui.QOpenGLContext.currentContext() is None:
                print("No current OpenGL context!")
                return
                
            print(f"Creating texture from image: {self.bg_qimage.width()}x{self.bg_qimage.height()}")
            
            # TRY SIMPLE TEST TEXTURE FIRST
            # Create a simple 2x2 test pattern to see if textures work at all
            test_texture = True
            
            if test_texture:
                print("Creating simple test texture instead of image")
                # Generate simple texture ID
                texture_ids = glGenTextures(1)
                if hasattr(texture_ids, '__iter__'):
                    texture_id = int(texture_ids[0])
                else:
                    texture_id = int(texture_ids)
                print(f"Generated test texture ID: {texture_id}")
                
                glBindTexture(GL_TEXTURE_2D, texture_id)
                
                # Create simple 2x2 red/white checkerboard pattern
                import array
                test_data = array.array('B', [
                    255, 0, 0,    255, 255, 255,  # Red, White
                    255, 255, 255,    255, 0, 0   # White, Red
                ])
                
                # Set texture parameters
                glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_NEAREST)
                glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_NEAREST)
                glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, GL_CLAMP_TO_EDGE)
                glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, GL_CLAMP_TO_EDGE)
                
                # Upload test data
                glTexImage2D(GL_TEXTURE_2D, 0, GL_RGB, 2, 2, 0, GL_RGB, GL_UNSIGNED_BYTE, test_data.tobytes())
                
                glBindTexture(GL_TEXTURE_2D, 0)
                self.bg_texture = texture_id
                print(f"Test texture created with ID: {texture_id}")
                return
                
            # ORIGINAL IMAGE TEXTURE CODE (skipped for now)            
            # Convert QImage to RGB format that OpenGL can use
            original_format = self.bg_qimage.format()
            img = self.bg_qimage.convertToFormat(QtGui.QImage.Format_RGB888)
            print(f"Converted image format from {original_format} to RGB888")
            
            # Get image data as bytes
            width = img.width()
            height = img.height()
            bytes_per_line = img.bytesPerLine()
            expected_bytes = width * height * 3  # RGB = 3 bytes per pixel
            
            # Get raw pointer to image data
            img_data = img.bits()
            actual_size = img.sizeInBytes() if hasattr(img, 'sizeInBytes') else (height * bytes_per_line)
            
            print(f"Image data: {width}x{height}, bytes_per_line={bytes_per_line}, expected={expected_bytes}, actual={actual_size}")
            
            # Generate OpenGL texture using pure GL calls
            texture_ids = glGenTextures(1)
            # Convert numpy array to int if necessary
            if hasattr(texture_ids, '__iter__'):
                texture_id = int(texture_ids[0])
            else:
                texture_id = int(texture_ids)
            print(f"Generated texture ID: {texture_id} (type: {type(texture_id)})")
            
            glBindTexture(GL_TEXTURE_2D, texture_id)
            
            # Set texture parameters
            glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_LINEAR)
            glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_LINEAR)
            glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, GL_CLAMP_TO_EDGE)
            glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, GL_CLAMP_TO_EDGE)
            
            # Upload texture data
            print(f"Uploading texture data to GPU...")
            glTexImage2D(GL_TEXTURE_2D, 0, GL_RGB, width, height, 0, GL_RGB, GL_UNSIGNED_BYTE, img_data)
            
            # Check for OpenGL errors
            error = glGetError()
            if error != GL_NO_ERROR:
                print(f"OpenGL error after texture upload: {error}")
                self.bg_texture = None
                return
            else:
                print("Texture upload successful, no OpenGL errors")
            
            glBindTexture(GL_TEXTURE_2D, 0)  # Unbind
            
            # Store texture ID instead of QOpenGLTexture object
            self.bg_texture = texture_id
            print(f"Texture created successfully with ID: {texture_id}")
            
        except Exception as e:
            print(f"Texture creation failed: {e}")
            import traceback
            traceback.print_exc()
            self.bg_texture = None
        
    def initializeGL(self):
        global OPENGL_AVAILABLE
        if not OPENGL_AVAILABLE:
            return
            
        try:
            # Test OpenGL context
            version = glGetString(GL_VERSION)
            print(f"OpenGL version: {version}")
            
            # Basic OpenGL setup with error checking
            glEnable(GL_DEPTH_TEST)
            glDepthFunc(GL_LESS)
            
            # Set clear color to dark blue for better visibility
            glClearColor(0.1, 0.2, 0.3, 1.0)
            
            # Disable lighting initially for simpler rendering
            glDisable(GL_LIGHTING)
            
            # Enable face culling for better performance
            glEnable(GL_CULL_FACE)
            glCullFace(GL_BACK)
            glFrontFace(GL_CCW)
            
            # Add transparency support for layer visibility
            glEnable(GL_BLEND)
            glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)
            
            # Enable textures for background plane
            try:
                glEnable(GL_TEXTURE_2D)
            except Exception:
                pass
            
            # Create background texture if image is ready
            if self.bg_qimage is not None and self.bg_texture is None:
                self._create_bg_texture()
            
            # Check for OpenGL errors
            error = glGetError()
            if error != GL_NO_ERROR:
                print(f"OpenGL initialization error: {error}")
                
        except Exception as e:
            print(f"OpenGL initialization failed: {e}")
            OPENGL_AVAILABLE = False
        
    def resizeGL(self, width, height):
        if not OPENGL_AVAILABLE:
            return
            
        glViewport(0, 0, width, height)
        glMatrixMode(GL_PROJECTION)
        glLoadIdentity()
        
        # Set up perspective projection
        aspect = width / height if height != 0 else 1
        gluPerspective(45.0, aspect, 0.1, 100.0)
        
        glMatrixMode(GL_MODELVIEW)
        
    def paintGL(self):
        global OPENGL_AVAILABLE
        if not OPENGL_AVAILABLE:
            return
            
        try:
            # Create background texture if needed and context is available
            if self.bg_qimage is not None and self.bg_texture is None:
                print("Creating texture in paintGL - context now available")
                self._create_bg_texture()
            
            # Clear screen with visible color
            glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT)
            
            # Check for OpenGL errors after clear
            error = glGetError()
            if error != GL_NO_ERROR:
                print(f"OpenGL clear error: {error}")
                return
            
            # Reset transformations
            glLoadIdentity()
            
            # Move camera back and apply zoom and rotations
            zoom_distance = -5.0 / self.zoom  # Apply zoom by adjusting camera distance
            glTranslatef(0.0, 0.0, zoom_distance)
            glRotatef(self.rotation_x, 1.0, 0.0, 0.0)
            glRotatef(self.rotation_y, 0.0, 1.0, 0.0)
            
            # Create background texture if needed and context is ready
            if self.bg_qimage is not None and self.bg_texture is None:
                self._create_bg_texture()
            
            # If we have mesh data, draw it with colors for layers
            if self.mesh and hasattr(self.mesh, 'vertices') and hasattr(self.mesh, 'faces'):
                self.draw_mesh()
            else:
                # Draw test cube only when no mesh is available
                glColor3f(1.0, 1.0, 0.0)  # Bright yellow
                self.draw_test_cube()
                
        except Exception as e:
            print(f"OpenGL paint error: {e}")
            # Disable OpenGL on error to prevent further issues
            OPENGL_AVAILABLE = False
            
    def draw_mesh(self):
        if not OPENGL_AVAILABLE or not self.mesh:
            return
            
        try:
            vertices = self.mesh.vertices
            faces = self.mesh.faces
            
            if len(vertices) == 0 or len(faces) == 0:
                self.draw_test_cube()
                return
            
            # Get face colors from mesh metadata
            face_colors = None
            face_opacity = None
            if hasattr(self.mesh, 'metadata') and 'face_colors' in self.mesh.metadata:
                face_colors = self.mesh.metadata['face_colors']
            if hasattr(self.mesh, 'metadata') and 'face_opacity' in self.mesh.metadata:
                face_opacity = self.mesh.metadata['face_opacity']
            
            # Calculate mesh center and scale for optimal viewing
            center = vertices.mean(axis=0)
            centered_vertices = vertices - center
            
            # Calculate bounding box
            min_bounds = centered_vertices.min(axis=0)
            max_bounds = centered_vertices.max(axis=0)
            dimensions = max_bounds - min_bounds
            max_extent = dimensions.max()
            
            # Scale mesh to fit nicely in view (target size: 3 units)
            if max_extent > 0:
                scale = 3.0 / max_extent
                scaled_vertices = centered_vertices * scale
            else:
                scaled_vertices = centered_vertices

            # If we have a background texture/image, draw it as a 3D base object
            try:
                if self.bg_qimage is not None and self.bg_pixels_per_mm is not None:
                    print(f"Drawing background base: image {self.bg_qimage.width()}x{self.bg_qimage.height()}, ppm={self.bg_pixels_per_mm}")
                    
                    # Calculate base object size in mm using image dimensions and scale
                    img_width_px = self.bg_qimage.width()
                    img_height_px = self.bg_qimage.height()
                    
                    # Convert to mm using pixels_per_mm
                    base_width_mm = img_width_px / self.bg_pixels_per_mm
                    base_height_mm = img_height_px / self.bg_pixels_per_mm
                    base_thickness_mm = 0.1  # Only 0.1mm thick base object
                    
                    print(f"Base size in mm: {base_width_mm:.2f} x {base_height_mm:.2f} x {base_thickness_mm:.2f}")
                    
                    # Scale base to match mesh scaling 
                    if max_extent > 0:
                        scale_factor = 3.0 / max_extent  # Same scaling as mesh
                        base_width_scaled = base_width_mm * scale_factor
                        base_height_scaled = base_height_mm * scale_factor
                        base_thickness_scaled = base_thickness_mm * scale_factor
                    else:
                        base_width_scaled = base_width_mm * 0.1  # Fallback scaling
                        base_height_scaled = base_height_mm * 0.1
                        base_thickness_scaled = base_thickness_mm * 0.1
                    
                    # Position base object 1mm below first contour (Z=0 for mesh)
                    # Gap of 1mm between base top and mesh bottom
                    gap_mm = 1.0  # 1mm gap
                    gap_scaled = gap_mm * scale_factor if max_extent > 0 else gap_mm * 0.1
                    
                    z_top = -gap_scaled  # Top of base 1mm below mesh
                    z_bottom = z_top - base_thickness_scaled  # Bottom of base
                    
                    half_w = base_width_scaled / 2
                    half_h = base_height_scaled / 2
                    
                    print(f"Drawing base: size={base_width_scaled:.2f}x{base_height_scaled:.2f}x{base_thickness_scaled:.2f}, z={z_bottom:.2f} to {z_top:.2f}")

                    # Test simple texture binding first
                    print(f"DEBUG: bg_texture = {self.bg_texture}, type = {type(self.bg_texture)}")
                    
                    # Force texture to work - try simpler approach
                    texture_works = False
                    if self.bg_texture is not None:
                        try:
                            # Simple test - just try to bind
                            glEnable(GL_TEXTURE_2D)
                            glBindTexture(GL_TEXTURE_2D, int(self.bg_texture))
                            
                            # Test if texture exists
                            if glIsTexture(int(self.bg_texture)):
                                print("Texture exists and is valid!")
                                texture_works = True
                            else:
                                print("Texture ID is not valid!")
                                
                        except Exception as e:
                            print(f"Texture test failed: {e}")

                    # Draw top surface - SIMPLIFIED to avoid OpenGL errors
                    # Disable texture completely for now to test yellow surface
                    glDisable(GL_TEXTURE_2D)
                    glBindTexture(GL_TEXTURE_2D, 0)
                    glColor4f(1.0, 1.0, 0.0, 1.0)  # BRIGHT YELLOW 
                    
                    # Draw the quad WITHOUT texture coordinates
                    glBegin(GL_QUADS)
                    glVertex3f(-half_w, -half_h, z_top)
                    glVertex3f(half_w, -half_h, z_top)
                    glVertex3f(half_w, half_h, z_top)
                    glVertex3f(-half_w, half_h, z_top)
                    glEnd()
                    
                    # Draw sides without texture in separate block
                    glColor4f(0.7, 0.7, 0.7, 1.0)  # Darker gray for sides
                    glBegin(GL_QUADS)
                    
                    # Bottom surface
                    glVertex3f(-half_w, -half_h, z_bottom)
                    glVertex3f(-half_w, half_h, z_bottom)
                    glVertex3f(half_w, half_h, z_bottom)
                    glVertex3f(half_w, -half_h, z_bottom)
                    
                    # Side surfaces
                    # Front
                    glVertex3f(-half_w, -half_h, z_bottom)
                    glVertex3f(half_w, -half_h, z_bottom)
                    glVertex3f(half_w, -half_h, z_top)
                    glVertex3f(-half_w, -half_h, z_top)
                    
                    # Back
                    glVertex3f(-half_w, half_h, z_top)
                    glVertex3f(half_w, half_h, z_top)
                    glVertex3f(half_w, half_h, z_bottom)
                    glVertex3f(-half_w, half_h, z_bottom)
                    
                    # Left
                    glVertex3f(-half_w, -half_h, z_bottom)
                    glVertex3f(-half_w, -half_h, z_top)
                    glVertex3f(-half_w, half_h, z_top)
                    glVertex3f(-half_w, half_h, z_bottom)
                    
                    # Right
                    glVertex3f(half_w, -half_h, z_top)
                    glVertex3f(half_w, -half_h, z_bottom)
                    glVertex3f(half_w, half_h, z_bottom)
                    glVertex3f(half_w, half_h, z_top)
                    
                    glEnd()

                    print("Base object drawn successfully")

                    # Clean up texture state
                    glBindTexture(GL_TEXTURE_2D, 0)
                    glDisable(GL_TEXTURE_2D)
                            
            except Exception as e:
                print(f"Background base drawing error: {e}")
                # Continue without background
            
            # Enable smooth shading
            glShadeModel(GL_SMOOTH)
            
            # Enable transparency for layer visibility
            glEnable(GL_BLEND)
            glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)
            glEnable(GL_DEPTH_TEST)
            
            # Apply 180° rotation around X axis to flip mesh upright
            # This makes the mesh "stand" on the background base object instead of hanging
            glPushMatrix()
            glRotatef(180.0, 1.0, 0.0, 0.0)  # Rotate 180° around X axis
            
            # Move mesh to sit exactly on top of base object
            # Base object top is at Z=0, so mesh should start from Z=0
            glTranslatef(0.0, 0.0, 0.0)  # Mesh sits directly on base top surface
            
            # Generate distinct colors for each object/layer
            def get_object_color(layer_idx):
                """Generate a distinct color for each layer/object"""
                # Use HSV color space for better color distribution
                import math
                
                # Golden ratio for good color distribution
                golden_ratio = 0.618033988749
                hue = (layer_idx * golden_ratio) % 1.0
                
                # Convert HSV to RGB
                if hue < 1/6:
                    r, g, b = 1.0, hue * 6, 0.0
                elif hue < 2/6:
                    r, g, b = 2.0 - hue * 6, 1.0, 0.0
                elif hue < 3/6:
                    r, g, b = 0.0, 1.0, hue * 6 - 2.0
                elif hue < 4/6:
                    r, g, b = 0.0, 4.0 - hue * 6, 1.0
                elif hue < 5/6:
                    r, g, b = hue * 6 - 4.0, 0.0, 1.0
                else:
                    r, g, b = 1.0, 0.0, 6.0 - hue * 6
                
                return (r, g, b)
            
            # Draw triangles with different colors for each object
            glBegin(GL_TRIANGLES)
            for face_idx, face in enumerate(faces):
                if len(face) >= 3:
                    # Get vertices for this face
                    v0 = scaled_vertices[face[0]]
                    v1 = scaled_vertices[face[1]]
                    v2 = scaled_vertices[face[2]]
                    
                    # Determine color for this face
                    if face_colors is not None and face_idx < len(face_colors):
                        # Use stored layer index for unique object colors
                        layer_idx = face_colors[face_idx]
                        r, g, b = get_object_color(layer_idx)
                        
                        # Get opacity for this face
                        alpha = 0.9  # Default opacity
                        if face_opacity is not None and face_idx < len(face_opacity):
                            alpha = face_opacity[face_idx]
                        
                        glColor4f(r, g, b, alpha)
                    else:
                        # Fallback to Z-based coloring
                        avg_z = (v0[2] + v1[2] + v2[2]) / 3.0
                        z_min = scaled_vertices[:, 2].min()
                        z_max = scaled_vertices[:, 2].max()
                        z_range = z_max - z_min
                        
                        if z_range > 0:
                            layer_ratio = (avg_z - z_min) / z_range
                        else:
                            layer_ratio = 0.5
                        
                        # Fallback rainbow gradient with default opacity
                        if layer_ratio < 0.25:
                            glColor4f(1.0, 0.0, 0.0, 0.9)  # Red
                        elif layer_ratio < 0.5:
                            glColor4f(1.0, 1.0, 0.0, 0.9)  # Yellow
                        elif layer_ratio < 0.75:
                            glColor4f(0.0, 1.0, 0.0, 0.9)  # Green
                        else:
                            glColor4f(0.0, 0.0, 1.0, 0.9)  # Blue
                    
                    # Calculate face normal using cross product
                    edge1 = v1 - v0
                    edge2 = v2 - v0
                    normal = [
                        edge1[1] * edge2[2] - edge1[2] * edge2[1],
                        edge1[2] * edge2[0] - edge1[0] * edge2[2],
                        edge1[0] * edge2[1] - edge1[1] * edge2[0]
                    ]
                    
                    # Normalize the normal vector
                    length = (normal[0]**2 + normal[1]**2 + normal[2]**2)**0.5
                    if length > 0:
                        normal = [n/length for n in normal]
                    else:
                        normal = [0, 0, 1]
                    
                    # Set normal and draw vertices
                    glNormal3fv(normal)
                    glVertex3fv(v0)
                    glVertex3fv(v1)
                    glVertex3fv(v2)
                    
            glEnd()
            
            # Restore matrix after mesh rotation
            glPopMatrix()
            
        except Exception as e:
            print(f"Error drawing mesh: {e}")
            # Restore matrix even if error occurred
            glPopMatrix()
            # Fallback to test cube if mesh drawing fails
            self.draw_test_cube()
    
    def draw_test_cube(self):
        """Draw a simple test cube with bright colors"""
        if not OPENGL_AVAILABLE:
            return
            
        # Draw simple wireframe cube first
        glBegin(GL_LINES)
        glColor3f(1.0, 1.0, 1.0)  # White lines
        
        # Bottom square
        glVertex3f(-1, -1, -1)
        glVertex3f(1, -1, -1)
        glVertex3f(1, -1, -1)
        glVertex3f(1, -1, 1)
        glVertex3f(1, -1, 1)
        glVertex3f(-1, -1, 1)
        glVertex3f(-1, -1, 1)
        glVertex3f(-1, -1, -1)
        
        # Top square
        glVertex3f(-1, 1, -1)
        glVertex3f(1, 1, -1)
        glVertex3f(1, 1, -1)
        glVertex3f(1, 1, 1)
        glVertex3f(1, 1, 1)
        glVertex3f(-1, 1, 1)
        glVertex3f(-1, 1, 1)
        glVertex3f(-1, 1, -1)
        
        # Vertical lines
        glVertex3f(-1, -1, -1)
        glVertex3f(-1, 1, -1)
        glVertex3f(1, -1, -1)
        glVertex3f(1, 1, -1)
        glVertex3f(1, -1, 1)
        glVertex3f(1, 1, 1)
        glVertex3f(-1, -1, 1)
        glVertex3f(-1, 1, 1)
        
        glEnd()
        
    def paintEvent(self, event):
        if OPENGL_AVAILABLE:
            # For QOpenGLWidget, don't implement paintEvent - let it use paintGL
            super().paintEvent(event)
            return
        else:
            # Enhanced fallback rendering for when OpenGL is not available
            painter = QtGui.QPainter(self)
            painter.fillRect(self.rect(), QtGui.QColor(50, 50, 50))
            
            if not self.mesh:
                painter.setPen(QtGui.QColor(150, 150, 150))
                painter.setFont(QtGui.QFont("Arial", 12))
                painter.drawText(self.rect(), QtCore.Qt.AlignCenter, 
                    "No STL mesh to preview\n\n"
                    "⚠️ OpenGL not available\n"
                    "Install PyOpenGL for 3D preview:\n"
                    "pip install PyOpenGL PyOpenGL_accelerate\n\n"
                    "Current mode: Text-based fallback\n"
                    "Mouse controls still work for info display")
                return
                
            # Enhanced mesh information display
            painter.setPen(QtGui.QColor(100, 200, 255))
            painter.setFont(QtGui.QFont("Arial", 11))
            
            # Calculate mesh statistics
            faces_count = len(self.mesh.faces) if hasattr(self.mesh, 'faces') else 0
            vertices_count = len(self.mesh.vertices) if hasattr(self.mesh, 'vertices') else 0
            
            # Calculate bounding box
            bounds_info = ""
            if hasattr(self.mesh, 'vertices') and len(self.mesh.vertices) > 0:
                verts = self.mesh.vertices
                min_bounds = verts.min(axis=0)
                max_bounds = verts.max(axis=0)
                dimensions = max_bounds - min_bounds
                bounds_info = f"Dimensions: {dimensions[0]:.2f} × {dimensions[1]:.2f} × {dimensions[2]:.2f} mm"
            
            # Determine appropriate help message based on build type
            if is_exe_build():
                help_message = (
                    "💡 OpenGL support depends on system:\n"
                    "   • Update graphics drivers\n"
                    "   • Install Visual C++ Redistributable\n"
                    "   • Check hardware OpenGL support"
                )
            else:
                help_message = (
                    "💡 For real 3D preview, install:\n"
                    "   pip install PyOpenGL PyOpenGL_accelerate"
                )
            
            info_text = (
                "🔧 STL Preview (Fallback Mode)\n"
                "⚠️ OpenGL not available - showing mesh info\n\n"
                f"📊 Mesh Statistics:\n"
                f"   Faces: {faces_count:,}\n"
                f"   Vertices: {vertices_count:,}\n"
                f"   {bounds_info}\n\n"
                f"🎮 Virtual Rotation:\n"
                f"   X: {self.rotation_x:.1f}°\n"
                f"   Y: {self.rotation_y:.1f}°\n"
                f"   Zoom: {self.zoom:.2f}x\n\n"
                "🖱️ Controls (simulation):\n"
                "   Left drag - rotate view\n"
                "   Mouse wheel - zoom\n\n"
                f"{help_message}"
            )
            
            painter.drawText(self.rect().adjusted(10, 10, -10, -10), QtCore.Qt.AlignLeft | QtCore.Qt.TextWordWrap, info_text)
        
    def mousePressEvent(self, event):
        if event.button() == QtCore.Qt.LeftButton:
            self.last_pos = event.position() if hasattr(event, 'position') else event.pos()
            
    def mouseMoveEvent(self, event):
        if self.last_pos and (event.buttons() & QtCore.Qt.LeftButton):
            pos = event.position() if hasattr(event, 'position') else event.pos()
            dx = pos.x() - self.last_pos.x()
            dy = pos.y() - self.last_pos.y()
            
            self.rotation_y += dx * 0.5
            self.rotation_x += dy * 0.5
            
            # Clamp rotation
            self.rotation_x = max(-90, min(90, self.rotation_x))
            self.rotation_y = self.rotation_y % 360
            
            self.last_pos = pos
            self.update()
            
    def mouseReleaseEvent(self, event):
        self.last_pos = None
        
    def wheelEvent(self, event):
        # Get wheel delta
        delta = event.angleDelta().y() / 120.0
        
        # Apply zoom factor
        zoom_factor = 1.1 if delta > 0 else 0.9
        self.zoom *= zoom_factor
        
        # Clamp zoom to reasonable limits
        self.zoom = max(0.1, min(5.0, self.zoom))
        
        # Update the display
        self.update()
        
        # Accept the event to prevent it from propagating
        event.accept()


class STLPreviewWindow(QtWidgets.QDialog):
    """STL Preview window with 3D navigation"""
    
    def __init__(self, parent=None):
        super().__init__(parent)

        # Set window title based on OpenGL availability
        if OPENGL_AVAILABLE:
            self.setWindowTitle('STL Preview - 3D View')
        else:
            self.setWindowTitle('STL Preview - Info View (OpenGL not available)')

        # Set application icon
        icon_path = get_resource_path('app_icon.png')
        if os.path.exists(icon_path):
            self.setWindowIcon(QtGui.QIcon(icon_path))

        self.setModal(False)
        self.resize(800, 600)

        layout = QtWidgets.QVBoxLayout(self)

        # OpenGL status warning
        if not OPENGL_AVAILABLE:
            if is_exe_build():
                warning_text = (
                    "⚠️ 3D Preview requires OpenGL\n\n"
                    "✅ STL Export works normally!\n"
                    "❌ No 3D preview\n\n"
                    "To enable 3D preview:\n"
                    "• Update graphics drivers\n"
                    "• Install Visual C++ Redistributable\n"
                    "• Check hardware OpenGL support"
                )
            else:
                warning_text = (
                    "⚠️ 3D Preview requires OpenGL\n\n"
                    "✅ STL Export works normally!\n"
                    "❌ No 3D preview\n\n"
                    "To enable 3D preview:\n"
                    "• pip install PyOpenGL PyOpenGL_accelerate\n"
                    "• Update graphics drivers\n"
                    "• See OPENGL_SETUP.md for details"
                )

            opengl_warning = QtWidgets.QLabel(warning_text)
            opengl_warning.setStyleSheet(
                "background-color: #444; color: #ffcc00; padding: 12px; "
                "border-radius: 6px; font-weight: bold; margin-bottom: 8px; "
                "font-family: 'Segoe UI', sans-serif; font-size: 11px;"
            )
            opengl_warning.setWordWrap(True)
            layout.addWidget(opengl_warning)

        # Info bar (no manual refresh button)
        info_layout = QtWidgets.QHBoxLayout()
        self.info_label = QtWidgets.QLabel("Ready (auto-refresh)")
        info_layout.addWidget(self.info_label)

        self.export_btn = QtWidgets.QPushButton("Export STL...")
        self.export_btn.clicked.connect(self.export_stl)
        info_layout.addWidget(self.export_btn)

        layout.addLayout(info_layout)

        # Choose preview widget based on OpenGL availability
        if OPENGL_AVAILABLE:
            self.preview_widget = STLPreviewWidget()
        else:
            # Fallback to text-based preview
            self.preview_widget = QtWidgets.QTextEdit()
            self.preview_widget.setReadOnly(True)

            # Create appropriate fallback text based on build type
            if is_exe_build():
                fallback_text = """🔧 OPENGL SETUP - 3D PREVIEW

✅ STL EXPORT ALWAYS WORKS!
❌ No 3D preview

🔧 Troubleshooting for EXE:
   1. Update graphics drivers
   2. Install Visual C++ Redistributable
   3. Check hardware OpenGL support
   4. Run as administrator if needed

🖥️ System Requirements:
   • Windows 10/11: ✅
   • OpenGL 2.0+: required
   • DirectX 11+: recommended

💡 Without OpenGL you can still:
   ✅ Export STL
   ✅ Add contours
   ✅ Calibrate scale
   ✅ Manage layers

📞 OpenGL libraries are built-in to this EXE"""
            else:
                fallback_text = """🔧 OPENGL SETUP - 3D PREVIEW

✅ STL EXPORT ALWAYS WORKS!
❌ No 3D preview

📋 Quick installation:
   pip install PyOpenGL PyOpenGL_accelerate

🔧 Troubleshooting:
   1. Update graphics drivers
   2. Install Visual C++ Redistributable
   3. Run as administrator
   4. See OPENGL_SETUP.md file

🖥️ Compatibility:
   • Windows 10/11: ✅
   • OpenGL 2.0+: required
   • DirectX 11+: recommended

💡 Without OpenGL you can still:
   ✅ Export STL
   ✅ Add contours
   ✅ Calibrate scale
   ✅ Manage layers

📞 More help in OPENGL_SETUP.md"""
            self.preview_widget.setPlainText(fallback_text)
            self.preview_widget.setStyleSheet(
                "background-color: #2b2b2b; color: #e0e0e0; "
                "font-family: 'Segoe UI', 'Consolas', monospace; "
                "font-size: 10px; padding: 10px; border-radius: 4px;"
            )

        layout.addWidget(self.preview_widget)

        # Controls: left drag = rotate, mouse wheel = zoom
        
    def set_contours(self, contours, pixels_per_mm=None, hidden_layers=None):
        """Generate STL mesh from contours"""
        # Optionally accept a viewport image passed via kwargs in contours tuple
        viewport_image = None
        if isinstance(contours, tuple) and len(contours) == 2:
            contours, viewport_image = contours

        if not contours or not pixels_per_mm:
            self.info_label.setText("No contours or calibration available")
            if not OPENGL_AVAILABLE and hasattr(self.preview_widget, 'setPlainText'):
                self.preview_widget.setPlainText("No contours available for STL generation.\n\nAdd contours to the image first.")
            return
            
        try:
            if trimesh:
                # Generate STL using trimesh
                mesh = self.generate_trimesh_stl(contours, pixels_per_mm, hidden_layers)
                
                if OPENGL_AVAILABLE and hasattr(self.preview_widget, 'set_mesh'):
                    self.preview_widget.set_mesh(mesh)
                    # If we have a viewport image and pixels_per_mm, set it as background plane for preview only
                    try:
                        if viewport_image is not None:
                            # viewport_image expected to be QImage or QPixmap
                            self.preview_widget.set_background_image(viewport_image, pixels_per_mm)
                        else:
                            # Try to fetch viewport snapshot from main window parent
                            main_window = self.parent()
                            if main_window and hasattr(main_window, 'viewport') and hasattr(main_window.viewport, 'get_viewport_snapshot'):
                                snap = main_window.viewport.get_viewport_snapshot()
                                if snap is not None:
                                    self.preview_widget.set_background_image(snap, pixels_per_mm)
                    except Exception:
                        pass
                elif not OPENGL_AVAILABLE and hasattr(self.preview_widget, 'setPlainText'):
                    # Update text preview with mesh info
                    mesh_info = f"STL Mesh Information:\n\n"
                    mesh_info += f"Layers: {len(contours)}\n"
                    mesh_info += f"Vertices: {len(mesh.vertices)}\n"
                    mesh_info += f"Faces: {len(mesh.faces)}\n"
                    mesh_info += f"Scale: {pixels_per_mm:.2f} pixels/mm\n\n"
                    mesh_info += "3D preview not available (OpenGL missing).\n"
                    mesh_info += "STL export is still functional.\n\n"
                    mesh_info += "Install PyOpenGL for 3D preview:\n"
                    mesh_info += "pip install PyOpenGL PyOpenGL_accelerate"
                    self.preview_widget.setPlainText(mesh_info)
                
                self.info_label.setText(f"STL generated: {len(contours)} layers, {len(mesh.faces)} faces")
            else:
                self.info_label.setText("trimesh not available - install with: pip install trimesh")
                if not OPENGL_AVAILABLE and hasattr(self.preview_widget, 'setPlainText'):
                    self.preview_widget.setPlainText("STL generation requires trimesh library.\n\nInstall with:\npip install trimesh")
        except Exception as e:
            self.info_label.setText(f"STL generation failed: {e}")
            if not OPENGL_AVAILABLE and hasattr(self.preview_widget, 'setPlainText'):
                self.preview_widget.setPlainText(f"STL generation failed:\n{e}\n\nCheck console for details.")
            
    def generate_trimesh_stl(self, contours, pixels_per_mm, hidden_layers=None):
        """Generate 3D mesh from contours using trimesh"""
        import numpy as np
        
        if hidden_layers is None:
            hidden_layers = set()
        
        all_vertices = []
        all_faces = []
        face_colors = []  # Store color info for each face 
        face_opacity = []  # Store opacity info for each face
        vertex_offset = 0
        
        layer_height = 0.2  # 0.2mm per layer for precise thin elements
        
        for layer_idx, contour in enumerate(contours):
            # Determine opacity based on layer visibility
            is_hidden = layer_idx in hidden_layers
            opacity = 0.1 if is_hidden else 0.9
            
            # Convert contour points to mm coordinates with Y-axis mirroring
            points_mm = []
            for pt in contour:
                x_mm = pt.x() / pixels_per_mm
                y_mm = -pt.y() / pixels_per_mm  # Mirror Y axis for STL export
                points_mm.append([x_mm, y_mm])
                
            if len(points_mm) < 3:
                continue
                
            # Create bottom and top vertices for this layer
            z_bottom = layer_idx * layer_height
            z_top = (layer_idx + 1) * layer_height
            
            layer_vertices = []
            # Bottom vertices
            for x, y in points_mm:
                layer_vertices.append([x, y, z_bottom])
            # Top vertices  
            for x, y in points_mm:
                layer_vertices.append([x, y, z_top])
                
            n_points = len(points_mm)
            
            # Side faces (connect bottom to top)
            for i in range(n_points):
                next_i = (i + 1) % n_points
                
                # Two triangles per side face
                # Triangle 1: bottom[i], bottom[next_i], top[i]
                face1 = [vertex_offset + i, vertex_offset + next_i, vertex_offset + n_points + i]
                # Triangle 2: bottom[next_i], top[next_i], top[i]  
                face2 = [vertex_offset + next_i, vertex_offset + n_points + next_i, vertex_offset + n_points + i]
                
                all_faces.extend([face1, face2])
                # Store layer index for each face for coloring
                face_colors.extend([layer_idx, layer_idx])
                # Store opacity for each face
                face_opacity.extend([opacity, opacity])
                
            # Top and bottom faces (triangulate polygon)
            try:
                # Simple fan triangulation for now
                for i in range(1, n_points - 1):
                    # Bottom face (clockwise)
                    bottom_face = [vertex_offset, vertex_offset + i + 1, vertex_offset + i]
                    # Top face (counter-clockwise)
                    top_face = [vertex_offset + n_points, vertex_offset + n_points + i, vertex_offset + n_points + i + 1]
                    all_faces.extend([bottom_face, top_face])
                    # Store layer index for each face for coloring
                    face_colors.extend([layer_idx, layer_idx])
                    # Store opacity for each face
                    face_opacity.extend([opacity, opacity])
            except Exception:
                pass
                
            all_vertices.extend(layer_vertices)
            vertex_offset += len(layer_vertices)
            
        if not all_vertices:
            raise ValueError("No valid geometry generated")
            
        # Create trimesh object
        mesh = trimesh.Trimesh(vertices=np.array(all_vertices), faces=np.array(all_faces))
        mesh.remove_degenerate_faces()
        mesh.remove_duplicate_faces()
        
        # Store face colors as mesh metadata for rendering
        mesh.metadata['face_colors'] = np.array(face_colors)
        mesh.metadata['face_opacity'] = np.array(face_opacity)
        
        return mesh
        
    def refresh_preview(self):
        """Refresh the STL preview from current contours"""
        try:
            main_window = self.parent()
            if hasattr(main_window, 'viewport') and hasattr(main_window, 'pixels_per_mm'):
                # Use effective contours (with rounded corners) for consistency
                contours = main_window.viewport.get_effective_contours()
                pixels_per_mm = main_window.pixels_per_mm
                hidden_layers = getattr(main_window, 'hidden_layers', set())
                self.set_contours(contours, pixels_per_mm, hidden_layers)
        except Exception as e:
            self.info_label.setText(f"Refresh failed: {e}")
            
    def export_stl(self):
        """Export STL file with improved error handling"""
        try:
            # Check if we have contours to export
            main_window = self.parent()
            if not main_window or not hasattr(main_window, 'viewport') or not main_window.viewport.contours:
                QtWidgets.QMessageBox.warning(self, "Export STL", "No contours to export")
                return
                
            if not hasattr(main_window, 'pixels_per_mm') or not main_window.pixels_per_mm:
                QtWidgets.QMessageBox.warning(self, "Export STL", "No scale calibration. Set Size first.")
                return
            
            # Get filename
            filename, _ = QtWidgets.QFileDialog.getSaveFileName(
                self, "Export STL", "model.stl", "STL Files (*.stl)")
            if not filename:
                return
                
            # Generate STL directly using trimesh without requiring OpenGL preview
            try:
                main_window = self.parent()
                # Get contours and other required parameters
                # Use effective contours (with rounded corners) for export
                contours = main_window.viewport.get_effective_contours()
                pixels_per_mm = main_window.pixels_per_mm
                hidden_layers = getattr(main_window, 'hidden_layers', set())
                
                mesh = main_window.generate_stl_for_export(contours, pixels_per_mm, hidden_layers)
                if mesh:
                    mesh.export(filename)
                    self.info_label.setText(f"STL exported to {filename}")
                    QtWidgets.QMessageBox.information(self, "Export STL", f"STL successfully exported to:\n{filename}")
                else:
                    QtWidgets.QMessageBox.warning(self, "Export STL", "Failed to generate mesh")
            except Exception as mesh_error:
                QtWidgets.QMessageBox.warning(self, "Export STL", 
                    f"STL generation failed: {mesh_error}\n\nTry:\n1. Check contour validity\n2. Ensure scale is set\n3. Install trimesh: pip install trimesh")
                
        except Exception as e:
            QtWidgets.QMessageBox.warning(self, "Export STL", f"Export failed: {e}")

def get_resource_path(relative_path):
    """Get absolute path to resource, works for dev and for PyInstaller"""
    try:
        # PyInstaller creates a temp folder and stores path in _MEIPASS
        base_path = sys._MEIPASS
    except Exception:
        base_path = os.path.abspath(".")
    return os.path.join(base_path, relative_path)

def is_exe_build():
    """Check if running as PyInstaller EXE"""
    return hasattr(sys, '_MEIPASS')

def main():
    app = QtWidgets.QApplication(sys.argv)
    app.setStyle('Fusion')
    
    # Set application icon globally
    icon_path = get_resource_path('app_icon.png')
    if os.path.exists(icon_path):
        app.setWindowIcon(QtGui.QIcon(icon_path))
    
    w = MainWindow()
    w.show()
    sys.exit(app.exec())


if __name__ == '__main__':
    main()
