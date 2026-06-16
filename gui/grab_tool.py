# -*- coding: utf-8 -*-
"""
按键抓抓 - 辅助工具

对标按键精灵的"按键抓抓"辅助工具，支持截图、取色、区域抓取、
图像截取和实时取色等功能。
"""

import sys
import os
from io import BytesIO

from PyQt6.QtWidgets import (
    QDialog,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QGroupBox,
    QListWidget,
    QListWidgetItem,
    QFileDialog,
    QApplication,
    QMessageBox,
    QSizePolicy,
)
from PyQt6.QtCore import Qt, QTimer, QRect, QPoint, pyqtSignal
from PyQt6.QtGui import (
    QPixmap,
    QImage,
    QPainter,
    QPen,
    QColor,
    QClipboard,
    QCursor,
)

try:
    from PIL import ImageGrab
    HAS_PIL = True
except ImportError:
    HAS_PIL = False

try:
    import pyautogui
    HAS_PYAUTOGUI = True
except ImportError:
    HAS_PYAUTOGUI = False


# ---------------------------------------------------------------------------
# 辅助函数
# ---------------------------------------------------------------------------

def capture_screen():
    """截取整个屏幕，返回 QPixmap。优先使用 PIL.ImageGrab，降级到 pyautogui。"""
    if HAS_PIL:
        img = ImageGrab.grab()
        data = BytesIO()
        img.save(data, format="PNG")
        data.seek(0)
        qimg = QImage()
        qimg.loadFromData(data.read())
        return QPixmap.fromImage(qimg)
    elif HAS_PYAUTOGUI:
        img = pyautogui.screenshot()
        data = BytesIO()
        img.save(data, format="PNG")
        data.seek(0)
        qimg = QImage()
        qimg.loadFromData(data.read())
        return QPixmap.fromImage(qimg)
    else:
        raise RuntimeError(
            "需要安装 Pillow 或 pyautogui 才能使用截图功能。\n"
            "请运行: pip install Pillow"
        )


def get_pixel_color(x, y):
    """获取屏幕上指定坐标的颜色，返回 (r, g, b) 元组。"""
    if HAS_PIL:
        img = ImageGrab.grab(bbox=(x, y, x + 1, y + 1))
        return img.getpixel((0, 0))[:3]
    elif HAS_PYAUTOGUI:
        r, g, b = pyautogui.pixel(x, y)
        return (r, g, b)
    else:
        raise RuntimeError(
            "需要安装 Pillow 或 pyautogui 才能使用取色功能。\n"
            "请运行: pip install Pillow"
        )


def rgb_to_hex(r, g, b):
    """将 RGB 分量转换为十六进制颜色字符串 #RRGGBB。"""
    return f"#{r:02X}{g:02X}{b:02X}"


# ---------------------------------------------------------------------------
# 截图显示标签（支持鼠标交互）
# ---------------------------------------------------------------------------

