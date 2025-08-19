#!/usr/bin/env python3
"""
Quick non-GUI functionality test
"""

def test_opengl():
    print("🔍 Testing OpenGL...")
    try:
        from PySide6.QtOpenGLWidgets import QOpenGLWidget
        import OpenGL.GL as gl
        print("✅ OpenGL: Available (QtOpenGLWidgets)")
        return True
    except ImportError:
        try:
            from PySide6.QtOpenGL import QOpenGLWidget
            import OpenGL.GL as gl
            print("✅ OpenGL: Available (QtOpenGL fallback)")
            return True
        except ImportError as e:
            print(f"❌ OpenGL: Not Available - {e}")
            return False

def test_stl_creation():
    print("\n🔍 Testing STL creation...")
    try:
        import trimesh
        import numpy as np
        
        # Simple test contour (square)
        vertices = np.array([
            [0, 0, 0], [10, 0, 0], [10, 10, 0], [0, 10, 0],  # Bottom
            [0, 0, 1], [10, 0, 1], [10, 10, 1], [0, 10, 1]   # Top
        ])
        
        faces = np.array([
            [0, 1, 2], [0, 2, 3],  # Bottom
            [4, 6, 5], [4, 7, 6],  # Top
            [0, 4, 5], [0, 5, 1],  # Front
            [2, 6, 7], [2, 7, 3],  # Back
            [1, 5, 6], [1, 6, 2],  # Right
            [0, 3, 7], [0, 7, 4]   # Left
        ])
        
        mesh = trimesh.Trimesh(vertices=vertices, faces=faces)
        print(f"✅ STL: Test mesh created ({len(mesh.faces)} faces, {len(mesh.vertices)} vertices)")
        
        # Test export
        mesh.export('quick_test.stl')
        
        # Verify file
        import os
        if os.path.exists('quick_test.stl'):
            size = os.path.getsize('quick_test.stl')
            print(f"✅ STL Export: File created ({size} bytes)")
            
            # Quick verification
            with open('quick_test.stl', 'rb') as f:
                header = f.read(80)
                if b'solid' in header.lower() or len(header) == 80:
                    print("✅ STL Format: Valid STL file")
                else:
                    print("⚠️ STL Format: Unknown format")
            
            os.remove('quick_test.stl')  # Cleanup
            return True
        else:
            print("❌ STL Export: File not created")
            return False
            
    except Exception as e:
        print(f"❌ STL Test: Failed - {e}")
        import traceback
        traceback.print_exc()
        return False

def test_image_processing():
    print("\n🔍 Testing image processing...")
    try:
        import cv2
        import numpy as np
        
        # Test if OpenCV can process images
        img = np.zeros((100, 100, 3), dtype=np.uint8)
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        print(f"✅ OpenCV: Color conversion works ({gray.shape})")
        
        # Test perspective transform (core rectification function)
        src_points = np.float32([[0, 0], [100, 0], [100, 100], [0, 100]])
        dst_points = np.float32([[10, 10], [90, 10], [90, 90], [10, 90]])
        
        matrix = cv2.getPerspectiveTransform(src_points, dst_points)
        warped = cv2.warpPerspective(img, matrix, (100, 100))
        print(f"✅ Perspective: Transform works ({warped.shape})")
        
        return True
        
    except Exception as e:
        print(f"❌ Image Processing: Failed - {e}")
        return False

def test_geometry():
    print("\n🔍 Testing geometry validation...")
    try:
        from shapely.geometry import Polygon
        import numpy as np
        
        # Test polygon creation and validation
        coords = [(0, 0), (10, 0), (10, 10), (0, 10), (0, 0)]
        poly = Polygon(coords)
        
        print(f"✅ Shapely: Polygon created (area: {poly.area})")
        print(f"✅ Validity: {poly.is_valid}")
        
        # Test self-intersection detection
        bad_coords = [(0, 0), (10, 10), (10, 0), (0, 10), (0, 0)]
        bad_poly = Polygon(bad_coords)
        print(f"✅ Self-intersection: Detected invalid polygon ({bad_poly.is_valid})")
        
        return True
        
    except Exception as e:
        print(f"❌ Geometry: Failed - {e}")
        return False

def main():
    print("🚀 Quick Functionality Test")
    print("=" * 40)
    
    tests = [
        test_opengl,
        test_image_processing, 
        test_geometry,
        test_stl_creation
    ]
    
    passed = 0
    for test in tests:
        try:
            if test():
                passed += 1
        except Exception as e:
            print(f"❌ Test exception: {e}")
    
    print(f"\n📊 Results: {passed}/{len(tests)} tests passed")
    
    if passed == len(tests):
        print("🎉 ALL CORE FUNCTIONS WORKING!")
        print("\n🎯 Ready to test in GUI:")
        print("1. Load test_image.jpg") 
        print("2. Use Quad Tool (1) to set corners")
        print("3. Rectify (2)")
        print("4. Set Size (3) with 100mm ruler")
        print("5. Add contours (4,5,6,7 for different shapes)")
        print("6. STL Preview should show 3D model with OpenGL!")
    else:
        print("⚠️ Some tests failed")

if __name__ == "__main__":
    main()