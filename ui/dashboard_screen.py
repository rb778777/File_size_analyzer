"""F-Analyzer — Dashboard Screen.

High-level analysis dashboard showing a split-screen view:
  Left:  Donut chart + category cards (files grouped by size range)
  Right: Folder hierarchy sorted by total size

Provides drill-down navigation into categories and folders.
"""
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QFrame, QScrollArea, QSizePolicy, QSpacerItem, QGridLayout
)
from PyQt6.QtCore import pyqtSignal, Qt
from PyQt6.QtGui import QFont, QCursor, QColor

from scanner import ScanResult, FileEntry, FolderInfo
from ui.widgets.donut_chart import DonutChart
from ui.theme import Colors, Fonts
from utils.formatting import format_size, format_count


# ═════════════════════════════════════════════════════════════════════
#  Size Categories — thresholds for grouping files
# ═════════════════════════════════════════════════════════════════════

SIZE_CATEGORIES = [
    ("Large Files",      50 * 1024**3, float('inf')),
    ("Medium Files",     10 * 1024**3, 50 * 1024**3),
    ("Small Files",       1 * 1024**3, 10 * 1024**3),
    ("Very Small Files", 100 * 1024**2,  1 * 1024**3),
    ("Short Files",        1 * 1024**2, 100 * 1024**2),
    ("Minimum Files",          1024,      1 * 1024**2),
]

# Human-readable range descriptions for each category
_CATEGORY_LABELS = [
    "≥ 50 GB",
    "10 – 50 GB",
    "1 – 10 GB",
    "100 MB – 1 GB",
    "1 – 100 MB",
    "1 KB – 1 MB",
]


