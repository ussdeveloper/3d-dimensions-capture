from PySide6 import QtWidgets
import sys
import math
import os

# Ensure parent folder is on sys.path so we can import app.py
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

# Import the ViewportWidget from app.py
from app import ViewportWidget


def run_tests():
    app = QtWidgets.QApplication(sys.argv)
    vw = ViewportWidget()

    # Helper to simulate shape finalization logic used in mouseReleaseEvent
    def would_add_shape(mode, start_pt, current_pt):
        vw.contour_mode = mode
        vw.shape_start_point = start_pt
        vw.shape_current_point = current_pt
        # generate
        if mode == 'circle':
            shape_points = vw.generate_circle_contour(start_pt, current_pt)
        elif mode == 'ellipse':
            shape_points = vw.generate_ellipse_contour(start_pt, current_pt)
        elif mode == 'rectangle':
            shape_points = vw.generate_rectangle_contour(start_pt, current_pt)
        else:
            return False

        if len(shape_points) < 3:
            return False

        add_shape = True
        if mode == 'circle':
            dx = current_pt.x() - start_pt.x()
            dy = current_pt.y() - start_pt.y()
            radius = math.hypot(dx, dy)
            if radius <= 0.0:
                add_shape = False
        if mode == 'ellipse':
            rx = abs(current_pt.x() - start_pt.x())
            ry = abs(current_pt.y() - start_pt.y())
            if rx <= 0.0 or ry <= 0.0:
                add_shape = False
        if mode == 'rectangle':
            w = abs(current_pt.x() - start_pt.x())
            h = abs(current_pt.y() - start_pt.y())
            if w <= 0.0 or h <= 0.0:
                add_shape = False
        return add_shape

    # Create test points (Qt QPointF)
    from PySide6.QtCore import QPointF

    zero = QPointF(100.0, 100.0)
    same = QPointF(100.0, 100.0)
    small = QPointF(101.0, 100.0)
    nonzero = QPointF(120.0, 140.0)

    tests = []
    tests.append(('circle zero', 'circle', zero, same, False))
    tests.append(('circle small', 'circle', zero, small, True))
    tests.append(('circle nonzero', 'circle', zero, nonzero, True))

    tests.append(('ellipse zero', 'ellipse', zero, same, False))
    tests.append(('ellipse small', 'ellipse', zero, small, True))

    tests.append(('rect zero', 'rectangle', zero, same, False))
    tests.append(('rect small', 'rectangle', zero, small, True))

    ok = True
    for name, mode, s, c, expected in tests:
        result = would_add_shape(mode, s, c)
        print(f"{name}: expected={expected} got={result}")
        if result != expected:
            ok = False

    if ok:
        print("✅ Shape size checks passed")
        return 0
    else:
        print("❌ Shape size checks failed")
        return 2


if __name__ == '__main__':
    sys.exit(run_tests())
