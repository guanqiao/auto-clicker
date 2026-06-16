# -*- coding: utf-8 -*-
"""
系统托盘模块
支持最小化到托盘、托盘菜单快捷操作
"""

import sys
from typing import Optional

from PyQt6.QtWidgets import (
    QSystemTrayIcon,
    QMenu,
    QApplication,
    QMainWindow,
    QMessageBox,
)
from PyQt6.QtCore import pyqtSignal
from PyQt6.QtGui import QIcon, QAction

try:
    from PyQt6.QtWidgets import QSystemTrayIcon as _TrayCheck
    HAS_SYSTEM_TRAY = True
except ImportError:
    HAS_SYSTEM_TRAY = False


# ---------------------------------------------------------------------------
# SystemTrayIcon
# ---------------------------------------------------------------------------

class SystemTrayIcon(QSystemTrayIcon):
    """系统托盘图标，对标按键精灵的后台运行模式。

    功能：
    - 主窗口关闭时最小化到托盘（不退出）
    - 托盘右键菜单提供快捷操作
    - 双击托盘图标显示主窗口
    - 托盘气泡通知
    - 如果 QSystemTrayIcon 不可用（如 Linux 某些桌面环境），优雅降级
    """

    # ---- 信号 ----
    show_main_window = pyqtSignal()       # 显示主窗口
    toggle_record = pyqtSignal()          # 切换录制状态
    play_script = pyqtSignal()            # 播放当前脚本
    stop_script = pyqtSignal()            # 停止播放
    open_grab_tool = pyqtSignal()         # 打开按键抓抓工具
    open_script_library = pyqtSignal()     # 打开脚本库
    open_scheduler = pyqtSignal()         # 打开定时任务设置
    quit_app = pyqtSignal()               # 退出程序

    def __init__(self, main_window: QMainWindow, parent=None):
        """初始化系统托盘。

        Args:
            main_window: 主窗口实例，用于显示/隐藏控制。
            parent: 父对象。
        """
        if not HAS_SYSTEM_TRAY:
            # 优雅降级：创建一个空壳对象，所有方法变为空操作
            self._degraded = True
            self._main_window = main_window
            super().__init__(parent)
            return

        self._degraded = False
        self._main_window = main_window

        # 使用默认应用图标
        icon = QApplication.windowIcon()
        if icon.isNull():
            # 如果没有设置应用图标，使用 Qt 内置默认图标
            try:
                from PyQt6.QtGui import QStyle
                style = QApplication.style()
                icon = style.standardIcon(
                    QStyle.StandardPixmap.SP_ComputerIcon
                )
            except Exception:
                icon = QIcon()

        super().__init__(icon, parent)

        self._build_menu()
        self._connect_signals()

        # 设置工具提示
        self.setToolTip("AutoClicker - 自动化工具")

        # 双击托盘图标显示主窗口
        self.activated.connect(self._on_activated)

        # 显示托盘图标（只有当图标有效时）
        if not icon.isNull():
            try:
                self.show()
            except Exception:
                self._degraded = True
        else:
            self._degraded = True

    def _build_menu(self):
        """构建托盘右键菜单。"""
        if self._degraded:
            return

        self._tray_menu = QMenu()

        # -- 显示主窗口 --
        self._action_show = QAction("显示主窗口", self._tray_menu)
        self._tray_menu.addAction(self._action_show)

        self._tray_menu.addSeparator()

        # -- 录制控制 --
        self._action_start_record = QAction("开始录制", self._tray_menu)
        self._action_stop_record = QAction("停止录制", self._tray_menu)
        self._action_stop_record.setEnabled(False)
        self._tray_menu.addAction(self._action_start_record)
        self._tray_menu.addAction(self._action_stop_record)

        # -- 播放控制 --
        self._action_play = QAction("播放脚本", self._tray_menu)
        self._action_stop_play = QAction("停止播放", self._tray_menu)
        self._action_stop_play.setEnabled(False)
        self._tray_menu.addAction(self._action_play)
        self._tray_menu.addAction(self._action_stop_play)

        self._tray_menu.addSeparator()

        # -- 工具 --
        self._action_grab_tool = QAction("按键抓抓", self._tray_menu)
        self._action_script_library = QAction("脚本库", self._tray_menu)
        self._action_scheduler = QAction("定时任务", self._tray_menu)
        self._tray_menu.addAction(self._action_grab_tool)
        self._tray_menu.addAction(self._action_script_library)
        self._tray_menu.addAction(self._action_scheduler)

        self._tray_menu.addSeparator()

        # -- 退出 --
        self._action_quit = QAction("退出", self._tray_menu)
        self._tray_menu.addAction(self._action_quit)

        self.setContextMenu(self._tray_menu)

    def _connect_signals(self):
        """连接菜单动作信号。"""
        if self._degraded:
            return

        self._action_show.triggered.connect(self._do_show_main_window)
        self._action_start_record.triggered.connect(self.toggle_record)
        self._action_stop_record.triggered.connect(self.toggle_record)
        self._action_play.triggered.connect(self.play_script)
        self._action_stop_play.triggered.connect(self.stop_script)
        self._action_grab_tool.triggered.connect(self.open_grab_tool)
        self._action_script_library.triggered.connect(self.open_script_library)
        self._action_scheduler.triggered.connect(self.open_scheduler)
        self._action_quit.triggered.connect(self._do_quit)

    # ---- 槽函数 ----

    def _on_activated(self, reason):
        """托盘图标激活事件（如双击）。"""
        if self._degraded:
            return
        try:
            if reason == QSystemTrayIcon.ActivationReason.DoubleClick:
                self._do_show_main_window()
        except Exception:
            pass

    def _do_show_main_window(self):
        """显示并激活主窗口。"""
        if self._main_window:
            self._main_window.show()
            self._main_window.raise_()
            self._main_window.activateWindow()
        self.show_main_window.emit()

    def _do_quit(self):
        """退出程序。"""
        self.quit_app.emit()

    # ---- 公共方法 ----

    def is_available(self) -> bool:
        """检查系统托盘是否可用。"""
        if self._degraded:
            return False
        try:
            return QSystemTrayIcon.isSystemTrayAvailable()
        except Exception:
            return False

    def notify(self, title: str, message: str):
        """显示托盘气泡通知（简化版）。

        Args:
            title: 通知标题。
            message: 通知内容。
        """
        self.show_notification(title, message)

    def show_notification(
        self,
        title: str,
        message: str,
        icon: Optional[QSystemTrayIcon.MessageIcon] = None,
        duration_ms: int = 3000,
    ):
        """显示托盘气泡通知。

        Args:
            title: 通知标题。
            message: 通知内容。
            icon: 通知图标类型，默认为 Information。
            duration_ms: 显示时长（毫秒）。
        """
        if self._degraded:
            return
        try:
            if icon is None:
                icon = QSystemTrayIcon.MessageIcon.Information
            self.showMessage(title, message, icon, duration_ms)
        except Exception:
            # 某些桌面环境不支持气泡通知，静默忽略
            pass

    def notify_record_started(self):
        """发送录制开始通知。"""
        self.show_notification(
            "AutoClicker",
            "录制已开始，操作将被记录。",
        )
        if not self._degraded:
            self._action_start_record.setEnabled(False)
            self._action_stop_record.setEnabled(True)

    def notify_record_stopped(self, step_count: int = 0):
        """发送录制结束通知。

        Args:
            step_count: 录制的步骤数。
        """
        msg = f"录制已结束，共记录 {step_count} 个步骤。"
        self.show_notification("AutoClicker", msg)
        if not self._degraded:
            self._action_start_record.setEnabled(True)
            self._action_stop_record.setEnabled(False)

    def notify_script_completed(self, script_name: str = ""):
        """发送脚本执行完成通知。

        Args:
            script_name: 脚本名称。
        """
        msg = f"脚本 \"{script_name}\" 执行完成。" if script_name else "脚本执行完成。"
        self.show_notification("AutoClicker", msg)
        if not self._degraded:
            self._action_stop_play.setEnabled(False)

    def notify_play_started(self):
        """发送播放开始通知。"""
        self.show_notification(
            "AutoClicker",
            "脚本开始执行。",
        )
        if not self._degraded:
            self._action_stop_play.setEnabled(True)

    def notify_play_stopped(self):
        """发送播放停止通知。"""
        self.show_notification(
            "AutoClicker",
            "脚本已停止执行。",
        )
        if not self._degraded:
            self._action_stop_play.setEnabled(False)

    def set_recording_state(self, is_recording: bool):
        """更新录制状态对应的菜单项可用性。

        Args:
            is_recording: 是否正在录制。
        """
        if self._degraded:
            return
        try:
            self._action_start_record.setEnabled(not is_recording)
            self._action_stop_record.setEnabled(is_recording)
        except Exception:
            pass

    def set_playing_state(self, is_playing: bool):
        """更新播放状态对应的菜单项可用性。

        Args:
            is_playing: 是否正在播放。
        """
        if self._degraded:
            return
        try:
            self._action_stop_play.setEnabled(is_playing)
        except Exception:
            pass

    def minimize_to_tray(self):
        """将主窗口最小化到托盘（隐藏窗口但不退出）。"""
        if self._main_window:
            self._main_window.hide()
        if not self._degraded:
            try:
                self.show_notification(
                    "AutoClicker",
                    "程序已最小化到系统托盘，双击图标恢复窗口。",
                )
            except Exception:
                pass


