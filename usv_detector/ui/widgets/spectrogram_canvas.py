"""Spectrogram display + Call box overlay widget (ARCHITECTURE-5.md Section 7,
"Screen 4: Review").

Rendered with plain ``QPainter``/``QImage`` rather than matplotlib —
Appendix A's technology stack lists PySide6 as the only GUI dependency.

Mouse interactions:
    - Click near a box: select it.
    - Click empty space: deselect.
    - Drag (while in draw mode): rubber-band a new box.

Keyboard shortcuts on the selected call (handled here; ``Ctrl+Z``/
``Ctrl+Y``/``Ctrl+S`` are window-level and live on
``ui.main_window.MainWindow`` instead, since they don't need a selection):
    - ``A``: accept selected call
    - ``R``: reject selected call
    - ``D``: toggle draw mode
    - ``Delete``: delete selected call
"""

from __future__ import annotations

from uuid import UUID

import numpy as np
import numpy.typing as npt
from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import (
    QColor,
    QImage,
    QKeyEvent,
    QMouseEvent,
    QPainter,
    QPaintEvent,
    QPen,
)
from PySide6.QtWidgets import QWidget

from usv_detector.domain.entities import Call
from usv_detector.domain.enums import AcceptState
from usv_detector.ui.colormap import magnitude_to_rgb

_ACCEPT_STATE_COLORS: dict[AcceptState, QColor] = {
    AcceptState.ACCEPTED: QColor(80, 220, 100),
    AcceptState.REJECTED: QColor(230, 70, 70),
    AcceptState.UNREVIEWED: QColor(240, 200, 60),
}
_SELECTED_PEN_WIDTH = 3
_UNSELECTED_PEN_WIDTH = 1
_HIT_TEST_MARGIN_PX = 6.0


