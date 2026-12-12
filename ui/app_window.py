"""F-Analyzer — Main Application Window.

Manages all screen navigation via QStackedWidget.
Screens: Home → Scanning → Dashboard → Drilldown
"""
import sys
from PyQt6.QtWidgets import QMainWindow, QStackedWidget, QWidget, QVBoxLayout
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QIcon

from ui.home_screen import HomeScreen
from ui.scanning_screen import ScanningScreen
from ui.dashboard_screen import DashboardScreen
from ui.drilldown_screen import DrilldownScreen
from scanner import ScanResult


class AppWindow(QMainWindow):
    """Main application window — manages screen navigation.
    
    Screen indices:
        0 = Home (directory selection)
        1 = Scanning (progress display)
        2 = Dashboard (high-level analysis)
        3 = Drilldown (detailed file list)
    """
    
    # --- Screen index constants ---
    SCREEN_HOME = 0
    SCREEN_SCANNING = 1
    SCREEN_DASHBOARD = 2
    SCREEN_DRILLDOWN = 3
    
    def __init__(self):
        super().__init__()
        self.setWindowTitle("F-Analyzer — File Size Analyzer")
        self.setMinimumSize(1200, 800)
        self.resize(1400, 900)
        
        # --- State ---
        self._nav_history = []       # Navigation stack for back navigation
        self._use_gpu = False        # Whether GPU acceleration is enabled
        self._current_result = None  # Current ScanResult being viewed
        
        # --- Central stacked widget ---
        self._stack = QStackedWidget()
        self.setCentralWidget(self._stack)
        
        # --- Create all screens ---
        self._home = HomeScreen()
        self._scanning = ScanningScreen()
        self._dashboard = DashboardScreen()
        self._drilldown = DrilldownScreen()
        
        # --- Add screens to stack (order matters for indices) ---
        self._stack.addWidget(self._home)       # index 0
        self._stack.addWidget(self._scanning)    # index 1
        self._stack.addWidget(self._dashboard)   # index 2
        self._stack.addWidget(self._drilldown)   # index 3
        
        # --- Connect all inter-screen signals ---
        self._connect_signals()
        
        # --- Start on home screen ---
        self._stack.setCurrentIndex(self.SCREEN_HOME)
    
    def _connect_signals(self):
        """Wire up all screen signals for navigation flow.
        
        Navigation flow:
            Home → (scan_requested) → Scanning → (scan_finished) → Dashboard
            Home → (scan_loaded) → Dashboard
            Dashboard → (category_clicked / folder_clicked) → Drilldown
            Dashboard → (back_requested) → Home
            Drilldown → (back_requested) → Dashboard
            Scanning → (scan_cancelled) → Home
        """
        # Home screen signals
        self._home.scan_requested.connect(self._on_scan_requested)
        self._home.scan_loaded.connect(self._on_scan_loaded)
        
        # Scanning screen signals
        self._scanning.scan_finished.connect(self._on_scan_finished)
        self._scanning.scan_cancelled.connect(self._on_scan_cancelled)
        
        # Dashboard screen signals
        self._dashboard.category_clicked.connect(self._on_drilldown)
        self._dashboard.folder_clicked.connect(self._on_drilldown)
        self._dashboard.back_requested.connect(self._go_home)
        
        # Drilldown screen signals
        self._drilldown.back_requested.connect(self._go_back_to_dashboard)
    
    # ── Navigation Handlers ──────────────────────────────────────────
    
    def _on_scan_requested(self, path: str, use_gpu: bool):
        """Handle scan request from home screen.
        
        Transitions: Home → Scanning
        """
        self._use_gpu = use_gpu
        self._stack.setCurrentIndex(self.SCREEN_SCANNING)
        self._scanning.start_scan(path, use_gpu)
    
    def _on_scan_loaded(self, result):
        """Handle loading a previous scan result from history.
        
        Transitions: Home → Dashboard (skips scanning)
        """
        self._current_result = result
        self._dashboard.load_results(result)
        self._stack.setCurrentIndex(self.SCREEN_DASHBOARD)
    
    def _on_scan_finished(self, result):
        """Handle scan completion — show results in dashboard.
        
        Transitions: Scanning → Dashboard
        """
        self._current_result = result
        self._dashboard.load_results(result)
        self._stack.setCurrentIndex(self.SCREEN_DASHBOARD)
    
    def _on_scan_cancelled(self):
        """Handle scan cancellation — return to home.
        
        Transitions: Scanning → Home
        """
        self._scanning.reset()
        self._stack.setCurrentIndex(self.SCREEN_HOME)
    
    def _on_drilldown(self, title: str, entries):
        """Navigate to drilldown screen with filtered entries.
        
        Transitions: Dashboard → Drilldown
        """
        self._drilldown.load_entries(title, entries, self._use_gpu)
        self._stack.setCurrentIndex(self.SCREEN_DRILLDOWN)
    
    def _go_home(self):
        """Navigate back to home screen.
        
        Transitions: Dashboard → Home
        """
        self._scanning.reset()
        self._stack.setCurrentIndex(self.SCREEN_HOME)
    
    def _go_back_to_dashboard(self):
        """Navigate back to dashboard from drilldown.
        
        Transitions: Drilldown → Dashboard
        """
        self._stack.setCurrentIndex(self.SCREEN_DASHBOARD)
