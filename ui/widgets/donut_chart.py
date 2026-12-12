"""
F-Analyzer — DonutChart Widget

An interactive donut/pie chart rendered with QPainter.
Segments enlarge on hover, display tooltips, and emit signals on click.
"""
import math
from PyQt6.QtWidgets import QWidget, QToolTip
from PyQt6.QtCore import (
    Qt, QRectF, QPointF, QSize, pyqtSignal
)
from PyQt6.QtGui import (
    QPainter, QPen, QColor, QFont, QFontMetrics, QBrush, QPainterPath
)
from ui.theme import Colors, Fonts


class DonutChart(QWidget):
    """
    Interactive donut chart with hover effects and click signals.

    Each segment is drawn as a thick arc.  Hovering a segment enlarges it
    slightly and shows a tooltip; clicking emits ``segment_clicked(int)``.
    """

    # ------------------------------------------------------------------ #
    #  Signals
    # ------------------------------------------------------------------ #
    segment_clicked = pyqtSignal(int)  # Emitted with segment index on click

    # ------------------------------------------------------------------ #
    #  Constants
    # ------------------------------------------------------------------ #
    _ARC_THICKNESS = 40          # Donut wall thickness (px)
    _HOVER_EXTRA = 4             # Extra radius on hover (px)
    _GAP_DEGREES = 1.5           # Gap between segments (degrees)
    _MIN_SIZE = 280

    # ------------------------------------------------------------------ #
    #  Construction
    # ------------------------------------------------------------------ #
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(self._MIN_SIZE, self._MIN_SIZE)
        self.setMouseTracking(True)  # Receive hover events without pressing

        # Data: list of (label, value, color_hex)
        self._segments: list[tuple[str, float, str]] = []
        # Precomputed angles: list of (start_angle_deg, span_deg)
        self._angles: list[tuple[float, float]] = []
        # Index of the hovered segment (-1 = none)
        self._hovered: int = -1
        # Center text
        self._center_title: str = ""
        self._center_subtitle: str = ""

    # ------------------------------------------------------------------ #
    #  Public API
    # ------------------------------------------------------------------ #
    def set_data(self, segments: list[tuple[str, float, str]]):
        """
        Set the chart data.

        Args:
            segments: List of ``(label, value, color_hex)`` tuples.
                      Values are treated as proportions of total.
        """
        self._segments = list(segments)
        self._compute_angles()
        self._hovered = -1
        self.update()

    def set_center_text(self, title: str, subtitle: str):
        """
        Set the two-line text displayed in the donut's centre.

        Args:
            title:    Large primary line (e.g., total size).
            subtitle: Smaller secondary line (e.g., "Total").
        """
        self._center_title = title
        self._center_subtitle = subtitle
        self.update()

    # ------------------------------------------------------------------ #
    #  Angle pre-computation
    # ------------------------------------------------------------------ #
    def _compute_angles(self):
        """Pre-compute start angle and span for each segment."""
        total = sum(v for _, v, _ in self._segments)
        self._angles.clear()
        if total <= 0:
            return

        n = len(self._segments)
        total_gap = self._GAP_DEGREES * n  # Total degrees consumed by gaps
        available = 360.0 - total_gap       # Degrees available for arcs

        current_angle = 90.0  # Start at 12 o'clock
        for _, value, _ in self._segments:
            span = (value / total) * available
            self._angles.append((current_angle, span))
            # Advance by span + gap
            current_angle -= (span + self._GAP_DEGREES)  # Clockwise = negative

    # ------------------------------------------------------------------ #
    #  Hit-testing
    # ------------------------------------------------------------------ #
    def _segment_at(self, pos: QPointF) -> int:
        """
        Return the index of the segment under *pos*, or -1 if none.

        Uses polar-coordinate math from the widget centre.
        """
        if not self._angles:
            return -1

        w = self.width()
        h = self.height()
        cx, cy = w / 2, h / 2

        dx = pos.x() - cx
        dy = pos.y() - cy
        dist = math.hypot(dx, dy)

        # Check the point is within the donut annulus
        chart_size = min(w, h) - 20
        outer_r = chart_size / 2
        inner_r = outer_r - self._ARC_THICKNESS
        if dist < inner_r - self._HOVER_EXTRA or dist > outer_r + self._HOVER_EXTRA:
            return -1

        # Compute angle of click (Qt convention: 0° = 3 o'clock, CCW positive)
        angle_rad = math.atan2(-dy, dx)  # Y inverted in screen coords
        angle_deg = math.degrees(angle_rad)
        if angle_deg < 0:
            angle_deg += 360

        # Test each segment
        for idx, (start, span) in enumerate(self._angles):
            # Normalize start into [0, 360)
            s = start % 360
            # Span is drawn clockwise (negative in Qt), so the segment
            # covers from s down to s - span.
            end = s - span
            # Normalize
            if end < 0:
                # Segment wraps around 0°
                if angle_deg <= s and angle_deg >= 0:
                    return idx
                if angle_deg >= (360 + end):
                    return idx
            else:
                if end <= angle_deg <= s:
                    return idx

        return -1

    # ------------------------------------------------------------------ #
    #  Mouse events
    # ------------------------------------------------------------------ #
    def mouseMoveEvent(self, event):  # noqa: N802
        """Track hover to highlight segments and show tooltips."""
        idx = self._segment_at(QPointF(event.position()))
        if idx != self._hovered:
            self._hovered = idx
            self.update()

        # Show tooltip for hovered segment
        if idx >= 0 and idx < len(self._segments):
            label, value, _ = self._segments[idx]
            total = sum(v for _, v, _ in self._segments)
            pct = (value / total * 100) if total else 0
            QToolTip.showText(
                event.globalPosition().toPoint(),
                f"{label}\n{value:,.1f}  ({pct:.1f}%)",
                self,
            )
        else:
            QToolTip.hideText()

    def mousePressEvent(self, event):  # noqa: N802
        """Emit segment_clicked when a segment is clicked."""
        if event.button() == Qt.MouseButton.LeftButton:
            idx = self._segment_at(QPointF(event.position()))
            if idx >= 0:
                self.segment_clicked.emit(idx)

    def leaveEvent(self, event):  # noqa: N802
        """Clear hover when cursor leaves the widget."""
        self._hovered = -1
        self.update()

    # ------------------------------------------------------------------ #
    #  Size hint
    # ------------------------------------------------------------------ #
    def sizeHint(self) -> QSize:
        return QSize(self._MIN_SIZE, self._MIN_SIZE)

    # ------------------------------------------------------------------ #
    #  Painting
    # ------------------------------------------------------------------ #
    def paintEvent(self, event):  # noqa: N802
        """Render the donut chart with hover enlargement and center text."""
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        w = self.width()
        h = self.height()

        # Base chart rect (square, centred)
        chart_size = min(w, h) - 20  # 10px margin on each side
        base_rect = QRectF(
            (w - chart_size) / 2,
            (h - chart_size) / 2,
            chart_size,
            chart_size,
        )

        # ---- Draw each segment ---- #
        for idx, (start_deg, span_deg) in enumerate(self._angles):
            if idx >= len(self._segments):
                break
            _, _, color_hex = self._segments[idx]

            # Determine the rect — enlarge slightly on hover
            if idx == self._hovered:
                inflate = self._HOVER_EXTRA
                rect = base_rect.adjusted(-inflate, -inflate, inflate, inflate)
            else:
                rect = base_rect

            # Configure pen (thick arc, no fill)
            pen = QPen(QColor(color_hex), self._ARC_THICKNESS)
            pen.setCapStyle(Qt.PenCapStyle.FlatCap)
            painter.setPen(pen)
            painter.setBrush(Qt.BrushStyle.NoBrush)

            # Qt drawArc uses 1/16° units; clockwise = negative span
            qt_start = int(start_deg * 16)
            qt_span = -int(span_deg * 16)
            painter.drawArc(rect, qt_start, qt_span)

        # ---- Center text ---- #
        if self._center_title or self._center_subtitle:
            # Title (large, gold)
            if self._center_title:
                title_font = QFont(Fonts.FAMILY, Fonts.HEADING_SIZE, QFont.Weight.Bold)
                painter.setFont(title_font)
                painter.setPen(QColor(Colors.GOLD_PRIMARY))
                title_rect = QRectF(
                    base_rect.left(), base_rect.center().y() - 30,
                    base_rect.width(), 36,
                )
                painter.drawText(
                    title_rect,
                    Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignBottom,
                    self._center_title,
                )

            # Subtitle (smaller, muted)
            if self._center_subtitle:
                sub_font = QFont(Fonts.FAMILY, Fonts.SMALL_SIZE)
                painter.setFont(sub_font)
                painter.setPen(QColor(Colors.TEXT_SECONDARY))
                sub_rect = QRectF(
                    base_rect.left(), base_rect.center().y() + 6,
                    base_rect.width(), 24,
                )
                painter.drawText(
                    sub_rect,
                    Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop,
                    self._center_subtitle,
                )

        painter.end()
