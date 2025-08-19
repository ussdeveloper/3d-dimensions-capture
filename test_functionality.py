#!/usr/bin/env python3
"""
Automated functionality test for 3D Dimensions Capture application
Tests core features and OpenGL integration
"""

import sys
import os
import numpy as np
import cv2
from PySide6 import QtWidgets, QtCore, QtGui
from pathlib import Path

def test_opengl_availability():
    """Test if OpenGL is properly available"""
    print("🔍 Testing OpenGL availability...")
    try:
        from PySide6.QtOpenGLWidgets import QOpenGLWidget
        from OpenGL.GL import *
        print("✅ OpenGL: Available (QtOpenGLWidgets)")
        return True
    except ImportError:
        try:
            from PySide6.QtOpenGL import QOpenGLWidget
            from OpenGL.GL import *
            print("✅ OpenGL: Available (QtOpenGL fallback)")
            return True
        except ImportError as e:
            print(f"❌ OpenGL: Not Available - {e}")
            return False

def test_dependencies():
    """Test all required dependencies"""
    print("\n🔍 Testing dependencies...")
    
    deps = {
        'PySide6': 'PySide6',
        'OpenCV': 'cv2', 
        'NumPy': 'numpy',
        'Shapely': 'shapely',
        'trimesh': 'trimesh'
    }
    
    results = {}
    for name, module in deps.items():
        try:
            __import__(module)
            print(f"✅ {name}: Available")
            results[name] = True
        except ImportError as e:
            print(f"❌ {name}: Missing - {e}")
            results[name] = False
    
    return results

def test_app_import():
    """Test if main application can be imported"""
    print("\n🔍 Testing app.py import...")
    try:
        # Add current directory to path
        sys.path.insert(0, os.getcwd())
        import app
        print("✅ app.py: Successfully imported")
        return True, app
    except Exception as e:
        print(f"❌ app.py: Import failed - {e}")
        return False, None

def test_image_creation():
    """Test if test image exists and is valid"""
    print("\n🔍 Testing test image...")
    
    if os.path.exists('test_image.jpg'):
        try:
            img = cv2.imread('test_image.jpg')
            if img is not None:
                h, w = img.shape[:2]
                print(f"✅ test_image.jpg: Valid ({w}x{h})")
                return True
            else:
                print("❌ test_image.jpg: Invalid file")
                return False
        except Exception as e:
            print(f"❌ test_image.jpg: Read error - {e}")
            return False
    else:
        print("❌ test_image.jpg: File not found")
        return False

def run_gui_test():
    """Run basic GUI test"""
    print("\n🔍 Testing GUI initialization...")
    
    try:
        app_qt = QtWidgets.QApplication.instance()
        if app_qt is None:
            app_qt = QtWidgets.QApplication(sys.argv)
        
        # Test basic widget creation
        from app import MainWindow
        window = MainWindow()
        print("✅ MainWindow: Created successfully")
        
        # Test viewport
        if hasattr(window, 'viewport'):
            print("✅ Viewport: Available")
        else:
            print("❌ Viewport: Missing")
            
        # Test layers panel
        if hasattr(window, 'layers_panel'):
            print("✅ Layers Panel: Available") 
        else:
            print("❌ Layers Panel: Missing")
            
        return True
        
    except Exception as e:
        print(f"❌ GUI Test: Failed - {e}")
        return False

def test_stl_generation():
    """Test STL generation capabilities"""
    print("\n🔍 Testing STL generation...")
    
    try:
        import trimesh
        import numpy as np
        
        # Create simple test mesh
        vertices = np.array([
            [0, 0, 0], [1, 0, 0], [0.5, 1, 0],  # Bottom triangle
            [0, 0, 1], [1, 0, 1], [0.5, 1, 1]   # Top triangle
        ])
        
        faces = np.array([
            [0, 1, 2], [3, 5, 4],  # Top/bottom
            [0, 3, 4], [0, 4, 1],  # Sides
            [1, 4, 5], [1, 5, 2],
            [2, 5, 3], [2, 3, 0]
        ])
        
        mesh = trimesh.Trimesh(vertices=vertices, faces=faces)
        print(f"✅ STL Generation: Test mesh created ({len(mesh.faces)} faces)")
        
        # Test export
        mesh.export('test_output.stl')
        if os.path.exists('test_output.stl'):
            print("✅ STL Export: File created successfully")
            os.remove('test_output.stl')  # Cleanup
            return True
        else:
            print("❌ STL Export: File not created")
            return False
            
    except Exception as e:
        print(f"❌ STL Generation: Failed - {e}")
        return False

def main():
    """Run comprehensive functionality test"""
    print("🚀 3D Dimensions Capture - Functionality Test")
    print("=" * 50)
    
    tests = [
        ("OpenGL", test_opengl_availability),
        ("Dependencies", test_dependencies), 
        ("App Import", test_app_import),
        ("Test Image", test_image_creation),
        ("STL Generation", test_stl_generation),
    ]
    
    results = {}
    for test_name, test_func in tests:
        try:
            result = test_func()
            results[test_name] = result
        except Exception as e:
            print(f"❌ {test_name}: Exception - {e}")
            results[test_name] = False
    
    print("\n" + "=" * 50)
    print("📊 TEST SUMMARY")
    print("=" * 50)
    
    passed = 0
    total = len(results)
    
    for test_name, result in results.items():
        if isinstance(result, dict):
            # Handle dependency results
            sub_passed = sum(result.values())
            sub_total = len(result)
            status = "✅ PASS" if sub_passed == sub_total else f"⚠️ PARTIAL ({sub_passed}/{sub_total})"
            print(f"{test_name:15}: {status}")
            if sub_passed == sub_total:
                passed += 1
        elif isinstance(result, tuple):
            # Handle app import results
            status = "✅ PASS" if result[0] else "❌ FAIL"
            print(f"{test_name:15}: {status}")
            if result[0]:
                passed += 1
        else:
            status = "✅ PASS" if result else "❌ FAIL"
            print(f"{test_name:15}: {status}")
            if result:
                passed += 1
    
    print(f"\nOverall: {passed}/{total} tests passed")
    
    if passed == total:
        print("🎉 ALL TESTS PASSED - Application ready for use!")
    else:
        print("⚠️ Some tests failed - Check individual results above")
    
    return passed == total

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)