"""F-Analyzer — Drilldown Screen.

Detailed drill-down view for exploring files within a size category
or folder. Supports two modes:
  - By Size:      Paginated table of individual files sorted by size
  - By Extension: Files grouped by extension with expandable cards

Toggle between modes with the ToggleSwitch in the top bar.
"""
import math
from collections import defaultdict
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QFrame, QScrollArea, QTableWidget, QTableWidgetItem,
    QHeaderView, QSizePolicy, QAbstractItemView, QStackedWidget,
    QSpacerItem
)
from PyQt6.QtCore import pyqtSignal, Qt
from PyQt6.QtGui import QFont, QColor, QCursor

from scanner import FileEntry
from scanner.sorter import sort_entries
from ui.widgets.toggle_switch import ToggleSwitch
from ui.theme import Colors, Fonts
from utils.formatting import format_size, format_count
from utils.platform_utils import open_in_explorer


# ── Constants ────────────────────────────────────────────────────────
ITEMS_PER_PAGE = 100  # Number of files shown per page in the table


class DrilldownScreen(QWidget):
    """Detailed file drill-down view with size and extension modes.
    
    Two view modes:
        - By Size (default): Paginated table of files sorted by size descending
        - By Extension: Files grouped by extension as expandable cards
    
    Signals:
        back_requested(): Navigate back to the dashboard screen.
    """
    
    # --- Signals ---
    back_requested = pyqtSignal()
    
    def __init__(self, parent=None):
        super().__init__(parent)
        
        # --- State ---
        self._entries = []           # All FileEntry objects for current view
        self._sorted_entries = []    # Entries sorted by size
        self._use_gpu = False        # GPU acceleration flag
        self._current_page = 0       # Current page index (0-based)
        self._total_pages = 1        # Total number of pages
        self._extension_groups = {}  # {ext: [FileEntry, ...]}
        self._expanded_groups = set()  # Set of currently expanded extension names
        
        self._setup_ui()
        self._apply_styles()
    
    # ── UI Construction ──────────────────────────────────────────────
    
    def _setup_ui(self):
        """Build the complete drilldown screen layout."""
        root_layout = QVBoxLayout(self)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)
        
        # ── 1. Top Bar ──────────────────────────────────────────────
        self._top_bar = self._build_top_bar()
        root_layout.addWidget(self._top_bar)
        
        # ── 2. Summary Bar ──────────────────────────────────────────
        self._summary_bar = self._build_summary_bar()
        root_layout.addWidget(self._summary_bar)
        
        # ── 3. Main Content Area — stacked widget for mode switching ─
        self._content_stack = QStackedWidget()
        
        # Mode 0: By Size — paginated table
        self._size_view = self._build_size_view()
        self._content_stack.addWidget(self._size_view)
        
        # Mode 1: By Extension — grouped expandable cards
        self._ext_view = self._build_extension_view()
        self._content_stack.addWidget(self._ext_view)
        
        self._content_stack.setCurrentIndex(0)
        root_layout.addWidget(self._content_stack, 1)
    
    def _build_top_bar(self) -> QFrame:
        """Build the top navigation bar with back button, title, and mode toggle."""
        bar = QFrame()
        bar.setObjectName("topBar")
        bar.setFixedHeight(60)
        
        layout = QHBoxLayout(bar)
        layout.setContentsMargins(20, 0, 20, 0)
        layout.setSpacing(16)
        
        # Back button
        self._back_btn = QPushButton("← Back")
        self._back_btn.setObjectName("backButton")
        self._back_btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self._back_btn.setFixedWidth(90)
        self._back_btn.clicked.connect(self.back_requested.emit)
        layout.addWidget(self._back_btn)
        
        # Title
        self._title_label = QLabel("Drilldown")
        self._title_label.setObjectName("drilldownTitle")
        self._title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self._title_label, 1)
        
        # Mode toggle: By Size ↔ By Extension
        toggle_label = QLabel("View:")
        toggle_label.setObjectName("toggleLabel")
        layout.addWidget(toggle_label)
        
        self._mode_toggle = ToggleSwitch("By Size", "By Extension", self)
        self._mode_toggle.toggled.connect(self._on_mode_toggled)
        layout.addWidget(self._mode_toggle)
        
        return bar
    
    def _build_summary_bar(self) -> QFrame:
        """Build the summary bar showing total count and size."""
        bar = QFrame()
        bar.setObjectName("summaryBar")
        bar.setFixedHeight(40)
        
        layout = QHBoxLayout(bar)
        layout.setContentsMargins(24, 0, 24, 0)
        layout.setSpacing(20)
        
        self._summary_count = QLabel("0 files")
        self._summary_count.setObjectName("summaryText")
        layout.addWidget(self._summary_count)
        
        self._summary_size = QLabel("0 B total")
        self._summary_size.setObjectName("summaryHighlight")
        layout.addWidget(self._summary_size)
        
        layout.addStretch()
        
        return bar
    
    def _build_size_view(self) -> QWidget:
        """Build the 'By Size' view — paginated table + navigation controls."""
        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setContentsMargins(20, 12, 20, 12)
        layout.setSpacing(12)
        
        # ── File Table ──
        self._table = QTableWidget()
        self._table.setObjectName("fileTable")
        self._table.setColumnCount(4)
        self._table.setHorizontalHeaderLabels(["#", "File Name", "Size", "Full Path"])
        self._table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self._table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self._table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self._table.setAlternatingRowColors(True)
        self._table.verticalHeader().setVisible(False)
        self._table.setShowGrid(False)
        self._table.setSortingEnabled(False)
        
        # Column widths
        header = self._table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        self._table.setColumnWidth(0, 50)
        self._table.setColumnWidth(2, 120)
        
        # Row click → open in explorer
        self._table.cellDoubleClicked.connect(self._on_table_row_clicked)
        
        layout.addWidget(self._table, 1)
        
        # ── Pagination Controls ──
        page_layout = QHBoxLayout()
        page_layout.setSpacing(12)
        page_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        
        self._prev_btn = QPushButton("← Previous")
        self._prev_btn.setObjectName("pageButton")
        self._prev_btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self._prev_btn.setFixedWidth(120)
        self._prev_btn.clicked.connect(self._go_prev_page)
        page_layout.addWidget(self._prev_btn)
        
        self._page_label = QLabel("Page 1 of 1")
        self._page_label.setObjectName("pageLabel")
        self._page_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._page_label.setFixedWidth(120)
        page_layout.addWidget(self._page_label)
        
        self._next_btn = QPushButton("Next →")
        self._next_btn.setObjectName("pageButton")
        self._next_btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self._next_btn.setFixedWidth(120)
        self._next_btn.clicked.connect(self._go_next_page)
        page_layout.addWidget(self._next_btn)
        
        layout.addLayout(page_layout)
        
        return container
    
    def _build_extension_view(self) -> QWidget:
        """Build the 'By Extension' view — scrollable expandable cards."""
        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setContentsMargins(20, 12, 20, 12)
        layout.setSpacing(0)
        
        # Scroll area for extension groups
        self._ext_scroll = QScrollArea()
        self._ext_scroll.setWidgetResizable(True)
        self._ext_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._ext_scroll.setObjectName("extScroll")
        
        self._ext_content = QWidget()
        self._ext_layout = QVBoxLayout(self._ext_content)
        self._ext_layout.setContentsMargins(0, 0, 8, 0)
        self._ext_layout.setSpacing(8)
        self._ext_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        
        self._ext_scroll.setWidget(self._ext_content)
        layout.addWidget(self._ext_scroll, 1)
        
        return container
    
    # ── Styling ──────────────────────────────────────────────────────
    
    def _apply_styles(self):
        """Apply premium dark-themed styles."""
        self.setStyleSheet(f"""
            DrilldownScreen {{
                background-color: {Colors.BG_PRIMARY};
            }}
            
            /* ── Top Bar ── */
            #topBar {{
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
            
            #drilldownTitle {{
                color: {Colors.GOLD_PRIMARY};
                font-size: 16px;
                font-weight: 700;
            }}
            
            #toggleLabel {{
                color: {Colors.TEXT_SECONDARY};
                font-size: 13px;
            }}
            
            /* ── Summary Bar ── */
            #summaryBar {{
                background-color: {Colors.BG_SECONDARY};
                border-bottom: 1px solid {Colors.BORDER};
            }}
            
            #summaryText {{
                color: {Colors.TEXT_SECONDARY};
                font-size: 13px;
            }}
            
            #summaryHighlight {{
                color: {Colors.GOLD_PRIMARY};
                font-size: 13px;
                font-weight: 700;
            }}
            
            /* ── File Table ── */
            #fileTable {{
                background-color: {Colors.BG_PRIMARY};
                color: {Colors.TEXT_PRIMARY};
                border: 1px solid {Colors.BORDER};
                border-radius: 8px;
                gridline-color: transparent;
                font-size: 13px;
            }}
            #fileTable::item {{
                padding: 8px 12px;
                border-bottom: 1px solid {Colors.BORDER};
            }}
            #fileTable::item:selected {{
                background-color: {Colors.GOLD_GLOW};
                color: {Colors.GOLD_PRIMARY};
            }}
            #fileTable::item:hover {{
                background-color: {Colors.BG_HOVER};
            }}
            
            /* Alternating rows */
            #fileTable QTableWidget::item:alternate {{
                background-color: {Colors.BG_SECONDARY};
            }}
            
            /* Table header */
            QHeaderView::section {{
                background-color: {Colors.BG_CARD};
                color: {Colors.GOLD_PRIMARY};
                font-size: 12px;
                font-weight: 700;
                padding: 8px 12px;
                border: none;
                border-bottom: 2px solid {Colors.BORDER_GOLD};
                text-transform: uppercase;
            }}
            
            /* ── Pagination ── */
            #pageButton {{
                background-color: {Colors.BG_CARD};
                color: {Colors.TEXT_PRIMARY};
                border: 1px solid {Colors.BORDER};
                border-radius: 6px;
                font-size: 13px;
                padding: 6px 16px;
            }}
            #pageButton:hover {{
                background-color: {Colors.BG_HOVER};
                border-color: {Colors.BORDER_GOLD};
                color: {Colors.GOLD_PRIMARY};
            }}
            #pageButton:disabled {{
                color: {Colors.TEXT_MUTED};
                border-color: {Colors.BORDER};
                background-color: {Colors.BG_SECONDARY};
            }}
            
            #pageLabel {{
                color: {Colors.TEXT_SECONDARY};
                font-size: 13px;
            }}
            
            /* ── Extension Scroll Area ── */
            #extScroll {{
                background-color: transparent;
                border: none;
            }}
            
            /* ── Extension Group Card ── */
            #extGroupHeader {{
                background-color: {Colors.BG_CARD};
                border: 1px solid {Colors.BORDER};
                border-left: 3px solid {Colors.GOLD_PRIMARY};
                border-radius: 8px;
            }}
            #extGroupHeader:hover {{
                background-color: {Colors.BG_HOVER};
                border-color: {Colors.BORDER_GOLD};
                border-left: 3px solid {Colors.GOLD_PRIMARY};
            }}
            
            #extName {{
                color: {Colors.GOLD_PRIMARY};
                font-size: 15px;
                font-weight: 700;
            }}
            
            #extMeta {{
                color: {Colors.TEXT_SECONDARY};
                font-size: 12px;
            }}
            
            #extSize {{
                color: {Colors.GOLD_PRIMARY};
                font-size: 14px;
                font-weight: 700;
            }}
            
            #extChevron {{
                color: {Colors.TEXT_MUTED};
                font-size: 16px;
            }}
            
            /* ── Extension Inner Table ── */
            #extTable {{
                background-color: {Colors.BG_SECONDARY};
                color: {Colors.TEXT_PRIMARY};
                border: 1px solid {Colors.BORDER};
                border-radius: 6px;
                font-size: 12px;
            }}
            #extTable::item {{
                padding: 6px 10px;
            }}
            #extTable::item:hover {{
                background-color: {Colors.BG_HOVER};
            }}
            
            /* ── Scrollbar ── */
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
        """)
    
    # ── Public API ───────────────────────────────────────────────────
    
    def load_entries(self, title: str, entries: list, use_gpu: bool = False):
        """Load file entries for drill-down display.
        
        Sorts entries by size, populates both the table view and
        extension-grouped view.
        
        Args:
            title: Display title (category or folder name).
            entries: List of FileEntry objects to display.
            use_gpu: Whether to use GPU for sorting.
        """
        self._entries = entries or []
        self._use_gpu = use_gpu
        self._current_page = 0
        self._expanded_groups.clear()
        
        # Reset toggle to default (By Size)
        self._mode_toggle.set_checked(False)
        self._content_stack.setCurrentIndex(0)
        
        # Update title
        self._title_label.setText(title)
        
        # Update summary
        total_count = len(self._entries)
        total_size = sum(e.size for e in self._entries)
        self._summary_count.setText(f"{format_count(total_count)} files")
        self._summary_size.setText(f"{format_size(total_size)} total")
        
        # Sort entries by size descending
        if self._entries:
            self._sorted_entries = sort_entries(
                self._entries, key='size', reverse=True, use_gpu=use_gpu
            )
        else:
            self._sorted_entries = []
        
        # Calculate pagination
        self._total_pages = max(1, math.ceil(len(self._sorted_entries) / ITEMS_PER_PAGE))
        
        # Build both views
        self._populate_table_page()
        self._build_extension_groups()
    
    # ── Table View (By Size) ─────────────────────────────────────────
    
    def _populate_table_page(self):
        """Populate the table with entries for the current page."""
        start = self._current_page * ITEMS_PER_PAGE
        end = min(start + ITEMS_PER_PAGE, len(self._sorted_entries))
        page_entries = self._sorted_entries[start:end]
        
        self._table.setRowCount(len(page_entries))
        
        for row, entry in enumerate(page_entries):
            global_index = start + row + 1  # 1-based index
            
            # Column 0: Row number
            num_item = QTableWidgetItem(str(global_index))
            num_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            num_item.setForeground(QColor(Colors.TEXT_MUTED))
            self._table.setItem(row, 0, num_item)
            
            # Column 1: File name
            name_item = QTableWidgetItem(entry.name)
            name_item.setForeground(QColor(Colors.TEXT_PRIMARY))
            name_item.setToolTip(entry.path)
            self._table.setItem(row, 1, name_item)
            
            # Column 2: Size
            size_item = QTableWidgetItem(format_size(entry.size))
            size_item.setTextAlignment(
                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
            )
            size_item.setForeground(QColor(Colors.GOLD_PRIMARY))
            self._table.setItem(row, 2, size_item)
            
            # Column 3: Full path
            path_item = QTableWidgetItem(entry.path)
            path_item.setForeground(QColor(Colors.TEXT_SECONDARY))
            path_item.setToolTip(entry.path)
            self._table.setItem(row, 3, path_item)
            
            # Set row height
            self._table.setRowHeight(row, 38)
        
        # Update pagination controls
        self._update_pagination()
    
    def _update_pagination(self):
        """Update pagination button states and page label."""
        self._page_label.setText(f"Page {self._current_page + 1} of {self._total_pages}")
        self._prev_btn.setEnabled(self._current_page > 0)
        self._next_btn.setEnabled(self._current_page < self._total_pages - 1)
    
    def _go_prev_page(self):
        """Navigate to the previous page."""
        if self._current_page > 0:
            self._current_page -= 1
            self._populate_table_page()
    
    def _go_next_page(self):
        """Navigate to the next page."""
        if self._current_page < self._total_pages - 1:
            self._current_page += 1
            self._populate_table_page()
    
    def _on_table_row_clicked(self, row: int, column: int):
        """Handle double-click on a table row — open file in explorer.
        
        Args:
            row: Row index in the table (0-based, within current page).
            column: Column index (unused).
        """
        global_index = self._current_page * ITEMS_PER_PAGE + row
        if 0 <= global_index < len(self._sorted_entries):
            entry = self._sorted_entries[global_index]
            try:
                open_in_explorer(entry.path)
            except Exception as e:
                print(f"[F-Analyzer] Could not open in explorer: {e}")
    
    # ── Extension View (By Extension) ────────────────────────────────
    
    def _build_extension_groups(self):
        """Group entries by extension and build expandable cards."""
        # Clear existing extension cards
        while self._ext_layout.count():
            item = self._ext_layout.takeAt(0)
            widget = item.widget()
            if widget:
                widget.deleteLater()
        
        # Group entries by extension
        self._extension_groups = defaultdict(list)
        for entry in self._entries:
            ext = entry.extension if entry.extension else "(no extension)"
            self._extension_groups[ext].append(entry)
        
        # Sort groups by aggregate size descending
        sorted_groups = sorted(
            self._extension_groups.items(),
            key=lambda x: sum(e.size for e in x[1]),
            reverse=True
        )
        
        for ext, group_entries in sorted_groups:
            card_widget = self._create_ext_group_card(ext, group_entries)
            self._ext_layout.addWidget(card_widget)
        
        self._ext_layout.addStretch()
    
    def _create_ext_group_card(self, ext: str, entries: list) -> QWidget:
        """Create an expandable extension group card.
        
        Args:
            ext: Extension name (e.g., '.mp4')
            entries: List of FileEntry objects with this extension.
        
        Returns:
            QWidget: Container with header + collapsible inner table.
        """
        count = len(entries)
        total_size = sum(e.size for e in entries)
        
        # Sort entries within the group by size descending
        group_sorted = sorted(entries, key=lambda e: e.size, reverse=True)
        
        # Outer container
        container = QWidget()
        container_layout = QVBoxLayout(container)
        container_layout.setContentsMargins(0, 0, 0, 0)
        container_layout.setSpacing(0)
        
        # ── Group Header (clickable) ──
        header = QFrame()
        header.setObjectName("extGroupHeader")
        header.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(16, 12, 16, 12)
        header_layout.setSpacing(14)
        
        # Chevron indicator
        chevron = QLabel("▶")
        chevron.setObjectName("extChevron")
        chevron.setFixedWidth(20)
        header_layout.addWidget(chevron)
        
        # Extension name
        name_label = QLabel(ext)
        name_label.setObjectName("extName")
        header_layout.addWidget(name_label)
        
        # File count
        meta_label = QLabel(f"{format_count(count)} files")
        meta_label.setObjectName("extMeta")
        header_layout.addWidget(meta_label)
        
        header_layout.addStretch()
        
        # Total size
        size_label = QLabel(format_size(total_size))
        size_label.setObjectName("extSize")
        header_layout.addWidget(size_label)
        
        # Build tooltip with individual file sizes
        tooltip_lines = [f"{ext} — {format_count(count)} files — {format_size(total_size)}"]
        for e in group_sorted[:10]:
            tooltip_lines.append(f"  {e.name}: {format_size(e.size)}")
        if len(group_sorted) > 10:
            tooltip_lines.append(f"  ... and {len(group_sorted) - 10} more")
        header.setToolTip("\n".join(tooltip_lines))
        
        container_layout.addWidget(header)
        
        # ── Inner Table (initially hidden) ──
        inner_table = QTableWidget()
        inner_table.setObjectName("extTable")
        inner_table.setColumnCount(3)
        inner_table.setHorizontalHeaderLabels(["File Name", "Size", "Path"])
        inner_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        inner_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        inner_table.verticalHeader().setVisible(False)
        inner_table.setShowGrid(False)
        
        # Column sizing
        inner_header = inner_table.horizontalHeader()
        inner_header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        inner_header.setSectionResizeMode(1, QHeaderView.ResizeMode.Fixed)
        inner_header.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        inner_table.setColumnWidth(1, 100)
        
        # Populate inner table
        inner_table.setRowCount(len(group_sorted))
        for row, entry in enumerate(group_sorted):
            name_item = QTableWidgetItem(entry.name)
            name_item.setForeground(QColor(Colors.TEXT_PRIMARY))
            name_item.setToolTip(entry.path)
            inner_table.setItem(row, 0, name_item)
            
            size_item = QTableWidgetItem(format_size(entry.size))
            size_item.setTextAlignment(
                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
            )
            size_item.setForeground(QColor(Colors.GOLD_PRIMARY))
            inner_table.setItem(row, 1, size_item)
            
            path_item = QTableWidgetItem(entry.path)
            path_item.setForeground(QColor(Colors.TEXT_SECONDARY))
            path_item.setToolTip(entry.path)
            inner_table.setItem(row, 2, path_item)
            
            inner_table.setRowHeight(row, 32)
        
        # Set reasonable max height for inner table
        max_rows = min(len(group_sorted), 15)
        inner_table.setFixedHeight(max_rows * 32 + 36)  # rows + header
        
        # Double-click to open in explorer
        inner_table.cellDoubleClicked.connect(
            lambda r, c, gs=group_sorted: self._on_ext_table_row_clicked(r, gs)
        )
        
        # Start hidden
        inner_table.setVisible(False)
        container_layout.addWidget(inner_table)
        
        # Click header to toggle expansion
        header.mousePressEvent = lambda event, ch=chevron, tbl=inner_table, e=ext: (
            self._toggle_ext_group(ch, tbl, e)
        )
        
        return container
    
    def _toggle_ext_group(self, chevron: QLabel, table: QTableWidget, ext: str):
        """Toggle expansion of an extension group.
        
        Args:
            chevron: The chevron label to rotate.
            table: The inner table to show/hide.
            ext: Extension name for tracking expanded state.
        """
        if ext in self._expanded_groups:
            # Collapse
            self._expanded_groups.discard(ext)
            table.setVisible(False)
            chevron.setText("▶")
        else:
            # Expand
            self._expanded_groups.add(ext)
            table.setVisible(True)
            chevron.setText("▼")
    
    def _on_ext_table_row_clicked(self, row: int, group_sorted: list):
        """Handle double-click on an extension inner table row.
        
        Args:
            row: Row index in the inner table.
            group_sorted: Sorted list of FileEntry objects in this group.
        """
        if 0 <= row < len(group_sorted):
            entry = group_sorted[row]
            try:
                open_in_explorer(entry.path)
            except Exception as e:
                print(f"[F-Analyzer] Could not open in explorer: {e}")
    
    # ── Mode Toggle ──────────────────────────────────────────────────
    
    def _on_mode_toggled(self, checked: bool):
        """Switch between 'By Size' and 'By Extension' views.
        
        Args:
            checked: True = By Extension mode, False = By Size mode.
        """
        if checked:
            self._content_stack.setCurrentIndex(1)
        else:
            self._content_stack.setCurrentIndex(0)