class SpectrogramCanvas(QWidget):
    """Displays one recording's spectrogram with Call boxes overlaid.

    All editing signals go *out* to the owning window (``MainWindow``),
    which is responsible for calling ``ReviewController`` and then pushing
    updated data back in via ``set_calls``/``set_spectrogram`` — this
    widget holds no database reference itself.
    """

    call_selected = Signal(object)  # emits Optional[UUID]
    accept_requested = Signal(object)  # emits UUID
    reject_requested = Signal(object)  # emits UUID
    delete_requested = Signal(object)  # emits UUID
    draw_requested = Signal(float, float, float, float)  # time_start, time_end, freq_min, freq_max
    draw_mode_toggled = Signal(bool)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setMinimumSize(400, 300)

        self._freqs: npt.NDArray[np.float64] = np.array([0.0, 1.0])
        self._times: npt.NDArray[np.float64] = np.array([0.0, 1.0])
        self._image: QImage | None = None
        self._calls: list[Call] = []
        self._selected_call_id: UUID | None = None
        self._draw_mode = False
        self._drag_start_widget: QPointF | None = None
        self._drag_current_widget: QPointF | None = None

    # --- data in ------------------------------------------------------

    def set_spectrogram(
        self, freqs: npt.NDArray[np.float64], times: npt.NDArray[np.float64], magnitude: npt.NDArray[np.float64]
    ) -> None:
        """Replace the displayed spectrogram. ``magnitude`` has shape
        ``(len(freqs), len(times))`` (freq axis first), matching
        ``audio.spectrogram.SpectrogramResult``."""
        self._freqs = freqs
        self._times = times
        rgb = magnitude_to_rgb(magnitude)
        # QImage does not copy the buffer by default; .copy() detaches it
        # from the numpy array so it stays valid after this method returns.
        height, width, _ = rgb.shape
        contiguous = np.ascontiguousarray(rgb)
        image = QImage(contiguous.data, width, height, 3 * width, QImage.Format.Format_RGB888)
        self._image = image.copy()
        self.update()

    def set_calls(self, calls: list[Call]) -> None:
        """Replace the overlaid Call boxes (call this after every edit)."""
        self._calls = calls
        if self._selected_call_id is not None and not any(
            c.id == self._selected_call_id for c in calls
        ):
            self._selected_call_id = None
            self.call_selected.emit(None)
        self.update()

    def set_draw_mode(self, enabled: bool) -> None:
        self._draw_mode = enabled
        self.setCursor(Qt.CursorShape.CrossCursor if enabled else Qt.CursorShape.ArrowCursor)
        self.update()

    @property
    def selected_call_id(self) -> UUID | None:
        return self._selected_call_id

    # --- coordinate mapping -------------------------------------------

    def _time_range(self) -> tuple[float, float]:
        return float(self._times.min()), float(self._times.max())

    def _freq_range(self) -> tuple[float, float]:
        return float(self._freqs.min()), float(self._freqs.max())

    def _data_to_widget(self, time_s: float, freq_hz: float) -> QPointF:
        t_min, t_max = self._time_range()
        f_min, f_max = self._freq_range()
        t_span = max(t_max - t_min, 1e-12)
        f_span = max(f_max - f_min, 1e-12)
        x = (time_s - t_min) / t_span * self.width()
        # Frequency increases upward on screen, opposite to pixel-y growth.
        y = (1.0 - (freq_hz - f_min) / f_span) * self.height()
        return QPointF(x, y)

    def _widget_to_data(self, point: QPointF) -> tuple[float, float]:
        t_min, t_max = self._time_range()
        f_min, f_max = self._freq_range()
        time_s = t_min + (point.x() / max(self.width(), 1)) * (t_max - t_min)
        freq_hz = f_min + (1.0 - point.y() / max(self.height(), 1)) * (f_max - f_min)
        return time_s, freq_hz

    def _call_rect_widget(self, call: Call) -> QRectF:
        top_left = self._data_to_widget(call.time_start_s, call.freq_max_hz)
        bottom_right = self._data_to_widget(call.time_end_s, call.freq_min_hz)
        return QRectF(top_left, bottom_right)

    # --- painting -------------------------------------------------

    def paintEvent(self, event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor(20, 20, 20))

        if self._image is not None:
            painter.drawImage(self.rect(), self._image)

        for call in self._calls:
            rect = self._call_rect_widget(call)
            is_selected = call.id == self._selected_call_id
            color = _ACCEPT_STATE_COLORS[call.accept_state]
            pen = QPen(color)
            pen.setWidth(_SELECTED_PEN_WIDTH if is_selected else _UNSELECTED_PEN_WIDTH)
            painter.setPen(pen)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRect(rect)

        if self._draw_mode and self._drag_start_widget is not None and self._drag_current_widget is not None:
            rubber_band = QRectF(self._drag_start_widget, self._drag_current_widget).normalized()
            pen = QPen(QColor(255, 255, 255))
            pen.setStyle(Qt.PenStyle.DashLine)
            painter.setPen(pen)
            painter.drawRect(rubber_band)

        painter.end()

    # --- mouse interaction -------------------------------------------------

    def mousePressEvent(self, event: QMouseEvent) -> None:
        self.setFocus(Qt.FocusReason.MouseFocusReason)
        position = event.position()

        if self._draw_mode:
            self._drag_start_widget = position
            self._drag_current_widget = position
            self.update()
            return

        hit_call = self._hit_test(position)
        self._selected_call_id = hit_call.id if hit_call is not None else None
        self.call_selected.emit(self._selected_call_id)
        self.update()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self._draw_mode and self._drag_start_widget is not None:
            self._drag_current_widget = event.position()
            self.update()

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if self._draw_mode and self._drag_start_widget is not None and self._drag_current_widget is not None:
            start_time, start_freq = self._widget_to_data(self._drag_start_widget)
            end_time, end_freq = self._widget_to_data(self._drag_current_widget)
            time_start_s, time_end_s = sorted((start_time, end_time))
            freq_min_hz, freq_max_hz = sorted((start_freq, end_freq))
            self._drag_start_widget = None
            self._drag_current_widget = None
            self.update()
            if time_end_s > time_start_s and freq_max_hz > freq_min_hz:
                self.draw_requested.emit(time_start_s, time_end_s, freq_min_hz, freq_max_hz)

    def _hit_test(self, position: QPointF) -> Call | None:
        """Find the topmost call whose box (expanded by a small margin,
        for easier clicking) contains ``position``."""
        for call in reversed(self._calls):
            rect = self._call_rect_widget(call).adjusted(
                -_HIT_TEST_MARGIN_PX, -_HIT_TEST_MARGIN_PX, _HIT_TEST_MARGIN_PX, _HIT_TEST_MARGIN_PX
            )
            if rect.contains(position):
                return call
        return None

    # --- keyboard interaction -------------------------------------------------

    def keyPressEvent(self, event: QKeyEvent) -> None:
        key = event.key()

        if key == Qt.Key.Key_D and event.modifiers() == Qt.KeyboardModifier.NoModifier:
            self.set_draw_mode(not self._draw_mode)
            self.draw_mode_toggled.emit(self._draw_mode)
            return

        if self._selected_call_id is None:
            super().keyPressEvent(event)
            return

        if key == Qt.Key.Key_A and event.modifiers() == Qt.KeyboardModifier.NoModifier:
            self.accept_requested.emit(self._selected_call_id)
        elif key == Qt.Key.Key_R and event.modifiers() == Qt.KeyboardModifier.NoModifier:
            self.reject_requested.emit(self._selected_call_id)
        elif key == Qt.Key.Key_Delete:
            self.delete_requested.emit(self._selected_call_id)
        else:
            super().keyPressEvent(event)
