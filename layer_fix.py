from PySide6 import QtWidgets, QtCore

# Fixed LayerItemWidget class
class LayerItemWidget(QtWidgets.QWidget):
    """Custom widget for each layer with hide/delete buttons"""
    
    def __init__(self, layer_name, layer_index, parent=None, layer_type='contour'):
        super().__init__(parent)
        self.layer_index = layer_index
        self.layer_type = layer_type  # 'contour' or 'ruler'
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
        
        # Layer name
        self.name_label = QtWidgets.QLabel(layer_name)
        self.name_label.setStyleSheet("QLabel { background: transparent; color: black; }")  # Default black text
        
        # Delete button
        self.delete_btn = QtWidgets.QPushButton("🗑")
        self.delete_btn.setFixedSize(20, 20)
        self.delete_btn.setToolTip("Delete layer")
        self.delete_btn.clicked.connect(self.delete_layer)
        
        layout.addWidget(self.hide_btn)
        layout.addWidget(self.name_label, 1)  # Stretch
        layout.addWidget(self.delete_btn)
        
        self.setStyleSheet("LayerItemWidget { background: white; border: 1px solid #ccc; } LayerItemWidget:hover { background: #f0f0f0; }")
        
    def toggle_visibility(self):
        self.is_hidden = not self.is_hidden
        if self.is_hidden:
            self.hide_btn.setText("○")  # Open circle (hidden)
            self.hide_btn.setStyleSheet("QPushButton { background-color: #f44336; color: white; border: none; border-radius: 3px; font-size: 12px; } QPushButton:hover { background-color: #da190b; }")
            self.name_label.setStyleSheet("QLabel { background: transparent; color: #888; }")  # Gray text for hidden
            self.setStyleSheet("LayerItemWidget { background: #f5f5f5; border: 1px solid #ccc; }")
        else:
            self.hide_btn.setText("●")  # Filled circle (visible)
            self.hide_btn.setStyleSheet("QPushButton { background-color: #4CAF50; color: white; border: none; border-radius: 3px; font-size: 12px; } QPushButton:hover { background-color: #45a049; }")
            self.name_label.setStyleSheet("QLabel { background: transparent; color: black; }")  # Black text for visible
            self.setStyleSheet("LayerItemWidget { background: white; border: 1px solid #ccc; } LayerItemWidget:hover { background: #f0f0f0; }")
            
        # Notify parent
        main_window = self.window()
        if hasattr(main_window, 'layer_visibility_changed'):
            main_window.layer_visibility_changed(self.layer_index, self.is_hidden)
            
    def delete_layer(self):
        # Notify parent
        main_window = self.window()
        if hasattr(main_window, 'delete_layer_by_index'):
            main_window.delete_layer_by_index(self.layer_index)