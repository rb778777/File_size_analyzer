"""F-Analyzer — Scanning Screen.

Full-screen overlay-style view showing scan progress with an animated
ProgressRing, elapsed timer, and cancel capability. Keeps the UI
responsive by running the scan in a background QThread.
"""
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QSizePolicy, QSpacerItem
)
from PyQt6.QtCore import pyqtSignal, Qt, QTimer
from PyQt6.QtGui import QFont, QCursor

from scanner.engine import ScanWorker
from ui.widgets.progress_ring import ProgressRing
from ui.theme import Colors, Fonts
from utils.history import save_scan


class ScanningScreen(QWidget):
    """Scanning/loading screen — displays real-time scan progress.
    
    Shows a large ProgressRing in the center, elapsed time counter,
    and a cancel button. Runs the scan worker in a background thread.
    
    Signals:
        scan_finished(object): Emitted when scan completes. Carries ScanResult.
        scan_cancelled(): Emitted if the user cancels the scan.
    """
    
    # --- Signals ---
    scan_finished = pyqtSignal(object)
    scan_cancelled = pyqtSignal()
    
    def __init__(self, parent=None):
        super().__init__(parent)
        
        # --- State ---
        self._worker = None          # ScanWorker thread reference
        self._use_gpu = False        # GPU mode flag (passed through to result)
        self._elapsed_seconds = 0    # Elapsed time counter
        self._is_scanning = False    # Whether a scan is active
        
        # --- Elapsed time timer ---
        self._timer = QTimer(self)
        self._timer.setInterval(1000)  # Fire every second
        self._timer.timeout.connect(self._on_timer_tick)
        
        self._setup_ui()
        self._apply_styles()
    
    # ── UI Construction ──────────────────────────────────────────────
    
    def _setup_ui(self):
        """Build the scanning screen layout."""
        layout = QVBoxLayout(self)
        layout.setContentsMargins(40, 40, 40, 40)
        layout.setSpacing(0)
        
        # Top spacer — pushes content to center
        layout.addStretch(3)
        
        # ── 1. Progress Ring (centered, 300x300) ────────────────────
        ring_layout = QHBoxLayout()
        ring_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        
        self._ring = ProgressRing(self)
        self._ring.setFixedSize(300, 300)
        ring_layout.addWidget(self._ring)
        
        layout.addLayout(ring_layout)
        layout.addSpacing(28)
        
        # ── 2. Scan Path Title ──────────────────────────────────────
        self._path_label = QLabel("Preparing scan...")
        self._path_label.setObjectName("pathLabel")
        self._path_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._path_label.setWordWrap(True)
        self._path_label.setMaximumWidth(600)
        
        # Center the path label horizontally
        path_container = QHBoxLayout()
        path_container.setAlignment(Qt.AlignmentFlag.AlignCenter)
        path_container.addWidget(self._path_label)
        layout.addLayout(path_container)
        layout.addSpacing(12)
        
        # ── 3. Elapsed Time Label ───────────────────────────────────
        self._elapsed_label = QLabel("Elapsed: 0s")
        self._elapsed_label.setObjectName("elapsedLabel")
        self._elapsed_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self._elapsed_label)
        
        layout.addSpacing(8)
        
        # ── 4. Current file label (what's being scanned) ───────────
        self._status_label = QLabel("")
        self._status_label.setObjectName("statusLabel")
        self._status_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._status_label.setWordWrap(True)
        self._status_label.setMaximumWidth(500)
        layout.addWidget(self._status_label)
        
        # Bottom spacer
        layout.addStretch(3)
        
        # ── 5. Cancel Button ────────────────────────────────────────
        cancel_layout = QHBoxLayout()
        cancel_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        
        self._cancel_btn = QPushButton("Cancel Scan")
        self._cancel_btn.setObjectName("cancelButton")
        self._cancel_btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self._cancel_btn.setFixedSize(180, 44)
        self._cancel_btn.clicked.connect(self._on_cancel)
        cancel_layout.addWidget(self._cancel_btn)
        
        layout.addLayout(cancel_layout)
        layout.addSpacing(30)
    
    # ── Styling ──────────────────────────────────────────────────────
    
    def _apply_styles(self):
        """Apply premium dark-themed styles."""
        self.setStyleSheet(f"""
            ScanningScreen {{
                background-color: {Colors.BG_PRIMARY};
            }}
            
            #pathLabel {{
                color: {Colors.GOLD_PRIMARY};
                font-size: 18px;
                font-weight: 600;
                font-family: 'Segoe UI', 'Inter', sans-serif;
            }}
            
            #elapsedLabel {{
                color: {Colors.TEXT_SECONDARY};
                font-size: 15px;
                font-weight: 400;
            }}
            
            #statusLabel {{
                color: {Colors.TEXT_MUTED};
                font-size: 12px;
                font-weight: 400;
            }}
            
            #cancelButton {{
                background-color: transparent;
                color: {Colors.ERROR};
                border: 1px solid {Colors.ERROR};
                border-radius: 8px;
                font-size: 14px;
                font-weight: 600;
                padding: 10px 28px;
            }}
            #cancelButton:hover {{
                background-color: {Colors.ERROR};
                color: {Colors.TEXT_PRIMARY};
            }}
            #cancelButton:pressed {{
                background-color: #CC3333;
            }}
        """)
    
    # ── Public API ───────────────────────────────────────────────────
    
    def start_scan(self, path: str, use_gpu: bool):
        """Start scanning the given directory.
        
        Creates a ScanWorker thread, connects progress/completion/error
        signals, and begins scanning. Starts the elapsed timer.
        
        Args:
            path: Absolute path to the directory to scan.
            use_gpu: Whether GPU acceleration is enabled (stored for later use).
        """
        self._use_gpu = use_gpu
        self._is_scanning = True
        self._elapsed_seconds = 0
        
        # Truncate long paths for display
        display_path = path
        if len(display_path) > 60:
            display_path = display_path[:20] + "..." + display_path[-37:]
        self._path_label.setText(f"Scanning: {display_path}")
        self._elapsed_label.setText("Elapsed: 0s")
        self._status_label.setText("Initializing scanner...")
        self._ring.reset()
        self._cancel_btn.setEnabled(True)
        
        # Create and configure the worker thread
        self._worker = ScanWorker(path, parent=self)
        self._worker.progress_updated.connect(self.on_progress)
        self._worker.scan_completed.connect(self.on_scan_complete)
        self._worker.scan_error.connect(self.on_scan_error)
        
        # Start the worker and the elapsed timer
        self._worker.start()
        self._timer.start()
    
    def reset(self):
        """Reset the screen to its initial state for a new scan.
        
        Stops the timer, cleans up the worker, and resets all UI elements.
        """
        self._is_scanning = False
        self._timer.stop()
        self._elapsed_seconds = 0
        
        # Clean up worker if it's still running
        if self._worker is not None:
            try:
                self._worker.progress_updated.disconnect(self.on_progress)
                self._worker.scan_completed.disconnect(self.on_scan_complete)
                self._worker.scan_error.disconnect(self.on_scan_error)
            except (TypeError, RuntimeError):
                pass  # Signals may already be disconnected
            
            if self._worker.isRunning():
                self._worker.terminate()
                self._worker.wait(2000)  # Wait up to 2s for graceful exit
            self._worker = None
        
        # Reset UI elements
        self._ring.reset()
        self._path_label.setText("Preparing scan...")
        self._elapsed_label.setText("Elapsed: 0s")
        self._status_label.setText("")
        self._cancel_btn.setEnabled(True)
    
    # ── Signal Slots ─────────────────────────────────────────────────
    
    def on_progress(self, percentage: int, current_path: str):
        """Handle progress updates from the ScanWorker.
        
        Args:
            percentage: Scan progress (0-100).
            current_path: Path of the file/folder currently being processed.
        """
        self._ring.set_progress(percentage)
        
        # Truncate long paths for the status text
        display = current_path
        if len(display) > 70:
            display = "..." + display[-67:]
        self._ring.set_status_text(display)
        self._status_label.setText(display)
    
    def on_scan_complete(self, result):
        """Handle successful scan completion.
        
        Saves the result to history and emits scan_finished.
        
        Args:
            result: The completed ScanResult object.
        """
        self._is_scanning = False
        self._timer.stop()
        self._cancel_btn.setEnabled(False)
        
        # Persist the scan result to history
        try:
            save_scan(result)
        except Exception as e:
            print(f"[F-Analyzer] Warning: Could not save scan: {e}")
        
        # Final UI update
        self._ring.set_progress(100)
        self._ring.set_status_text("Complete!")
        self._path_label.setText("Scan complete!")
        
        # Emit the result
        self.scan_finished.emit(result)
    
    def on_scan_error(self, error_msg: str):
        """Handle scan error — display error state.
        
        Args:
            error_msg: Human-readable error message from the worker.
        """
        self._is_scanning = False
        self._timer.stop()
        
        # Show error state
        self._ring.set_progress(0)
        self._ring.set_status_text("Error!")
        self._path_label.setText(f"Error: {error_msg}")
        self._path_label.setStyleSheet(f"color: {Colors.ERROR}; font-size: 16px;")
        self._status_label.setText("Scan failed. Click Cancel to go back.")
        self._cancel_btn.setText("Go Back")
    
    # ── Private Slots ────────────────────────────────────────────────
    
    def _on_timer_tick(self):
        """Update the elapsed time display every second."""
        self._elapsed_seconds += 1
        
        # Format elapsed time nicely
        minutes, seconds = divmod(self._elapsed_seconds, 60)
        if minutes > 0:
            self._elapsed_label.setText(f"Elapsed: {minutes}m {seconds}s")
        else:
            self._elapsed_label.setText(f"Elapsed: {seconds}s")
    
    def _on_cancel(self):
        """Handle cancel button click — terminate the scan and go back."""
        self._is_scanning = False
        self._timer.stop()
        
        # Terminate the worker thread
        if self._worker is not None and self._worker.isRunning():
            self._worker.terminate()
            self._worker.wait(2000)
        
        self.scan_cancelled.emit()
