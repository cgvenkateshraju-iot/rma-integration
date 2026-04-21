# workflow_view.py
from PyQt6.QtWidgets import QWidget, QLabel, QVBoxLayout
from PyQt6.QtGui import QPixmap
from PyQt6.QtCore import Qt
import os

# Path to static/assets/icons
ASSETS_DIR = os.path.join(os.path.dirname(__file__), "static", "assets", "icons")

class WorkflowView(QWidget):
    def __init__(self):
        super().__init__()

        # Layout
        layout = QVBoxLayout(self)

        # Image label
        self.image_label = QLabel()
        self.image_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.image_label.setStyleSheet("background-color: #1e1e1e;")  # dark background
        layout.addWidget(self.image_label)

        # Load workflow image
        image_path = os.path.join(ASSETS_DIR, "w2.jpg")
        self.pixmap = QPixmap(image_path)

        if self.pixmap.isNull():
            self.image_label.setText("⚠️ Workflow image not found")
        else:
            self._update_scaled_pixmap()

        self.setLayout(layout)

    def resizeEvent(self, event):
        """Rescale the workflow image when the widget is resized."""
        self._update_scaled_pixmap()
        super().resizeEvent(event)

    def _update_scaled_pixmap(self):
        if not self.pixmap.isNull() and self.width() > 0 and self.height() > 0:
            scaled = self.pixmap.scaled(
                int(self.width() * 0.9),   # ✅ cast to int
                int(self.height() * 0.9),  # ✅ cast to int
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation
            )
            self.image_label.setPixmap(scaled)

    # Placeholders for compatibility with pyqt_docker_admin.py
    def mark_app_started(self): 
        pass

    def update_workflow(self, calix_count: int): 
        pass
