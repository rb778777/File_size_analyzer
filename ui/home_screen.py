"""F-Analyzer — Home Screen.

The landing screen where users select a directory to scan,
configure processing mode (CPU/GPU), enter paths manually,
or load previous scan results from history.
"""
import os
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QLineEdit, QFileDialog, QDialog, QScrollArea, QFrame,
    QSizePolicy, QSpacerItem, QMessageBox
)
from PyQt6.QtCore import pyqtSignal, Qt, QSize
from PyQt6.QtGui import QFont, QCursor

from scanner.sorter import detect_cuda
from ui.widgets.toggle_switch import ToggleSwitch
from ui.theme import Colors, Fonts
from utils.formatting import format_size
from utils.history import load_history, load_scan, delete_scan


class HomeScreen(QWidget):
    """Home menu screen — entry point of the application.
    
    Provides:
        - Directory selection via file dialog or manual path input
        - CPU/GPU processing mode toggle
        - Access to previous scan history
    
    Signals:
        scan_requested(str, bool): Emitted when user initiates a scan.
            Args: (directory_path, use_gpu)
        scan_loaded(object): Emitted when user loads a previous scan result.
            Args: (ScanResult)
    """
    
    # --- Signals ---
    scan_requested = pyqtSignal(str, bool)
    scan_loaded = pyqtSignal(object)
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self._cuda_available = False
        self._setup_ui()
        self._apply_styles()
    
    # ── UI Construction ──────────────────────────────────────────────
    
    def _setup_ui(self):
        """Build the complete home screen layout."""
        # Root layout — centered vertically with generous margins
        root_layout = QVBoxLayout(self)
        root_layout.setContentsMargins(60, 40, 60, 40)
        root_layout.setSpacing(0)
        
        # Top spacer — pushes content to vertical center
        root_layout.addStretch(3)
        
        # ── 1. Title Section ────────────────────────────────────────
        title_label = QLabel("F-Analyzer")
        title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title_label.setObjectName("titleLabel")
        root_layout.addWidget(title_label)
        
        # Subtitle
        subtitle_label = QLabel("File Size Analyzer")
        subtitle_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        subtitle_label.setObjectName("subtitleLabel")
        root_layout.addWidget(subtitle_label)
        
        root_layout.addSpacing(40)
        
        # ── 2. Processing Mode Section ──────────────────────────────
        mode_container = QHBoxLayout()
        mode_container.setAlignment(Qt.AlignmentFlag.AlignCenter)
        mode_container.setSpacing(16)
        
        mode_label = QLabel("Processing Mode:")
        mode_label.setObjectName("modeLabelText")
        mode_container.addWidget(mode_label)
        
        # GPU/CPU toggle switch
        self._gpu_toggle = ToggleSwitch("CPU", "GPU (CUDA)", self)
        mode_container.addWidget(self._gpu_toggle)
        
        # Check CUDA availability
        self._cuda_available = detect_cuda()
        
        # CUDA availability note
        self._cuda_note = QLabel("")
        self._cuda_note.setObjectName("cudaNote")
        if not self._cuda_available:
            self._cuda_note.setText("(CUDA not available)")
            self._gpu_toggle.set_checked(False)
            self._gpu_toggle.setEnabled(False)
        else:
            self._cuda_note.setText("(CUDA detected ✓)")
            self._cuda_note.setStyleSheet(f"color: {Colors.SUCCESS}; font-size: 12px;")
        mode_container.addWidget(self._cuda_note)
        
        root_layout.addLayout(mode_container)
        
        root_layout.addSpacing(36)
        
        # ── 3. Primary Scan Button ──────────────────────────────────
        # Centered container for the primary button
        primary_btn_layout = QHBoxLayout()
        primary_btn_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        
        self._select_btn = QPushButton("📂  Select Directory to Scan")
        self._select_btn.setObjectName("primaryButton")
        self._select_btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self._select_btn.setFixedSize(380, 56)
        self._select_btn.clicked.connect(self._on_select_directory)
        primary_btn_layout.addWidget(self._select_btn)
        
        root_layout.addLayout(primary_btn_layout)
        
        root_layout.addSpacing(24)
        
        # ── 4. Manual Path Entry ────────────────────────────────────
        # Divider with "or" text
        divider_layout = QHBoxLayout()
        divider_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        divider_left = QFrame()
        divider_left.setFrameShape(QFrame.Shape.HLine)
        divider_left.setFixedWidth(120)
        divider_left.setObjectName("dividerLine")
        divider_layout.addWidget(divider_left)
        
        or_label = QLabel("  or  ")
        or_label.setObjectName("orLabel")
        divider_layout.addWidget(or_label)
        
        divider_right = QFrame()
        divider_right.setFrameShape(QFrame.Shape.HLine)
        divider_right.setFixedWidth(120)
        divider_right.setObjectName("dividerLine")
        divider_layout.addWidget(divider_right)
        
        root_layout.addLayout(divider_layout)
        root_layout.addSpacing(20)
        
        # Path input row
        path_layout = QHBoxLayout()
        path_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        path_layout.setSpacing(12)
        
        self._path_input = QLineEdit()
        self._path_input.setPlaceholderText("Or paste a directory path...")
        self._path_input.setObjectName("pathInput")
        self._path_input.setFixedSize(340, 44)
        self._path_input.returnPressed.connect(self._on_manual_scan)
        path_layout.addWidget(self._path_input)
        
        self._scan_btn = QPushButton("Scan")
        self._scan_btn.setObjectName("scanButton")
        self._scan_btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self._scan_btn.setFixedSize(90, 44)
        self._scan_btn.clicked.connect(self._on_manual_scan)
        path_layout.addWidget(self._scan_btn)
        
        root_layout.addLayout(path_layout)
        
        root_layout.addSpacing(36)
        
        # ── 5. Previous Scans Button ────────────────────────────────
        history_btn_layout = QHBoxLayout()
        history_btn_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        
        self._history_btn = QPushButton("📋  Previous Scans")
        self._history_btn.setObjectName("historyButton")
        self._history_btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self._history_btn.setFixedSize(260, 44)
        self._history_btn.clicked.connect(self._on_show_history)
        history_btn_layout.addWidget(self._history_btn)
        
        root_layout.addLayout(history_btn_layout)
        
        # Bottom spacer
        root_layout.addStretch(4)
        
        # ── 6. Version Label ────────────────────────────────────────
        version_label = QLabel("v1.0")
        version_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        version_label.setObjectName("versionLabel")
        root_layout.addWidget(version_label)
        root_layout.addSpacing(12)
    
    # ── Styling ──────────────────────────────────────────────────────
    
    def _apply_styles(self):
        """Apply premium Gold & Black QSS styles to the home screen."""
        self.setStyleSheet(f"""
            /* ── Background ── */
            HomeScreen {{
                background-color: {Colors.BG_PRIMARY};
            }}
            
            /* ── Title ── */
            #titleLabel {{
                color: {Colors.GOLD_PRIMARY};
                font-size: 42px;
                font-weight: bold;
                font-family: 'Segoe UI', 'Inter', sans-serif;
                padding: 0;
                margin: 0;
            }}
            
            /* ── Subtitle ── */
            #subtitleLabel {{
                color: {Colors.TEXT_SECONDARY};
                font-size: 16px;
                font-weight: 400;
                padding-top: 4px;
            }}
            
            /* ── Processing Mode Label ── */
            #modeLabelText {{
                color: {Colors.TEXT_PRIMARY};
                font-size: 14px;
                font-weight: 500;
            }}
            
            /* ── CUDA Note ── */
            #cudaNote {{
                color: {Colors.TEXT_MUTED};
                font-size: 12px;
                font-style: italic;
            }}
            
            /* ── Primary Button — large gold CTA ── */
            #primaryButton {{
                background-color: {Colors.GOLD_PRIMARY};
                color: {Colors.BG_PRIMARY};
                font-size: 16px;
                font-weight: bold;
                border: none;
                border-radius: 12px;
                padding: 14px 32px;
            }}
            #primaryButton:hover {{
                background-color: {Colors.GOLD_LIGHT};
                box-shadow: 0 0 20px {Colors.GOLD_GLOW};
            }}
            #primaryButton:pressed {{
                background-color: {Colors.GOLD_DARK};
            }}
            
            /* ── Divider ── */
            #dividerLine {{
                color: {Colors.BORDER_LIGHT};
                background-color: {Colors.BORDER_LIGHT};
                max-height: 1px;
            }}
            #orLabel {{
                color: {Colors.TEXT_MUTED};
                font-size: 13px;
            }}
            
            /* ── Path Input ── */
            #pathInput {{
                background-color: {Colors.BG_INPUT};
                color: {Colors.TEXT_PRIMARY};
                border: 1px solid {Colors.BORDER};
                border-radius: 8px;
                padding: 8px 16px;
                font-size: 14px;
                selection-background-color: {Colors.GOLD_DARK};
            }}
            #pathInput:focus {{
                border-color: {Colors.GOLD_SECONDARY};
            }}
            #pathInput::placeholder {{
                color: {Colors.TEXT_MUTED};
            }}
            
            /* ── Scan Button ── */
            #scanButton {{
                background-color: {Colors.BG_CARD};
                color: {Colors.GOLD_PRIMARY};
                border: 1px solid {Colors.BORDER_GOLD};
                border-radius: 8px;
                font-size: 14px;
                font-weight: 600;
                padding: 8px 16px;
            }}
            #scanButton:hover {{
                background-color: {Colors.BG_HOVER};
                border-color: {Colors.GOLD_PRIMARY};
            }}
            #scanButton:pressed {{
                background-color: {Colors.GOLD_DARK};
                color: {Colors.BG_PRIMARY};
            }}
            
            /* ── History Button ── */
            #historyButton {{
                background-color: transparent;
                color: {Colors.TEXT_SECONDARY};
                border: 1px solid {Colors.BORDER};
                border-radius: 8px;
                font-size: 14px;
                padding: 10px 24px;
            }}
            #historyButton:hover {{
                background-color: {Colors.BG_CARD};
                color: {Colors.GOLD_PRIMARY};
                border-color: {Colors.BORDER_GOLD};
            }}
            #historyButton:pressed {{
                background-color: {Colors.BG_HOVER};
            }}
            
            /* ── Version Label ── */
            #versionLabel {{
                color: {Colors.TEXT_MUTED};
                font-size: 12px;
            }}
        """)
    
    # ── Slot Handlers ────────────────────────────────────────────────
    
    def _on_select_directory(self):
        """Open native directory picker and emit scan_requested on selection."""
        path = QFileDialog.getExistingDirectory(
            self,
            "Select Directory to Scan",
            "",
            QFileDialog.Option.ShowDirsOnly
        )
        if path:
            use_gpu = self._gpu_toggle.is_checked() if self._cuda_available else False
            self.scan_requested.emit(path, use_gpu)
    
    def _on_manual_scan(self):
        """Validate the manually-entered path and emit scan_requested."""
        path = self._path_input.text().strip()
        if not path:
            return
        
        if not os.path.isdir(path):
            QMessageBox.warning(
                self,
                "Invalid Path",
                f"The path does not exist or is not a directory:\n{path}",
                QMessageBox.StandardButton.Ok
            )
            return
        
        use_gpu = self._gpu_toggle.is_checked() if self._cuda_available else False
        self.scan_requested.emit(path, use_gpu)
    
    def _on_show_history(self):
        """Open the Previous Scans dialog showing scan history."""
        dialog = _PreviousScansDialog(self)
        dialog.scan_selected.connect(self._on_history_scan_loaded)
        dialog.exec()
    
    def _on_history_scan_loaded(self, result):
        """Handle a scan loaded from history."""
        self.scan_loaded.emit(result)


