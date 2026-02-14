#!/usr/bin/env python3
"""
Quick test for STL preview with test cube
"""

import sys
import os
sys.path.insert(0, os.getcwd())

from PySide6 import QtWidgets, QtCore
from app import STLPreviewWidget, STLPreviewWindow

def test_stl_preview():
    """Test STL preview widget standalone"""
    app = QtWidgets.QApplication.instance()
    if app is None:
        app = QtWidgets.QApplication(sys.argv)
    
    # Create test window
    window = QtWidgets.QDialog()
    window.setWindowTitle("STL Preview Test - Should show colorful test cube")
    window.resize(600, 500)
    
    layout = QtWidgets.QVBoxLayout(window)
    
    # Add info label
    info = QtWidgets.QLabel("Testing STL Preview Widget - Should show a bright cyan test cube")
    info.setStyleSheet("background-color: #333; color: white; padding: 10px; font-weight: bold;")
    layout.addWidget(info)
    
    # Create STL preview widget
    preview = STLPreviewWidget()
    layout.addWidget(preview)
    
    # Add controls info
    controls = QtWidgets.QLabel("Controls: Left mouse drag = rotate, Mouse wheel = zoom")
    controls.setStyleSheet("color: #666; padding: 5px;")
    layout.addWidget(controls)
    
    # Force test cube display (no mesh = shows test cube)
    preview.mesh = None
    
    window.show()
    window.raise_()
    window.activateWindow()
    
    print("✅ STL Preview test window opened")
    print("Expected: Bright cyan test cube with lighting")
    print("Controls: Mouse drag to rotate, wheel to zoom")
    
    return window

if __name__ == "__main__":
    test_window = test_stl_preview()
    # Keep reference to prevent garbage collection
    test_window.exec_()