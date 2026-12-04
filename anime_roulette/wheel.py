import math
import random
from PySide6.QtCore import Qt, QTimer, QRectF, QPointF, Signal
from PySide6.QtGui import QPainter, QPen, QBrush, QFont, QColor, QConicalGradient, QPixmap, QPainterPath
from PySide6.QtWidgets import QWidget


class WheelWidget(QWidget):
    clicked = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(360, 360)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setCursor(Qt.PointingHandCursor)
        self.items = []
        self.angle = 0.0
        self.spinning = False
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._steps = 0
        self._total_steps = 0
        self._speed = 0.0
        self._on_finished = None
        self._winner_index = None
        self.center_image = QPixmap()
        self._palette = ["#7c4dff", "#00bcd4", "#e05aa5", "#526dff",
                         "#00a896", "#b45cff", "#e78b45", "#3978c5"]

    def set_items(self, items):
        self.items = list(items)
        self._winner_index = None
        self.update()

    def set_palette(self, colors):
        if colors:
            self._palette = list(colors)
            self.update()

    def set_center_image(self, path):
        self.center_image = QPixmap(path) if path else QPixmap()
        self.update()

    def spin(self, on_finished):
        if not self.items or self.spinning:
            return
        self.spinning = True
        self._on_finished = on_finished
        self._steps = 0
        self._total_steps = random.randint(100, 145)
        self._speed = random.uniform(19.0, 25.0)
        self._winner_index = random.randrange(len(self.items))
        self._timer.start(16)
        self.update()

    def _tick(self):
        self._steps += 1
        progress = self._steps / self._total_steps
        ease = (1 - progress) ** 2
        self.angle = (self.angle + self._speed * ease + 0.25) % 360
        if self._steps >= self._total_steps:
            self._timer.stop()
            segment = 360 / len(self.items)
            self.angle = (270 - (self._winner_index + 0.5) * segment) % 360
            winner = self.items[self._winner_index]
            self.spinning = False
            self.update()
            if self._on_finished:
                self._on_finished(winner)
            return
        self.update()

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton and self.items and not self.spinning:
            self.clicked.emit()
        super().mousePressEvent(event)

    def _wheel_color(self, index):
        return QColor(self._palette[index % len(self._palette)])

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        side = min(self.width(), self.height()) - 28
        rect = QRectF((self.width()-side)/2, (self.height()-side)/2, side, side)
        center = rect.center()
        radius = side / 2

        if not self.items:
            p.setPen(QPen(QColor("#aeb2ca"), 2))
            p.setBrush(QColor(30, 32, 48, 80))
            p.drawEllipse(rect)
            p.setPen(QColor("#ffffff"))
            p.setFont(QFont("Sans Serif", 14, QFont.Bold))
            p.drawText(rect.adjusted(30, 30, -30, -30), Qt.AlignCenter,
                       "Import an anime list\nto fill the wheel")
        else:
            count = len(self.items)
            segment = 360 / count
            p.save()
            p.setPen(Qt.NoPen)
            if count > 180:
                # A conical gradient avoids thousands of expensive pie/text draws.
                gradient = QConicalGradient(center, -self.angle)
                stops = min(count, 240)
                for i in range(stops + 1):
                    pos = i / stops
                    gradient.setColorAt(pos, self._wheel_color(round(pos * count)))
                p.setBrush(QBrush(gradient))
                p.drawEllipse(rect)
            else:
                for i in range(count):
                    start = int((self.angle + i * segment) * 16)
                    span = int(segment * 16) + 1
                    p.setBrush(self._wheel_color(i))
                    p.drawPie(rect, start, span)
            p.restore()

            # Labels are intentionally omitted for large lists: they become noise.
            if count <= 32:
                p.save()
                p.translate(center)
                for i, item in enumerate(self.items):
                    p.save()
                    p.rotate(-(self.angle + (i + 0.5) * segment))
                    p.setPen(QColor("#ffffff"))
                    p.setFont(QFont("Sans Serif", 8 if count > 18 else 9, QFont.Bold))
                    title = item.get("title", "Unknown anime")
                    max_chars = 15 if count > 18 else 23
                    if len(title) > max_chars:
                        title = title[:max_chars - 1] + "…"
                    p.drawText(QRectF(26, -11, radius - 36, 22),
                               Qt.AlignLeft | Qt.AlignVCenter, title)
                    p.restore()
                p.restore()

            # A very subtle center hub and clean outline keep the wheel distinct
            # without adding a square panel behind it.
            p.setPen(QPen(QColor(255, 255, 255, 190), 2))
            p.setBrush(QColor(20, 22, 36, 110))
            p.drawEllipse(center, 25 if not self.center_image.isNull() else 13,
                          25 if not self.center_image.isNull() else 13)
            if not self.center_image.isNull():
                p.save()
                clip = QRectF(center.x()-22, center.y()-22, 44, 44)
                path = QPainterPath()
                path.addEllipse(clip)
                p.setClipPath(path)
                scaled = self.center_image.scaled(44, 44, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
                p.drawPixmap(clip.toRect(), scaled)
                p.restore()
            p.setPen(QPen(QColor(255, 255, 255, 210), 2.5))
            p.setBrush(Qt.NoBrush)
            p.drawEllipse(rect)
            p.setPen(QColor("#ffffff"))
            p.setFont(QFont("Sans Serif", 10, QFont.Bold))
            p.drawText(QRectF(center.x()-65, center.y()+22, 130, 24),
                       Qt.AlignCenter, f"{count:,} ANIME")

        # Pointer sits just outside the wheel edge.
        p.setPen(QPen(QColor(20, 20, 28, 220), 1))
        p.setBrush(QColor("#ffffff"))
        p.drawPolygon([
            QPointF(center.x(), center.y() - radius - 8),
            QPointF(center.x() - 12, center.y() - radius + 16),
            QPointF(center.x() + 12, center.y() - radius + 16),
        ])
        p.end()