# ---------------------------------------------------------------------------
# 辅助函数
# ---------------------------------------------------------------------------

def is_system_tray_supported() -> bool:
    """检查当前环境是否支持系统托盘。

    Returns:
        True 如果系统托盘可用，False 否则。
    """
    if not HAS_SYSTEM_TRAY:
        return False
    try:
        return QSystemTrayIcon.isSystemTrayAvailable()
    except Exception:
        return False


def create_tray_icon(main_window: QMainWindow) -> SystemTrayIcon:
    """创建系统托盘图标的便捷工厂函数。

    如果系统托盘不可用，返回的对象仍可安全使用（所有操作为空操作）。

    Args:
        main_window: 主窗口实例。

    Returns:
        SystemTrayIcon 实例。
    """
    return SystemTrayIcon(main_window)


# ---------------------------------------------------------------------------
# 独立运行入口（仅用于测试）
# ---------------------------------------------------------------------------

def main():
    """独立运行测试：创建一个简单窗口和托盘图标。"""
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setApplicationName("AutoClicker")
    app.setQuitOnLastWindowClosed(False)  # 关闭窗口时不退出

    # 创建一个简单的测试窗口
    window = QMainWindow()
    window.setWindowTitle("AutoClicker - 托盘测试")
    window.resize(400, 300)
    window.show()

    # 创建托盘图标
    tray = create_tray_icon(window)

    if not tray.is_available():
        msgbox = QMessageBox(window)
        msgbox.setIcon(QMessageBox.Icon.Warning)
        msgbox.setWindowTitle("托盘不可用")
        msgbox.setText(
            "当前桌面环境不支持系统托盘。\n"
            "程序将以普通窗口模式运行。"
        )
        msgbox.exec()

    # 连接退出信号
    def on_quit():
        app.quit()

    tray.quit_app.connect(on_quit)

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