class DashboardScreen(QWidget):
    """High-level analysis dashboard — split-screen category and folder view.
    
    Displays scan results as:
        - Left panel: DonutChart with file size distribution + clickable category cards
        - Right panel: Top-level folder list sorted by size
    
    Signals:
        category_clicked(str, object): (category_name, list of FileEntry in that category)
        folder_clicked(str, object): (folder_name, list of FileEntry under that folder)
        back_requested(): Navigate back to home screen
    """
    
    # --- Signals ---
    category_clicked = pyqtSignal(str, object)
    folder_clicked = pyqtSignal(str, object)
    back_requested = pyqtSignal()
    
    def __init__(self, parent=None):
        super().__init__(parent)
        
        # --- State ---
        self._result = None                  # Current ScanResult
        self._categorized = {}               # {category_name: [FileEntry, ...]}
        self._category_cards = []            # List of category card widgets
        self._folder_cards = []              # List of folder card widgets
        
        self._setup_ui()
        self._apply_styles()
    
    # ── UI Construction ──────────────────────────────────────────────
    
    def _setup_ui(self):
        """Build the complete dashboard layout."""
        root_layout = QVBoxLayout(self)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)
        
        # ── 1. Top Navigation Bar ───────────────────────────────────
        self._nav_bar = self._build_nav_bar()
        root_layout.addWidget(self._nav_bar)
        
        # ── 2. Main Content — horizontal split ──────────────────────
        content_layout = QHBoxLayout()
        content_layout.setContentsMargins(20, 16, 20, 20)
        content_layout.setSpacing(20)
        
        # Left half — Categories
        left_panel = self._build_left_panel()
        content_layout.addWidget(left_panel, 1)
        
        # Vertical divider
        divider = QFrame()
        divider.setFrameShape(QFrame.Shape.VLine)
        divider.setObjectName("panelDivider")
        content_layout.addWidget(divider)
        
        # Right half — Folders
        right_panel = self._build_right_panel()
        content_layout.addWidget(right_panel, 1)
        
        root_layout.addLayout(content_layout, 1)
    
    def _build_nav_bar(self) -> QFrame:
        """Build the top navigation bar with back button, title, and stats."""
        nav = QFrame()
        nav.setObjectName("navBar")
        nav.setFixedHeight(70)
        
        layout = QHBoxLayout(nav)
        layout.setContentsMargins(20, 0, 20, 0)
        layout.setSpacing(16)
        
        # Back button
        self._back_btn = QPushButton("← Back")
        self._back_btn.setObjectName("backButton")
        self._back_btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self._back_btn.setFixedWidth(90)
        self._back_btn.clicked.connect(self.back_requested.emit)
        layout.addWidget(self._back_btn)
        
        # Center title (scanned path)
        self._nav_title = QLabel("Dashboard")
        self._nav_title.setObjectName("navTitle")
        self._nav_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self._nav_title, 1)
        
        # Stats section — horizontal row of stat badges
        stats_layout = QHBoxLayout()
        stats_layout.setSpacing(12)
        
        self._stat_size = self._create_stat_badge("Total Size", "—")
        self._stat_files = self._create_stat_badge("Files", "—")
        self._stat_dirs = self._create_stat_badge("Folders", "—")
        self._stat_time = self._create_stat_badge("Scan Time", "—")
        
        stats_layout.addWidget(self._stat_size)
        stats_layout.addWidget(self._stat_files)
        stats_layout.addWidget(self._stat_dirs)
        stats_layout.addWidget(self._stat_time)
        
        layout.addLayout(stats_layout)
        
        return nav
    
    def _create_stat_badge(self, label: str, value: str) -> QFrame:
        """Create a small stat badge widget for the nav bar.
        
        Args:
            label: Stat label text (e.g., 'Total Size')
            value: Stat value text (e.g., '1.23 GB')
        
        Returns:
            QFrame containing the badge layout.
        """
        badge = QFrame()
        badge.setObjectName("statBadge")
        badge.setFixedHeight(44)
        
        layout = QVBoxLayout(badge)
        layout.setContentsMargins(12, 4, 12, 4)
        layout.setSpacing(1)
        
        label_w = QLabel(label)
        label_w.setObjectName("statLabel")
        label_w.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(label_w)
        
        value_w = QLabel(value)
        value_w.setObjectName("statValue")
        value_w.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(value_w)
        
        # Store reference to value label for updates
        badge._value_label = value_w
        
        return badge
    
    def _build_left_panel(self) -> QWidget:
        """Build the left panel — donut chart + category cards."""
        panel = QWidget()
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(16)
        
        # Section title
        title = QLabel("Files by Size Category")
        title.setObjectName("sectionTitle")
        layout.addWidget(title)
        
        # Donut chart
        self._donut = DonutChart(self)
        self._donut.setMinimumHeight(250)
        self._donut.setMaximumHeight(300)
        self._donut.segment_clicked.connect(self._on_segment_clicked)
        layout.addWidget(self._donut)
        
        # Category cards scroll area
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setObjectName("categoryScroll")
        
        self._category_container = QWidget()
        self._category_layout = QVBoxLayout(self._category_container)
        self._category_layout.setContentsMargins(0, 0, 8, 0)
        self._category_layout.setSpacing(8)
        self._category_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        
        scroll.setWidget(self._category_container)
        layout.addWidget(scroll, 1)
        
        return panel
    
    def _build_right_panel(self) -> QWidget:
        """Build the right panel — folder hierarchy."""
        panel = QWidget()
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(16)
        
        # Section title
        title = QLabel("Top-Level Folders")
        title.setObjectName("sectionTitle")
        layout.addWidget(title)
        
        # Folder cards scroll area
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setObjectName("folderScroll")
        
        self._folder_container = QWidget()
        self._folder_layout = QVBoxLayout(self._folder_container)
        self._folder_layout.setContentsMargins(0, 0, 8, 0)
        self._folder_layout.setSpacing(8)
        self._folder_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        
        scroll.setWidget(self._folder_container)
        layout.addWidget(scroll, 1)
        
        return panel
    
    # ── Styling ──────────────────────────────────────────────────────
    
    def _apply_styles(self):
        """Apply premium Gold & Black styles to the dashboard."""
        self.setStyleSheet(f"""
            DashboardScreen {{
                background-color: {Colors.BG_PRIMARY};
            }}
            
            /* ── Navigation Bar ── */
            #navBar {{
                background-color: {Colors.BG_SECONDARY};
                border-bottom: 1px solid {Colors.BORDER};
            }}
            
            #backButton {{
                background-color: transparent;
                color: {Colors.GOLD_PRIMARY};
                border: 1px solid {Colors.BORDER_GOLD};
                border-radius: 6px;
                font-size: 13px;
                font-weight: 600;
                padding: 6px 14px;
            }}
            #backButton:hover {{
                background-color: {Colors.BG_CARD};
                border-color: {Colors.GOLD_PRIMARY};
            }}
            
            #navTitle {{
                color: {Colors.TEXT_PRIMARY};
                font-size: 15px;
                font-weight: 600;
            }}
            
            /* ── Stat Badges ── */
            #statBadge {{
                background-color: {Colors.BG_CARD};
                border: 1px solid {Colors.BORDER};
                border-radius: 8px;
            }}
            
            #statLabel {{
                color: {Colors.TEXT_MUTED};
                font-size: 10px;
                font-weight: 400;
            }}
            
            #statValue {{
                color: {Colors.GOLD_PRIMARY};
                font-size: 12px;
                font-weight: 700;
            }}
            
            /* ── Section Titles ── */
            #sectionTitle {{
                color: {Colors.TEXT_PRIMARY};
                font-size: 16px;
                font-weight: 700;
                padding-bottom: 4px;
            }}
            
            /* ── Panel Divider ── */
            #panelDivider {{
                color: {Colors.BORDER};
                max-width: 1px;
            }}
            
            /* ── Scroll Areas ── */
            #categoryScroll, #folderScroll {{
                background-color: transparent;
                border: none;
            }}
            QScrollBar:vertical {{
                background: {Colors.BG_PRIMARY};
                width: 6px;
                border-radius: 3px;
            }}
            QScrollBar::handle:vertical {{
                background: {Colors.BORDER_LIGHT};
                min-height: 30px;
                border-radius: 3px;
            }}
            QScrollBar::handle:vertical:hover {{
                background: {Colors.TEXT_MUTED};
            }}
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
                height: 0;
            }}
            
            /* ── Category Cards ── */
            #cardFrame {{
                background-color: {Colors.BG_CARD};
                border: 1px solid {Colors.BORDER};
                border-radius: 10px;
            }}
            #cardFrame:hover {{
                border-color: {Colors.BORDER_GOLD};
                background-color: {Colors.BG_HOVER};
            }}
            
            #categoryName {{
                color: {Colors.TEXT_PRIMARY};
                font-size: 14px;
                font-weight: 600;
            }}
            
            #categoryRange {{
                color: {Colors.TEXT_MUTED};
                font-size: 11px;
            }}
            
            #categoryStats {{
                color: {Colors.TEXT_SECONDARY};
                font-size: 12px;
            }}
            
            #categorySizeValue {{
                color: {Colors.GOLD_PRIMARY};
                font-size: 13px;
                font-weight: 700;
            }}
            
            /* Grayed-out categories (0 files) */
            #cardFrameEmpty {{
                background-color: {Colors.BG_CARD};
                border: 1px solid {Colors.BORDER};
                border-radius: 10px;
                opacity: 0.5;
            }}
            
            /* ── Folder Cards ── */
            #folderCard {{
                background-color: {Colors.BG_CARD};
                border: 1px solid {Colors.BORDER};
                border-radius: 10px;
            }}
            #folderCard:hover {{
                border-color: {Colors.BORDER_GOLD};
                background-color: {Colors.BG_HOVER};
            }}
            
            #folderName {{
                color: {Colors.TEXT_PRIMARY};
                font-size: 14px;
                font-weight: 600;
            }}
            
            #folderMeta {{
                color: {Colors.TEXT_SECONDARY};
                font-size: 12px;
            }}
            
            #folderSizeValue {{
                color: {Colors.GOLD_PRIMARY};
                font-size: 13px;
                font-weight: 700;
            }}
            
            /* ── Size Bar ── */
            #sizeBarBg {{
                background-color: {Colors.BG_SECONDARY};
                border-radius: 3px;
            }}
            
            #sizeBarFill {{
                background-color: {Colors.GOLD_PRIMARY};
                border-radius: 3px;
            }}
        """)
    
    # ── Public API ───────────────────────────────────────────────────
    
    def load_results(self, result: ScanResult):
        """Populate the dashboard with scan results.
        
        Categorizes files by size, creates chart data, builds category
        cards and folder cards.
        
        Args:
            result: The ScanResult to display.
        """
        self._result = result
        
        # Update nav bar
        display_path = result.root_path
        if len(display_path) > 50:
            display_path = display_path[:15] + "..." + display_path[-32:]
        self._nav_title.setText(f"📊  {display_path}")
        
        # Update stat badges
        self._stat_size._value_label.setText(format_size(result.total_size))
        self._stat_files._value_label.setText(format_count(result.total_files))
        self._stat_dirs._value_label.setText(format_count(result.total_dirs))
        self._stat_time._value_label.setText(f"{result.scan_duration:.1f}s")
        
        # Categorize entries by size
        self._categorize_entries(result.entries)
        
        # Build the donut chart
        self._build_chart()
        
        # Build category cards (left panel)
        self._build_category_cards()
        
        # Build folder cards (right panel)
        self._build_folder_cards(result.folders, result.entries)
    
    # ── Data Processing ──────────────────────────────────────────────
    
    def _categorize_entries(self, entries: list):
        """Sort file entries into size-based categories.
        
        Populates self._categorized: dict mapping category name to list of
        FileEntry objects whose size falls within that category's range.
        Only non-directory entries are categorized.
        
        Args:
            entries: List of FileEntry objects from the scan result.
        """
        self._categorized = {name: [] for name, _, _ in SIZE_CATEGORIES}
        
        for entry in entries:
            # Skip directories — only categorize actual files
            if entry.is_dir:
                continue
            
            for name, min_size, max_size in SIZE_CATEGORIES:
                if min_size <= entry.size < max_size:
                    self._categorized[name].append(entry)
                    break
    
    def _build_chart(self):
        """Build the donut chart from categorized data."""
        chart_data = []
        
        for i, (name, _, _) in enumerate(SIZE_CATEGORIES):
            entries = self._categorized.get(name, [])
            total_size = sum(e.size for e in entries)
            color = Colors.CATEGORY_COLORS[i % len(Colors.CATEGORY_COLORS)]
            chart_data.append((name, total_size, color))
        
        self._donut.set_data(chart_data)
        
        # Set center text showing total
        if self._result:
            self._donut.set_center_text(
                format_size(self._result.total_size),
                f"{format_count(self._result.total_files)} files"
            )
    
    def _build_category_cards(self):
        """Build clickable category cards in the left panel."""
        # Clear existing cards
        self._category_cards.clear()
        while self._category_layout.count():
            item = self._category_layout.takeAt(0)
            widget = item.widget()
            if widget:
                widget.deleteLater()
        
        for i, (name, _, _) in enumerate(SIZE_CATEGORIES):
            entries = self._categorized.get(name, [])
            count = len(entries)
            total_size = sum(e.size for e in entries)
            color = Colors.CATEGORY_COLORS[i % len(Colors.CATEGORY_COLORS)]
            range_label = _CATEGORY_LABELS[i]
            
            card = self._create_category_card(
                name, range_label, count, total_size, color, entries
            )
            self._category_cards.append(card)
            self._category_layout.addWidget(card)
        
        self._category_layout.addStretch()
    
    def _create_category_card(self, name: str, range_label: str, count: int,
                                total_size: int, color: str,
                                entries: list) -> QFrame:
        """Create a single category card widget.
        
        Args:
            name: Category display name (e.g., 'Large Files')
            range_label: Human-readable range (e.g., '≥ 50 GB')
            count: Number of files in this category
            total_size: Aggregate size of files in this category
            color: Color string for the category dot
            entries: List of FileEntry objects in this category
        
        Returns:
            QFrame: The styled, clickable card.
        """
        is_empty = count == 0
        
        card = QFrame()
        card.setObjectName("cardFrameEmpty" if is_empty else "cardFrame")
        card.setFrameShape(QFrame.Shape.NoFrame)
        if not is_empty:
            card.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        
        card_layout = QHBoxLayout(card)
        card_layout.setContentsMargins(16, 12, 16, 12)
        card_layout.setSpacing(14)
        
        # Color dot indicator
        dot = QLabel("●")
        dot.setFixedSize(20, 20)
        dot.setAlignment(Qt.AlignmentFlag.AlignCenter)
        if is_empty:
            dot.setStyleSheet(f"color: {Colors.TEXT_MUTED}; font-size: 14px;")
        else:
            dot.setStyleSheet(f"color: {color}; font-size: 14px;")
        card_layout.addWidget(dot)
        
        # Text info section
        info_layout = QVBoxLayout()
        info_layout.setSpacing(2)
        
        # Category name
        name_label = QLabel(f"{name} ({range_label})")
        name_label.setObjectName("categoryName")
        if is_empty:
            name_label.setStyleSheet(f"color: {Colors.TEXT_MUTED};")
        info_layout.addWidget(name_label)
        
        # File count
        stats_text = f"{format_count(count)} files"
        stats_label = QLabel(stats_text)
        stats_label.setObjectName("categoryStats")
        if is_empty:
            stats_label.setStyleSheet(f"color: {Colors.TEXT_MUTED};")
        info_layout.addWidget(stats_label)
        
        card_layout.addLayout(info_layout, 1)
        
        # Size value on the right
        size_label = QLabel(format_size(total_size) if total_size > 0 else "—")
        size_label.setObjectName("categorySizeValue")
        if is_empty:
            size_label.setStyleSheet(f"color: {Colors.TEXT_MUTED};")
        card_layout.addWidget(size_label)
        
        # Click handler — only for non-empty categories
        if not is_empty:
            card.mousePressEvent = lambda event, n=name, e=entries: (
                self.category_clicked.emit(n, e)
            )
        
        return card
    
    def _build_folder_cards(self, folders: list, all_entries: list):
        """Build folder hierarchy cards in the right panel.
        
        Args:
            folders: List of FolderInfo objects from the scan result.
            all_entries: All FileEntry objects (for filtering on click).
        """
        # Clear existing cards
        self._folder_cards.clear()
        while self._folder_layout.count():
            item = self._folder_layout.takeAt(0)
            widget = item.widget()
            if widget:
                widget.deleteLater()
        
        if not folders:
            empty = QLabel("No subfolders found.")
            empty.setStyleSheet(f"color: {Colors.TEXT_MUTED}; font-size: 14px; padding: 20px;")
            empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self._folder_layout.addWidget(empty)
            return
        
        # Sort folders by size (largest first)
        sorted_folders = sorted(folders, key=lambda f: f.total_size, reverse=True)
        
        # Largest folder size for relative bar calculation
        max_size = sorted_folders[0].total_size if sorted_folders else 1
        if max_size == 0:
            max_size = 1  # Prevent division by zero
        
        for folder in sorted_folders:
            card = self._create_folder_card(folder, max_size, all_entries)
            self._folder_cards.append(card)
            self._folder_layout.addWidget(card)
        
        self._folder_layout.addStretch()
    
    def _create_folder_card(self, folder: FolderInfo, max_size: int,
                             all_entries: list) -> QFrame:
        """Create a single folder card with a relative size bar.
        
        Args:
            folder: The FolderInfo object for this folder.
            max_size: Size of the largest folder (for relative bar width).
            all_entries: All entries for filtering on click.
        
        Returns:
            QFrame: The styled, clickable folder card.
        """
        card = QFrame()
        card.setObjectName("folderCard")
        card.setFrameShape(QFrame.Shape.NoFrame)
        card.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(16, 12, 16, 12)
        card_layout.setSpacing(8)
        
        # Top row: folder name + size
        top_row = QHBoxLayout()
        
        folder_icon = QLabel("📁")
        folder_icon.setFixedWidth(24)
        folder_icon.setStyleSheet("font-size: 16px;")
        top_row.addWidget(folder_icon)
        
        name_label = QLabel(folder.name)
        name_label.setObjectName("folderName")
        name_label.setToolTip(folder.path)
        top_row.addWidget(name_label, 1)
        
        size_label = QLabel(format_size(folder.total_size))
        size_label.setObjectName("folderSizeValue")
        top_row.addWidget(size_label)
        
        card_layout.addLayout(top_row)
        
        # Meta row: file count, dir count
        meta_text = f"{format_count(folder.file_count)} files  •  {format_count(folder.dir_count)} subfolders"
        meta_label = QLabel(meta_text)
        meta_label.setObjectName("folderMeta")
        card_layout.addWidget(meta_label)
        
        # Size bar — relative width based on max folder size
        bar_container = QFrame()
        bar_container.setObjectName("sizeBarBg")
        bar_container.setFixedHeight(6)
        
        bar_fill = QFrame(bar_container)
        bar_fill.setObjectName("sizeBarFill")
        bar_fill.setFixedHeight(6)
        
        # Calculate relative width (will be set on resize)
        ratio = folder.total_size / max_size if max_size > 0 else 0
        bar_fill.setMinimumWidth(max(int(ratio * 300), 4))
        bar_fill.setMaximumWidth(int(ratio * 600))
        
        card_layout.addWidget(bar_container)
        
        # Click handler — filter entries by folder path and emit signal
        folder_path = folder.path
        card.mousePressEvent = lambda event, name=folder.name, fp=folder_path: (
            self.folder_clicked.emit(
                name,
                [e for e in all_entries if e.parent_dir.startswith(fp)]
            )
        )
        
        return card
    
    # ── Signal Handlers ──────────────────────────────────────────────
    
    def _on_segment_clicked(self, index: int):
        """Handle donut chart segment click — navigate to category drilldown.
        
        Args:
            index: Index of the clicked segment (maps to SIZE_CATEGORIES).
        """
        if 0 <= index < len(SIZE_CATEGORIES):
            name = SIZE_CATEGORIES[index][0]
            entries = self._categorized.get(name, [])
            if entries:
                self.category_clicked.emit(name, entries)