# ═════════════════════════════════════════════════════════════════════
#  Previous Scans Dialog — overlay for loading/deleting past scans
# ═════════════════════════════════════════════════════════════════════

class _PreviousScansDialog(QDialog):
    """Modal dialog displaying scan history with Load/Delete actions.
    
    Signals:
        scan_selected(object): Emitted when user loads a scan. Carries ScanResult.
    """
    
    scan_selected = pyqtSignal(object)
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Previous Scans")
        self.setMinimumSize(700, 500)
        self.resize(750, 550)
        self.setModal(True)
        self._setup_ui()
        self._apply_styles()
        self._load_entries()
    
    def _setup_ui(self):
        """Build the dialog layout."""
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(16)
        
        # Dialog title
        title = QLabel("📋  Previous Scans")
        title.setObjectName("dialogTitle")
        layout.addWidget(title)
        
        # Description
        desc = QLabel("Load a previous scan result or delete old entries.")
        desc.setObjectName("dialogDesc")
        layout.addWidget(desc)
        
        # Scroll area for scan entries
        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(True)
        self._scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._scroll.setObjectName("historyScroll")
        
        self._scroll_content = QWidget()
        self._scroll_layout = QVBoxLayout(self._scroll_content)
        self._scroll_layout.setContentsMargins(0, 0, 0, 0)
        self._scroll_layout.setSpacing(8)
        self._scroll_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        
        self._scroll.setWidget(self._scroll_content)
        layout.addWidget(self._scroll, 1)
        
        # Empty state label (hidden by default)
        self._empty_label = QLabel("No previous scans found.")
        self._empty_label.setObjectName("emptyLabel")
        self._empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._empty_label.setVisible(False)
        layout.addWidget(self._empty_label)
        
        # Close button
        close_btn = QPushButton("Close")
        close_btn.setObjectName("closeButton")
        close_btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        close_btn.setFixedWidth(120)
        close_btn.clicked.connect(self.close)
        
        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        btn_layout.addWidget(close_btn)
        layout.addLayout(btn_layout)
    
    def _apply_styles(self):
        """Apply dark-themed styles to the dialog."""
        self.setStyleSheet(f"""
            _PreviousScansDialog {{
                background-color: {Colors.BG_PRIMARY};
            }}
            
            #dialogTitle {{
                color: {Colors.GOLD_PRIMARY};
                font-size: 22px;
                font-weight: bold;
            }}
            
            #dialogDesc {{
                color: {Colors.TEXT_SECONDARY};
                font-size: 13px;
                padding-bottom: 8px;
            }}
            
            #historyScroll {{
                background-color: {Colors.BG_SECONDARY};
                border: 1px solid {Colors.BORDER};
                border-radius: 8px;
            }}
            
            /* Scrollbar styling */
            QScrollBar:vertical {{
                background: {Colors.BG_SECONDARY};
                width: 8px;
                border-radius: 4px;
            }}
            QScrollBar::handle:vertical {{
                background: {Colors.BORDER_LIGHT};
                min-height: 30px;
                border-radius: 4px;
            }}
            QScrollBar::handle:vertical:hover {{
                background: {Colors.TEXT_MUTED};
            }}
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
                height: 0;
            }}
            
            #emptyLabel {{
                color: {Colors.TEXT_MUTED};
                font-size: 14px;
                padding: 40px;
            }}
            
            #closeButton {{
                background-color: {Colors.BG_CARD};
                color: {Colors.TEXT_PRIMARY};
                border: 1px solid {Colors.BORDER};
                border-radius: 8px;
                padding: 8px 20px;
                font-size: 13px;
            }}
            #closeButton:hover {{
                background-color: {Colors.BG_HOVER};
                border-color: {Colors.BORDER_LIGHT};
            }}
            
            /* Scan entry cards */
            #scanEntryCard {{
                background-color: {Colors.BG_CARD};
                border: 1px solid {Colors.BORDER};
                border-radius: 8px;
                padding: 16px;
            }}
            #scanEntryCard:hover {{
                border-color: {Colors.BORDER_GOLD};
                background-color: {Colors.BG_HOVER};
            }}
            
            #scanPath {{
                color: {Colors.TEXT_PRIMARY};
                font-size: 14px;
                font-weight: 600;
            }}
            
            #scanMeta {{
                color: {Colors.TEXT_SECONDARY};
                font-size: 12px;
            }}
            
            #scanSize {{
                color: {Colors.GOLD_PRIMARY};
                font-size: 13px;
                font-weight: 600;
            }}
            
            #loadButton {{
                background-color: {Colors.GOLD_DARK};
                color: {Colors.TEXT_PRIMARY};
                border: none;
                border-radius: 6px;
                padding: 6px 18px;
                font-size: 12px;
                font-weight: 600;
            }}
            #loadButton:hover {{
                background-color: {Colors.GOLD_PRIMARY};
                color: {Colors.BG_PRIMARY};
            }}
            
            #deleteButton {{
                background-color: transparent;
                color: {Colors.ERROR};
                border: 1px solid {Colors.ERROR};
                border-radius: 6px;
                padding: 6px 14px;
                font-size: 12px;
            }}
            #deleteButton:hover {{
                background-color: {Colors.ERROR};
                color: {Colors.TEXT_PRIMARY};
            }}
        """)
    
    def _load_entries(self):
        """Load scan history and populate the scroll area."""
        # Clear existing entries
        while self._scroll_layout.count():
            item = self._scroll_layout.takeAt(0)
            widget = item.widget()
            if widget:
                widget.deleteLater()
        
        history = load_history()
        
        if not history:
            self._empty_label.setVisible(True)
            self._scroll.setVisible(False)
            return
        
        self._empty_label.setVisible(False)
        self._scroll.setVisible(True)
        
        for entry in history:
            card = self._create_scan_card(entry)
            self._scroll_layout.addWidget(card)
        
        # Bottom spacer
        self._scroll_layout.addStretch()
    
    def _create_scan_card(self, entry: dict) -> QFrame:
        """Create a single scan history card widget.
        
        Args:
            entry: Dict with keys: scan_id, root_path, total_size,
                   total_files, total_dirs, scan_duration, timestamp
        
        Returns:
            QFrame: The styled card widget.
        """
        card = QFrame()
        card.setObjectName("scanEntryCard")
        card.setFrameShape(QFrame.Shape.NoFrame)
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(16, 12, 16, 12)
        card_layout.setSpacing(6)
        
        # Top row: path and size
        top_row = QHBoxLayout()
        
        path_label = QLabel(entry.get("root_path", "Unknown"))
        path_label.setObjectName("scanPath")
        path_label.setWordWrap(True)
        top_row.addWidget(path_label, 1)
        
        size_label = QLabel(format_size(entry.get("total_size", 0)))
        size_label.setObjectName("scanSize")
        top_row.addWidget(size_label)
        
        card_layout.addLayout(top_row)
        
        # Meta row: timestamp, file count, duration
        files = entry.get("total_files", 0)
        dirs = entry.get("total_dirs", 0)
        duration = entry.get("scan_duration", 0)
        timestamp = entry.get("timestamp", "")
        
        meta_text = f"📅 {timestamp}  •  {files} files, {dirs} folders  •  ⏱ {duration:.1f}s"
        meta_label = QLabel(meta_text)
        meta_label.setObjectName("scanMeta")
        card_layout.addWidget(meta_label)
        
        # Action buttons row
        btn_row = QHBoxLayout()
        btn_row.addStretch()
        
        scan_id = entry.get("scan_id", "")
        
        load_btn = QPushButton("Load")
        load_btn.setObjectName("loadButton")
        load_btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        load_btn.clicked.connect(lambda checked, sid=scan_id: self._on_load(sid))
        btn_row.addWidget(load_btn)
        
        delete_btn = QPushButton("Delete")
        delete_btn.setObjectName("deleteButton")
        delete_btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        delete_btn.clicked.connect(lambda checked, sid=scan_id: self._on_delete(sid))
        btn_row.addWidget(delete_btn)
        
        card_layout.addLayout(btn_row)
        
        return card
    
    def _on_load(self, scan_id: str):
        """Load a scan result and emit it to the parent."""
        result = load_scan(scan_id)
        if result is not None:
            self.scan_selected.emit(result)
            self.close()
        else:
            QMessageBox.warning(
                self,
                "Load Failed",
                "Could not load this scan result. The data may be corrupted.",
                QMessageBox.StandardButton.Ok
            )
    
    def _on_delete(self, scan_id: str):
        """Delete a scan entry after confirmation."""
        reply = QMessageBox.question(
            self,
            "Delete Scan",
            "Are you sure you want to delete this scan?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )
        if reply == QMessageBox.StandardButton.Yes:
            delete_scan(scan_id)
            self._load_entries()  # Refresh the list
