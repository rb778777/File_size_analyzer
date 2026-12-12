"""
F-Analyzer — ProgressRing Widget

A custom QPainter-rendered circular progress ring with smooth animation.
Displays a percentage in the center and a status text (e.g., current path)
below the ring. Uses QPropertyAnimation for fluid transitions.
"""
import math
from PyQt6.QtWidgets import QWidget
from PyQt6.QtCore import (
    Qt, QPropertyAnimation, QEasingCurve, QRectF, pyqtProperty, QSize
)
from PyQt6.QtGui import (
    QPainter, QPen, QColor, QFont, QConicalGradient, QFontMetrics
)
from ui.theme import Colors, Fonts


class ProgressRing(QWidget):
    """
    Circular progress ring with animated transitions.

    Renders a dark grey background track with a gold gradient arc on top.
    The percentage is drawn in the center, and a status text line sits
    below the ring.
    """

    # ------------------------------------------------------------------ #
    #  Constants
    # ------------------------------------------------------------------ #
    _RING_DIAMETER = 220         # Outer diameter of the ring (px)
    _TRACK_WIDTH = 14            # Pen thickness for both track and arc
    _MIN_WIDTH = 300
    _MIN_HEIGHT = 350            # Ring + space for status text

    # ------------------------------------------------------------------ #
    #  Construction
    # ------------------------------------------------------------------ #
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(self._MIN_WIDTH, self._MIN_HEIGHT)

        # Internal state
        self.__progress: float = 0.0   # 0.0 – 100.0
        self._status_text: str = ""    # Path / status shown below ring

        # Animation for smooth progress changes
        self._animation = QPropertyAnimation(self, b"_progress")
        self._animation.setDuration(600)  # ms
        self._animation.setEasingCurve(QEasingCurve.Type.OutCubic)

    # ------------------------------------------------------------------ #
    #  Qt Property — animated float progress
    # ------------------------------------------------------------------ #
    def _get_progress(self) -> float:
        """Getter for the animated _progress property."""
        return self.__progress

    def _set_progress(self, value: float):
        """Setter for the animated _progress property; triggers repaint."""
        self.__progress = value
        self.update()  # schedule repaint

    # Expose as a Qt property so QPropertyAnimation can drive it.
    _progress = pyqtProperty(float, fget=_get_progress, fset=_set_progress)

    # ------------------------------------------------------------------ #
    #  Public API
    # ------------------------------------------------------------------ #
    def set_progress(self, value: int):
        """
        Animate from the current progress to *value* (clamped 0–100).

        Args:
            value: Target progress percentage (0–100).
        """
        value = max(0, min(100, value))
        self._animation.stop()
        self._animation.setStartValue(self.__progress)
        self._animation.setEndValue(float(value))
        self._animation.start()

    def set_status_text(self, text: str):
        """
        Update the path / status string displayed below the ring.

        Args:
            text: Descriptive text (will be ellipsized if too wide).
        """
        self._status_text = text
        self.update()

    def reset(self):
        """Reset progress to 0 % immediately (no animation)."""
        self._animation.stop()
        self.__progress = 0.0
        self._status_text = ""
        self.update()

    # ------------------------------------------------------------------ #
    #  Size hint
    # ------------------------------------------------------------------ #
    def sizeHint(self) -> QSize:
        return QSize(self._MIN_WIDTH, self._MIN_HEIGHT)

    # ------------------------------------------------------------------ #
    #  Painting
    # ------------------------------------------------------------------ #
    def paintEvent(self, event):  # noqa: N802 — Qt naming convention
        """Render the progress ring, percentage text, and status line."""
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        w = self.width()
        h = self.height()

        # ---- Geometry ---- #
        ring_size = min(self._RING_DIAMETER, w - 40, h - 80)
        half_pen = self._TRACK_WIDTH / 2
        ring_rect = QRectF(
            (w - ring_size) / 2 + half_pen,
            20 + half_pen,
            ring_size - self._TRACK_WIDTH,
            ring_size - self._TRACK_WIDTH,
        )
        center_x = ring_rect.center().x()
        center_y = ring_rect.center().y()

        # ---- 1. Background track (full circle) ---- #
        track_pen = QPen(QColor(Colors.BORDER_LIGHT), self._TRACK_WIDTH)
        track_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(track_pen)
        painter.drawArc(ring_rect, 0, 360 * 16)

        # ---- 2. Gold progress arc ---- #
        if self.__progress > 0:
            # Conical gradient: rotates around center
            gradient = QConicalGradient(center_x, center_y, 90)
            gradient.setColorAt(0.0, QColor(Colors.GOLD_PRIMARY))
            gradient.setColorAt(1.0, QColor(Colors.GOLD_DARK))

            arc_pen = QPen()
            arc_pen.setWidthF(self._TRACK_WIDTH)
            arc_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            arc_pen.setBrush(gradient)
            painter.setPen(arc_pen)

            # Qt arcs: angles in 1/16th of a degree.
            # Start at 12 o'clock = 90° in Qt coords.
            start_angle = 90 * 16
            # Sweep clockwise → negative span
            span_angle = -int(self.__progress / 100.0 * 360 * 16)
            painter.drawArc(ring_rect, start_angle, span_angle)

        # ---- 3. Percentage text (center of ring) ---- #
        pct_text = f"{int(self.__progress)}%"
        pct_font = QFont(Fonts.FAMILY, 36, QFont.Weight.Bold)
        painter.setFont(pct_font)
        painter.setPen(QColor(Colors.GOLD_PRIMARY))
        # Draw centred inside the ring rect
        painter.drawText(ring_rect, Qt.AlignmentFlag.AlignCenter, pct_text)

        # ---- 4. Status text below ring ---- #
        if self._status_text:
            status_font = QFont(Fonts.FAMILY, Fonts.SMALL_SIZE)
            painter.setFont(status_font)
            painter.setPen(QColor(Colors.TEXT_SECONDARY))

            text_y = ring_rect.bottom() + self._TRACK_WIDTH + 24
            max_text_width = w - 40
            fm = QFontMetrics(status_font)
            elided = fm.elidedText(
                self._status_text, Qt.TextElideMode.ElideMiddle, max_text_width
            )
            text_rect = QRectF(20, text_y, w - 40, 30)
            painter.drawText(
                text_rect, Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop, elided
            )

        painter.end()
