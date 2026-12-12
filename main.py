"""F-Analyzer — File Size Analyzer
Entry point: handles privilege elevation and launches the GUI.
"""
import sys
import os

# Ensure the project root is on the Python path so all imports resolve correctly
project_root = os.path.dirname(os.path.abspath(__file__))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from utils.privileges import is_admin, elevate


def main():
    """Application entry point.
    
    Steps:
        1. Check for admin privileges and attempt elevation
        2. Initialize the Qt application
        3. Apply the Gold & Black theme
        4. Create and show the main window
    """
    # --- Step 1: Check for admin privileges ---
    # Admin privileges allow scanning protected system directories
    if not is_admin():
        print("[F-Analyzer] Requesting administrative privileges...")
        try:
            elevate()  # Re-launches the app with admin rights and exits this process
        except Exception as e:
            print(f"[F-Analyzer] Could not elevate: {e}")
            print("[F-Analyzer] Continuing without admin privileges...")
    
    # --- Step 2: Launch the Qt application ---
    from PyQt6.QtWidgets import QApplication
    from PyQt6.QtCore import Qt
    from ui.theme import apply_theme
    from ui.app_window import AppWindow
    
    app = QApplication(sys.argv)
    app.setApplicationName("F-Analyzer")
    app.setApplicationVersion("1.0.0")
    
    # --- Step 3: Apply the Gold & Black theme ---
    apply_theme(app)
    
    # --- Step 4: Create and show the main window ---
    window = AppWindow()
    window.show()
    
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