class ScreenshotLabel(QLabel):
    """可交互的截图显示标签，支持点击取色和拖动框选区域。"""

    # 信号：点击取色 (x, y, r, g, b)
    color_picked = pyqtSignal(int, int, int, int, int)
    # 信号：区域选择完成 (x1, y1, x2, y2)
    region_selected = pyqtSignal(int, int, int, int)
    # 信号：鼠标在截图上移动 (x, y)
    mouse_moved = pyqtSignal(int, int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._pixmap: QPixmap | None = None
        self._scaled_pixmap: QPixmap | None = None
        self._mode = "pick"  # "pick" | "region" | "crop"
        self._drag_start: QPoint | None = None
        self._drag_end: QPoint | None = None
        self._dragging = False
        self._scale_x = 1.0
        self._scale_y = 1.0
        self._offset_x = 0
        self._offset_y = 0

        self.setMinimumSize(400, 300)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setStyleSheet("background-color: #2b2b2b; border: 1px solid #555;")
        self.setText("请点击「截取屏幕」按钮获取截图")
        self.setMouseTracking(True)

    # ---- 公共方法 ----

    def setScreenshot(self, pixmap: QPixmap):
        """设置截图并自适应缩放显示。"""
        self._pixmap = pixmap
        self._drag_start = None
        self._drag_end = None
        self._dragging = False
        self._update_scaled()

    def screenshot(self) -> QPixmap | None:
        return self._pixmap

    def setMode(self, mode: str):
        """设置交互模式：'pick'(取色), 'region'(区域抓取), 'crop'(图像截取)。"""
        self._mode = mode
        self._drag_start = None
        self._drag_end = None
        self._dragging = False
        self._repaint()

    def mode(self) -> str:
        return self._mode

    def getSelectedRegion(self) -> tuple | None:
        """返回选中的区域 (x1, y1, x2, y2)，基于原始截图坐标。"""
        if self._drag_start is None or self._drag_end is None:
            return None
        x1 = min(self._drag_start.x(), self._drag_end.x())
        y1 = min(self._drag_start.y(), self._drag_end.y())
        x2 = max(self._drag_start.x(), self._drag_end.x())
        y2 = max(self._drag_start.y(), self._drag_end.y())
        return (x1, y1, x2, y2)

    def getCroppedPixmap(self) -> QPixmap | None:
        """返回选中区域的 QPixmap（基于原始截图坐标）。"""
        region = self.getSelectedRegion()
        if region is None or self._pixmap is None:
            return None
        x1, y1, x2, y2 = region
        return self._pixmap.copy(x1, y1, x2 - x1, y2 - y1)

    # ---- 内部方法 ----

    def _update_scaled(self):
        """根据可用空间缩放截图。"""
        if self._pixmap is None:
            self.clear()
            self.setText("请点击「截取屏幕」按钮获取截图")
            return
        available_w = max(self.width(), 400)
        available_h = max(self.height(), 300)
        orig_w = self._pixmap.width()
        orig_h = self._pixmap.height()
        scale = min(available_w / orig_w, available_h / orig_h, 1.0)
        new_w = int(orig_w * scale)
        new_h = int(orig_h * scale)
        self._scaled_pixmap = self._pixmap.scaled(
            new_w, new_h,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        self._scale_x = orig_w / new_w if new_w > 0 else 1.0
        self._scale_y = orig_h / new_h if new_h > 0 else 1.0
        # 计算偏移量（居中显示）
        self._offset_x = (self.width() - new_w) // 2
        self._offset_y = (self.height() - new_h) // 2
        self._repaint()

    def _repaint(self):
        """重绘截图和选区。"""
        if self._scaled_pixmap is None:
            return
        canvas = QPixmap(self._scaled_pixmap.size())
        canvas.fill(Qt.GlobalColor.transparent)
        painter = QPainter(canvas)
        painter.drawPixmap(0, 0, self._scaled_pixmap)

        # 绘制选区矩形
        if self._drag_start is not None and self._drag_end is not None:
            x1 = min(self._drag_start.x(), self._drag_end.x())
            y1 = min(self._drag_start.y(), self._drag_end.y())
            x2 = max(self._drag_start.x(), self._drag_end.x())
            y2 = max(self._drag_start.y(), self._drag_end.y())
            rect = QRect(x1, y1, x2 - x1, y2 - y1)

            # 半透明遮罩（选区外部）
            painter.setBrush(QColor(0, 0, 0, 80))
            painter.setPen(Qt.PenStyle.NoPen)
            full = QRect(0, 0, canvas.width(), canvas.height())
            painter.drawRect(full)
            painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceOut)
            painter.drawRect(rect)
            painter.setCompositionMode(QPainter.CompositionMode.CompositionMode.SourceOver)

            # 选区边框
            pen = QPen(QColor(0, 255, 0), 2, Qt.PenStyle.DashLine)
            painter.setPen(pen)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRect(rect)

            # 尺寸标注
            painter.setPen(QPen(QColor(255, 255, 0)))
            font = painter.font()
            font.setPointSize(10)
            painter.setFont(font)
            w = x2 - x1
            h = y2 - y1
            text = f"{w} x {h}"
            painter.drawText(x1 + 4, y1 - 4 if y1 > 16 else y1 + 16, text)

        painter.end()
        self.setPixmap(canvas)

    def _widget_to_image_pos(self, pos: QPoint) -> QPoint:
        """将控件坐标转换为原始截图坐标。"""
        img_x = int((pos.x() - self._offset_x) * self._scale_x)
        img_y = int((pos.y() - self._offset_y) * self._scale_y)
        return QPoint(img_x, img_y)

    def _is_on_image(self, pos: QPoint) -> bool:
        """判断鼠标位置是否在截图范围内。"""
        if self._scaled_pixmap is None:
            return False
        sx = pos.x() - self._offset_x
        sy = pos.y() - self._offset_y
        return 0 <= sx <= self._scaled_pixmap.width() and 0 <= sy <= self._scaled_pixmap.height()

    # ---- 事件处理 ----

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._update_scaled()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self._is_on_image(event.pos()):
            img_pos = self._widget_to_image_pos(event.pos())
            if self._mode == "pick":
                # 取色模式：直接取色
                if self._pixmap is not None:
                    img = self._pixmap.toImage()
                    # 确保坐标在范围内
                    px = max(0, min(img_pos.x(), self._pixmap.width() - 1))
                    py = max(0, min(img_pos.y(), self._pixmap.height() - 1))
                    color = img.pixelColor(px, py)
                    self.color_picked.emit(
                        px, py, color.red(), color.green(), color.blue()
                    )
            else:
                # 区域/截取模式：开始拖动
                self._dragging = True
                self._drag_start = img_pos
                self._drag_end = img_pos

    def mouseMoveEvent(self, event):
        if self._pixmap is None:
            return
        img_pos = self._widget_to_image_pos(event.pos())
        if self._is_on_image(event.pos()):
            self.mouse_moved.emit(img_pos.x(), img_pos.y())

        if self._dragging and self._mode in ("region", "crop"):
            self._drag_end = img_pos
            self._repaint()

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self._dragging:
            self._dragging = False
            if self._drag_start is not None and self._drag_end is not None:
                self.region_selected.emit(
                    self._drag_start.x(), self._drag_start.y(),
                    self._drag_end.x(), self._drag_end.y(),
                )
            self._repaint()


# ---------------------------------------------------------------------------
# GrabToolDialog 主窗口
# ---------------------------------------------------------------------------

class GrabToolDialog(QDialog):
    """按键抓抓 - 辅助工具主窗口。"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("按键抓抓 - 辅助工具")
        self.setMinimumSize(800, 600)
        self.resize(800, 600)

        # 状态变量
        self._current_mode = "pick"  # "pick" | "region" | "crop"
        self._color_history: list[dict] = []  # 最近10次取色记录
        self._realtime_active = False
        self._realtime_timer = QTimer(self)

        # 初始化 UI
        self._init_ui()
        self._init_connections()

    # ---- UI 初始化 ----

    def _init_ui(self):
        """构建界面布局。"""
        main_layout = QHBoxLayout(self)
        main_layout.setContentsMargins(8, 8, 8, 8)
        main_layout.setSpacing(8)

        # 左侧：截图显示区域
        self._screenshot_label = ScreenshotLabel()
        self._screenshot_label.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding
        )
        main_layout.addWidget(self._screenshot_label, stretch=1)

        # 右侧面板（固定宽度 250px）
        right_panel = QWidget()
        right_panel.setFixedWidth(250)
        right_layout = QVBoxLayout(right_panel)
        right_layout.setContentsMargins(4, 4, 4, 4)
        right_layout.setSpacing(6)

        # -- 坐标信息组 --
        coord_group = QGroupBox("坐标信息")
        coord_layout = QHBoxLayout(coord_group)
        self._lbl_x = QLabel("X: --")
        self._lbl_y = QLabel("Y: --")
        coord_layout.addWidget(self._lbl_x)
        coord_layout.addWidget(self._lbl_y)
        right_layout.addWidget(coord_group)

        # -- 颜色信息组 --
        color_group = QGroupBox("颜色信息")
        color_layout = QVBoxLayout(color_group)

        hex_row = QHBoxLayout()
        self._lbl_hex = QLabel("十六进制: --")
        self._btn_copy_color = QPushButton("复制颜色")
        self._btn_copy_color.setFixedWidth(80)
        hex_row.addWidget(self._lbl_hex)
        hex_row.addWidget(self._btn_copy_color)
        color_layout.addLayout(hex_row)

        self._lbl_rgb = QLabel("RGB: -- , -- , --")
        color_layout.addWidget(self._lbl_rgb)

        preview_row = QHBoxLayout()
        preview_row.addWidget(QLabel("颜色预览:"))
        self._color_preview = QLabel()
        self._color_preview.setFixedSize(60, 30)
        self._color_preview.setStyleSheet("background-color: #000000; border: 1px solid #888;")
        preview_row.addWidget(self._color_preview)
        preview_row.addStretch()
        color_layout.addLayout(preview_row)

        right_layout.addWidget(color_group)

        # -- 区域信息组 --
        region_group = QGroupBox("区域信息")
        region_layout = QVBoxLayout(region_group)
        self._lbl_pos1 = QLabel("左上角: (--, --)")
        self._lbl_pos2 = QLabel("右下角: (--, --)")
        self._lbl_size = QLabel("宽高: -- x --")
        region_layout.addWidget(self._lbl_pos1)
        region_layout.addWidget(self._lbl_pos2)
        region_layout.addWidget(self._lbl_size)
        self._btn_copy_region = QPushButton("复制区域")
        region_layout.addWidget(self._btn_copy_region)
        right_layout.addWidget(region_group)

        # -- 操作按钮组 --
        btn_group = QGroupBox("操作")
        btn_layout = QVBoxLayout(btn_group)

        self._btn_capture = QPushButton("截取屏幕")
        self._btn_region_mode = QPushButton("区域抓取")
        self._btn_crop_mode = QPushButton("截取图像")
        self._btn_realtime = QPushButton("实时取色")
        self._btn_save_screenshot = QPushButton("保存截图")
        self._btn_save_crop = QPushButton("保存截取")

        btn_layout.addWidget(self._btn_capture)
        btn_layout.addWidget(self._btn_region_mode)
        btn_layout.addWidget(self._btn_crop_mode)
        btn_layout.addWidget(self._btn_realtime)
        btn_layout.addWidget(self._btn_save_screenshot)
        btn_layout.addWidget(self._btn_save_crop)

        right_layout.addWidget(btn_group)

        # -- 颜色历史列表 --
        history_group = QGroupBox("颜色历史 (最近10次)")
        history_layout = QVBoxLayout(history_group)
        self._color_history_list = QListWidget()
        self._color_history_list.setMaximumHeight(150)
        history_layout.addWidget(self._color_history_list)
        right_layout.addWidget(history_group)

        right_layout.addStretch()
        main_layout.addWidget(right_panel)

    def _init_connections(self):
        """连接信号和槽。"""
        # 截图标签信号
        self._screenshot_label.color_picked.connect(self._on_color_picked)
        self._screenshot_label.region_selected.connect(self._on_region_selected)
        self._screenshot_label.mouse_moved.connect(self._on_mouse_moved_on_image)

        # 按钮信号
        self._btn_capture.clicked.connect(self._do_capture)
        self._btn_region_mode.clicked.connect(self._toggle_region_mode)
        self._btn_crop_mode.clicked.connect(self._toggle_crop_mode)
        self._btn_realtime.clicked.connect(self._toggle_realtime)
        self._btn_save_screenshot.clicked.connect(self._do_save_screenshot)
        self._btn_save_crop.clicked.connect(self._do_save_crop)
        self._btn_copy_color.clicked.connect(self._do_copy_color)
        self._btn_copy_region.clicked.connect(self._do_copy_region)

        # 实时取色定时器
        self._realtime_timer.timeout.connect(self._on_realtime_tick)

    # ---- 槽函数 ----

    def _do_capture(self):
        """截取屏幕。"""
        try:
            pixmap = capture_screen()
            self._screenshot_label.setScreenshot(pixmap)
            # 重置选区信息
            self._lbl_pos1.setText("左上角: (--, --)")
            self._lbl_pos2.setText("右下角: (--, --)")
            self._lbl_size.setText("宽高: -- x --")
        except Exception as e:
            QMessageBox.critical(self, "截图失败", str(e))

    def _on_color_picked(self, x, y, r, g, b):
        """处理取色结果。"""
        hex_color = rgb_to_hex(r, g, b)
        self._lbl_x.setText(f"X: {x}")
        self._lbl_y.setText(f"Y: {y}")
        self._lbl_hex.setText(f"十六进制: {hex_color}")
        self._lbl_rgb.setText(f"RGB: {r} , {g} , {b}")
        self._color_preview.setStyleSheet(
            f"background-color: {hex_color}; border: 1px solid #888;"
        )
        # 添加到历史记录
        record = {
            "x": x,
            "y": y,
            "hex": hex_color,
            "rgb": (r, g, b),
        }
        self._color_history.insert(0, record)
        if len(self._color_history) > 10:
            self._color_history = self._color_history[:10]
        self._refresh_color_history()

    def _on_region_selected(self, x1, y1, x2, y2):
        """处理区域选择完成。"""
        left = min(x1, x2)
        top = min(y1, y2)
        right = max(x1, x2)
        bottom = max(y1, y2)
        w = right - left
        h = bottom - top
        self._lbl_pos1.setText(f"左上角: ({left}, {top})")
        self._lbl_pos2.setText(f"右下角: ({right}, {bottom})")
        self._lbl_size.setText(f"宽高: {w} x {h}")

    def _on_mouse_moved_on_image(self, x, y):
        """鼠标在截图上移动时更新坐标。"""
        self._lbl_x.setText(f"X: {x}")
        self._lbl_y.setText(f"Y: {y}")

    def _toggle_region_mode(self):
        """切换区域抓取模式。"""
        if self._current_mode == "region":
            self._current_mode = "pick"
            self._btn_region_mode.setText("区域抓取")
            self._btn_region_mode.setStyleSheet("")
        else:
            self._current_mode = "region"
            self._btn_region_mode.setText("区域抓取 (开启)")
            self._btn_region_mode.setStyleSheet(
                "background-color: #4CAF50; color: white; font-weight: bold;"
            )
            self._btn_crop_mode.setText("截取图像")
            self._btn_crop_mode.setStyleSheet("")
        self._screenshot_label.setMode(self._current_mode)

    def _toggle_crop_mode(self):
        """切换图像截取模式。"""
        if self._current_mode == "crop":
            self._current_mode = "pick"
            self._btn_crop_mode.setText("截取图像")
            self._btn_crop_mode.setStyleSheet("")
        else:
            self._current_mode = "crop"
            self._btn_crop_mode.setText("截取图像 (开启)")
            self._btn_crop_mode.setStyleSheet(
                "background-color: #2196F3; color: white; font-weight: bold;"
            )
            self._btn_region_mode.setText("区域抓取")
            self._btn_region_mode.setStyleSheet("")
        self._screenshot_label.setMode(self._current_mode)

    def _toggle_realtime(self):
        """切换实时取色。"""
        if self._realtime_active:
            self._realtime_timer.stop()
            self._realtime_active = False
            self._btn_realtime.setText("实时取色")
            self._btn_realtime.setStyleSheet("")
        else:
            self._realtime_timer.start(50)  # 每50ms刷新一次
            self._realtime_active = True
            self._btn_realtime.setText("实时取色 (开启)")
            self._btn_realtime.setStyleSheet(
                "background-color: #FF9800; color: white; font-weight: bold;"
            )

    def _on_realtime_tick(self):
        """实时取色定时器回调。"""
        try:
            pos = QCursor.pos()
            x, y = pos.x(), pos.y()
            r, g, b = get_pixel_color(x, y)
            hex_color = rgb_to_hex(r, g, b)
            self._lbl_x.setText(f"X: {x}")
            self._lbl_y.setText(f"Y: {y}")
            self._lbl_hex.setText(f"十六进制: {hex_color}")
            self._lbl_rgb.setText(f"RGB: {r} , {g} , {b}")
            self._color_preview.setStyleSheet(
                f"background-color: {hex_color}; border: 1px solid #888;"
            )
        except Exception:
            pass  # 实时取色失败时静默忽略

    def _do_save_screenshot(self):
        """保存完整截图。"""
        pixmap = self._screenshot_label.screenshot()
        if pixmap is None:
            QMessageBox.warning(self, "提示", "请先截取屏幕。")
            return
        path, _ = QFileDialog.getSaveFileName(
            self, "保存截图", "screenshot.png", "PNG Images (*.png)"
        )
        if path:
            pixmap.save(path, "PNG")
            QMessageBox.information(self, "保存成功", f"截图已保存到:\n{path}")

    def _do_save_crop(self):
        """保存截取的区域图像。"""
        cropped = self._screenshot_label.getCroppedPixmap()
        if cropped is None:
            QMessageBox.warning(self, "提示", "请先使用「截取图像」模式框选区域。")
            return
        path, _ = QFileDialog.getSaveFileName(
            self, "保存截取", "cropped.png", "PNG Images (*.png)"
        )
        if path:
            cropped.save(path, "PNG")
            QMessageBox.information(self, "保存成功", f"截取图像已保存到:\n{path}")

    def _do_copy_color(self):
        """复制当前颜色值到剪贴板。"""
        hex_text = self._lbl_hex.text()
        if "--" in hex_text:
            QMessageBox.warning(self, "提示", "尚未取色，无颜色值可复制。")
            return
        color_value = hex_text.replace("十六进制: ", "").strip()
        clipboard: QClipboard = QApplication.clipboard()
        clipboard.setText(color_value)

    def _do_copy_region(self):
        """复制区域坐标信息到剪贴板。"""
        region = self._screenshot_label.getSelectedRegion()
        if region is None:
            QMessageBox.warning(self, "提示", "尚未选择区域，无区域信息可复制。")
            return
        x1, y1, x2, y2 = region
        text = f"左上角:({x1}, {y1}) 右下角:({x2}, {y2}) 宽:{x2 - x1} 高:{y2 - y1}"
        clipboard: QClipboard = QApplication.clipboard()
        clipboard.setText(text)

    def _refresh_color_history(self):
        """刷新颜色历史列表。"""
        self._color_history_list.clear()
        for record in self._color_history:
            text = f"({record['x']}, {record['y']})  {record['hex']}"
            item = QListWidgetItem(text)
            # 设置前景色为对应的颜色
            item.setForeground(QColor(record["hex"]))
            self._color_history_list.addItem(item)

    # ---- 关闭事件 ----

    def closeEvent(self, event):
        """关闭窗口时停止实时取色定时器。"""
        if self._realtime_timer.isActive():
            self._realtime_timer.stop()
        super().closeEvent(event)


# ---------------------------------------------------------------------------
# 独立运行入口
# ---------------------------------------------------------------------------

def main():
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    dialog = GrabToolDialog()
    dialog.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
