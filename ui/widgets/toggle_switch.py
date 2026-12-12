"""
F-Analyzer — ToggleSwitch Widget

An animated toggle switch with left/right text labels.
The knob slides smoothly between positions using QPropertyAnimation.
"""
from PyQt6.QtWidgets import QWidget
from PyQt6.QtCore import (
    Qt, QPropertyAnimation, QEasingCurve, QSize, QRectF, pyqtSignal, pyqtProperty
)
from PyQt6.QtGui import QPainter, QColor, QFont, QPen, QBrush
from ui.theme import Colors, Fonts


class ToggleSwitch(QWidget):
    """
    Animated toggle switch with labelled left / right states.

    Emits ``toggled(bool)`` when the user clicks to change state.
    ``False`` = left position, ``True`` = right position.
    """

    # ------------------------------------------------------------------ #
    #  Signals
    # ------------------------------------------------------------------ #
    toggled = pyqtSignal(bool)  # False = left (e.g., CPU), True = right (e.g., GPU)

    # ------------------------------------------------------------------ #
    #  Layout constants
    # ------------------------------------------------------------------ #
    _WIDGET_WIDTH = 180
    _WIDGET_HEIGHT = 36
    _TRACK_HEIGHT = 24
    _TRACK_RADIUS = 12
    _KNOB_DIAMETER = 20
    _KNOB_MARGIN = 2            # Margin between knob and track edge

    # ------------------------------------------------------------------ #
    #  Construction
    # ------------------------------------------------------------------ #
    def __init__(
        self,
        left_label: str = "CPU",
        right_label: str = "GPU (CUDA)",
        parent=None,
    ):
        super().__init__(parent)
        self.setFixedSize(self._WIDGET_WIDTH, self._WIDGET_HEIGHT)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

        self._left_label = left_label
        self._right_label = right_label
        self._checked = False  # Current logical state

        # Track geometry (centred horizontally)
        self._track_width = 52
        self._track_x = (self._WIDGET_WIDTH - self._track_width) / 2
        self._track_y = (self._WIDGET_HEIGHT - self._TRACK_HEIGHT) / 2

        # Knob x-range
        self._knob_left_x = self._track_x + self._KNOB_MARGIN + self._KNOB_DIAMETER / 2
        self._knob_right_x = (
            self._track_x + self._track_width
            - self._KNOB_MARGIN - self._KNOB_DIAMETER / 2
        )

        # Animated knob position (centre-x of the knob circle)
        self.__knob_x: float = self._knob_left_x

        # Animation
        self._animation = QPropertyAnimation(self, b"_knob_x")
        self._animation.setDuration(250)
        self._animation.setEasingCurve(QEasingCurve.Type.InOutCubic)

    # ------------------------------------------------------------------ #
    #  Qt Property — animated knob position
    # ------------------------------------------------------------------ #
    def _get_knob_x(self) -> float:
        return self.__knob_x

    def _set_knob_x(self, value: float):
        self.__knob_x = value
        self.update()

    _knob_x = pyqtProperty(float, fget=_get_knob_x, fset=_set_knob_x)

    # ------------------------------------------------------------------ #
    #  Public API
    # ------------------------------------------------------------------ #
    def is_checked(self) -> bool:
        """Return ``True`` if the switch is in the right (checked) state."""
        return self._checked

    def set_checked(self, checked: bool):
        """
        Programmatically set the switch state with animation.

        Args:
            checked: ``True`` for right / ``False`` for left.
        """
        if checked == self._checked:
            return
        self._checked = checked
        self._animate_knob()
        self.toggled.emit(self._checked)

    # ------------------------------------------------------------------ #
    #  Internal helpers
    # ------------------------------------------------------------------ #
    def _animate_knob(self):
        """Start the knob slide animation toward the current state."""
        target = self._knob_right_x if self._checked else self._knob_left_x
        self._animation.stop()
        self._animation.setStartValue(self.__knob_x)
        self._animation.setEndValue(target)
        self._animation.start()

    # ------------------------------------------------------------------ #
    #  Mouse handling
    # ------------------------------------------------------------------ #
    def mousePressEvent(self, event):  # noqa: N802
        """Toggle the switch on any click within the widget."""
        if event.button() == Qt.MouseButton.LeftButton:
            self._checked = not self._checked
            self._animate_knob()
            self.toggled.emit(self._checked)

    # ------------------------------------------------------------------ #
    #  Size hints
    # ------------------------------------------------------------------ #
    def sizeHint(self) -> QSize:
        return QSize(self._WIDGET_WIDTH, self._WIDGET_HEIGHT)

    def minimumSizeHint(self) -> QSize:
        return QSize(self._WIDGET_WIDTH, self._WIDGET_HEIGHT)

    # ------------------------------------------------------------------ #
    #  Painting
    # ------------------------------------------------------------------ #
    def paintEvent(self, event):  # noqa: N802
        """Render track, knob, and side labels."""
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        # Determine label colours based on state
        left_color = QColor(Colors.GOLD_PRIMARY) if not self._checked else QColor(Colors.TEXT_MUTED)
        right_color = QColor(Colors.GOLD_PRIMARY) if self._checked else QColor(Colors.TEXT_MUTED)

        label_font = QFont(Fonts.FAMILY, Fonts.SMALL_SIZE, QFont.Weight.Bold)
        painter.setFont(label_font)

        # ---- Left label ---- #
        painter.setPen(left_color)
        left_rect = QRectF(0, 0, self._track_x - 6, self._WIDGET_HEIGHT)
        painter.drawText(
            left_rect,
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
            self._left_label,
        )

        # ---- Right label ---- #
        painter.setPen(right_color)
        right_x = self._track_x + self._track_width + 6
        right_rect = QRectF(right_x, 0, self._WIDGET_WIDTH - right_x, self._WIDGET_HEIGHT)
        painter.drawText(
            right_rect,
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            self._right_label,
        )

        # ---- Track (rounded rect) ---- #
        track_rect = QRectF(
            self._track_x, self._track_y,
            self._track_width, self._TRACK_HEIGHT,
        )
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(Colors.BG_HOVER))
        painter.drawRoundedRect(track_rect, self._TRACK_RADIUS, self._TRACK_RADIUS)

        # ---- Knob (gold circle) ---- #
        knob_y = self._WIDGET_HEIGHT / 2
        painter.setBrush(QColor(Colors.GOLD_PRIMARY))
        painter.drawEllipse(
            QRectF(
                self.__knob_x - self._KNOB_DIAMETER / 2,
                knob_y - self._KNOB_DIAMETER / 2,
                self._KNOB_DIAMETER,
                self._KNOB_DIAMETER,
            )
        )

        painter.end()
