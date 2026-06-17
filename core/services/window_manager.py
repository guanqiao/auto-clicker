# -*- coding: utf-8 -*-
"""
窗口管理模块
支持窗口查找、激活、枚举、置顶等功能
"""

import ctypes
import ctypes.wintypes
import sys
import warnings
from typing import List, Optional

# ---------------------------------------------------------------------------
# 平台检测
# ---------------------------------------------------------------------------
IS_WINDOWS = sys.platform == "win32"

if IS_WINDOWS:
    user32 = ctypes.windll.user32
    kernel32 = ctypes.windll.kernel32

    # Win32 常量
    SW_RESTORE = 9
    SW_SHOW = 5
    SW_HIDE = 0
    HWND_TOPMOST = -1
    HWND_NOTOPMOST = -2
    SWP_NOMOVE = 0x0002
    SWP_NOSIZE = 0x0001
    SWP_NOACTIVATE = 0x0010
    WM_CLOSE = 0x0010
    GWL_STYLE = -16
    WS_VISIBLE = 0x10000000

    # 回调类型定义
    WNDENUMPROC = ctypes.WINFUNCTYPE(
        ctypes.wintypes.BOOL,
        ctypes.wintypes.HWND,
        ctypes.wintypes.LPARAM,
    )

    # ---------- 原型声明 ----------
    user32.FindWindowW.argtypes = [
        ctypes.wintypes.LPCWSTR,
        ctypes.wintypes.LPCWSTR,
    ]
    user32.FindWindowW.restype = ctypes.wintypes.HWND

    user32.EnumWindows.argtypes = [WNDENUMPROC, ctypes.wintypes.LPARAM]
    user32.EnumWindows.restype = ctypes.wintypes.BOOL

    user32.IsWindowVisible.argtypes = [ctypes.wintypes.HWND]
    user32.IsWindowVisible.restype = ctypes.wintypes.BOOL

    user32.IsWindow.argtypes = [ctypes.wintypes.HWND]
    user32.IsWindow.restype = ctypes.wintypes.BOOL

    user32.GetWindowTextW.argtypes = [
        ctypes.wintypes.HWND,
        ctypes.wintypes.LPWSTR,
        ctypes.c_int,
    ]
    user32.GetWindowTextW.restype = ctypes.c_int

    user32.GetClassNameW.argtypes = [
        ctypes.wintypes.HWND,
        ctypes.wintypes.LPWSTR,
        ctypes.c_int,
    ]
    user32.GetClassNameW.restype = ctypes.c_int

    user32.GetWindowRect.argtypes = [
        ctypes.wintypes.HWND,
        ctypes.POINTER(ctypes.wintypes.RECT),
    ]
    user32.GetWindowRect.restype = ctypes.wintypes.BOOL

    user32.SetForegroundWindow.argtypes = [ctypes.wintypes.HWND]
    user32.SetForegroundWindow.restype = ctypes.wintypes.BOOL

    user32.ShowWindow.argtypes = [ctypes.wintypes.HWND, ctypes.c_int]
    user32.ShowWindow.restype = ctypes.wintypes.BOOL

    user32.SetWindowPos.argtypes = [
        ctypes.wintypes.HWND,
        ctypes.wintypes.HWND,
        ctypes.c_int,
        ctypes.c_int,
        ctypes.c_int,
        ctypes.c_int,
        ctypes.wintypes.UINT,
    ]
    user32.SetWindowPos.restype = ctypes.wintypes.BOOL

    user32.GetForegroundWindow.argtypes = []
    user32.GetForegroundWindow.restype = ctypes.wintypes.HWND

    user32.PostMessageW.argtypes = [
        ctypes.wintypes.HWND,
        ctypes.wintypes.UINT,
        ctypes.wintypes.WPARAM,
        ctypes.wintypes.LPARAM,
    ]
    user32.PostMessageW.restype = ctypes.wintypes.BOOL

    user32.GetWindowThreadProcessId.argtypes = [
        ctypes.wintypes.HWND,
        ctypes.POINTER(ctypes.wintypes.DWORD),
    ]
    user32.GetWindowThreadProcessId.restype = ctypes.wintypes.DWORD

    user32.GetWindowTextLengthW.argtypes = [ctypes.wintypes.HWND]
    user32.GetWindowTextLengthW.restype = ctypes.c_int


class WindowManager:
    """窗口管理器

    提供窗口查找、激活、枚举、置顶等功能，
    通过 ctypes 调用 Win32 API 实现。
    在非 Windows 平台上所有方法返回合理的默认值并打印警告。
    """

    # ------------------------------------------------------------------
    # 内部辅助
    # ------------------------------------------------------------------

    @staticmethod
    def _get_window_title(hwnd: int) -> str:
        """获取窗口标题文本"""
        if not IS_WINDOWS:
            return ""
        try:
            length = user32.GetWindowTextLengthW(hwnd)
            if length == 0:
                return ""
            buf = ctypes.create_unicode_buffer(length + 1)
            user32.GetWindowTextW(hwnd, buf, length + 1)
            return buf.value
        except Exception:
            return ""

    @staticmethod
    def _get_class_name(hwnd: int) -> str:
        """获取窗口类名"""
        if not IS_WINDOWS:
            return ""
        try:
            buf = ctypes.create_unicode_buffer(256)
            user32.GetClassNameW(hwnd, buf, 256)
            return buf.value
        except Exception:
            return ""

    # ------------------------------------------------------------------
    # 公开接口
    # ------------------------------------------------------------------

    def find_window(self, title: str = "", class_name: str = "") -> int:
        """通过标题或类名查找窗口句柄

        Parameters
        ----------
        title : str
            窗口标题（精确匹配）
        class_name : str
            窗口类名（精确匹配）

        Returns
        -------
        int
            窗口句柄，未找到返回 0
        """
        if not IS_WINDOWS:
            warnings.warn(
                "WindowManager.find_window: 非 Windows 平台，返回 0", RuntimeWarning
            )
            return 0
        try:
            hwnd = user32.FindWindowW(class_name or None, title or None)
            return hwnd or 0
        except Exception as e:
            warnings.warn(f"find_window 异常: {e}", RuntimeWarning)
            return 0

    def find_windows_by_title(self, keyword: str) -> List[dict]:
        """模糊查找包含关键字的窗口

        Parameters
        ----------
        keyword : str
            标题中包含的关键字（不区分大小写）

        Returns
        -------
        List[dict]
            匹配的窗口列表，每项格式:
            ``{"hwnd": int, "title": str, "class_name": str, "visible": bool}``
        """
        if not IS_WINDOWS:
            warnings.warn(
                "WindowManager.find_windows_by_title: 非 Windows 平台，返回空列表",
                RuntimeWarning,
            )
            return []

        results: List[dict] = []
        keyword_lower = keyword.lower()

        def _enum_callback(hwnd, _lparam):
            try:
                if not user32.IsWindow(hwnd):
                    return True
                title = self._get_window_title(hwnd)
                if keyword_lower in title.lower():
                    results.append(
                        {
                            "hwnd": hwnd,
                            "title": title,
                            "class_name": self._get_class_name(hwnd),
                            "visible": bool(user32.IsWindowVisible(hwnd)),
                        }
                    )
            except Exception:
                pass
            return True  # 继续枚举

        try:
            callback = WNDENUMPROC(_enum_callback)
            user32.EnumWindows(callback, 0)
        except Exception as e:
            warnings.warn(f"find_windows_by_title 异常: {e}", RuntimeWarning)

        return results

    def activate_window(self, hwnd: int) -> bool:
        """激活（前置）指定窗口

        Parameters
        ----------
        hwnd : int
            目标窗口句柄

        Returns
        -------
        bool
            是否成功
        """
        if not IS_WINDOWS:
            warnings.warn(
                "WindowManager.activate_window: 非 Windows 平台，返回 False",
                RuntimeWarning,
            )
            return False
        try:
            if not user32.IsWindow(hwnd):
                return False
            # 先恢复窗口（如果被最小化）
            user32.ShowWindow(hwnd, SW_RESTORE)
            # 设置为前台窗口
            result = user32.SetForegroundWindow(hwnd)
            return bool(result)
        except Exception as e:
            warnings.warn(f"activate_window 异常: {e}", RuntimeWarning)
            return False

    def get_window_rect(self, hwnd: int) -> dict:
        """获取窗口位置和大小

        Parameters
        ----------
        hwnd : int
            目标窗口句柄

        Returns
        -------
        dict
            ``{"left": int, "top": int, "right": int, "bottom": int,
               "width": int, "height": int}``
            失败时所有值为 0
        """
        default = {
            "left": 0,
            "top": 0,
            "right": 0,
            "bottom": 0,
            "width": 0,
            "height": 0,
        }
        if not IS_WINDOWS:
            warnings.warn(
                "WindowManager.get_window_rect: 非 Windows 平台，返回默认值",
                RuntimeWarning,
            )
            return default
        try:
            if not user32.IsWindow(hwnd):
                return default
            rect = ctypes.wintypes.RECT()
            if not user32.GetWindowRect(hwnd, ctypes.byref(rect)):
                return default
            return {
                "left": rect.left,
                "top": rect.top,
                "right": rect.right,
                "bottom": rect.bottom,
                "width": rect.right - rect.left,
                "height": rect.bottom - rect.top,
            }
        except Exception as e:
            warnings.warn(f"get_window_rect 异常: {e}", RuntimeWarning)
            return default

    def set_window_pos(
        self, hwnd: int, x: int, y: int, width: int, height: int
    ) -> bool:
        """设置窗口位置和大小

        Parameters
        ----------
        hwnd : int
            目标窗口句柄
        x, y : int
            窗口左上角坐标
        width, height : int
            窗口宽高

        Returns
        -------
        bool
            是否成功
        """
        if not IS_WINDOWS:
            warnings.warn(
                "WindowManager.set_window_pos: 非 Windows 平台，返回 False",
                RuntimeWarning,
            )
            return False
        try:
            if not user32.IsWindow(hwnd):
                return False
            result = user32.SetWindowPos(
                hwnd, 0, x, y, width, height, SWP_NOACTIVATE
            )
            return bool(result)
        except Exception as e:
            warnings.warn(f"set_window_pos 异常: {e}", RuntimeWarning)
            return False

    def is_window_visible(self, hwnd: int) -> bool:
        """判断窗口是否可见

        Parameters
        ----------
        hwnd : int
            目标窗口句柄

        Returns
        -------
        bool
        """
        if not IS_WINDOWS:
            warnings.warn(
                "WindowManager.is_window_visible: 非 Windows 平台，返回 False",
                RuntimeWarning,
            )
            return False
        try:
            if not user32.IsWindow(hwnd):
                return False
            return bool(user32.IsWindowVisible(hwnd))
        except Exception as e:
            warnings.warn(f"is_window_visible 异常: {e}", RuntimeWarning)
            return False

    def close_window(self, hwnd: int) -> bool:
        """关闭窗口（发送 WM_CLOSE 消息）

        Parameters
        ----------
        hwnd : int
            目标窗口句柄

        Returns
        -------
        bool
            是否成功发送
        """
        if not IS_WINDOWS:
            warnings.warn(
                "WindowManager.close_window: 非 Windows 平台，返回 False",
                RuntimeWarning,
            )
            return False
        try:
            if not user32.IsWindow(hwnd):
                return False
            result = user32.PostMessageW(hwnd, WM_CLOSE, 0, 0)
            return bool(result)
        except Exception as e:
            warnings.warn(f"close_window 异常: {e}", RuntimeWarning)
            return False

    def get_foreground_window(self) -> int:
        """获取当前前台窗口句柄

        Returns
        -------
        int
            前台窗口句柄，失败返回 0
        """
        if not IS_WINDOWS:
            warnings.warn(
                "WindowManager.get_foreground_window: 非 Windows 平台，返回 0",
                RuntimeWarning,
            )
            return 0
        try:
            hwnd = user32.GetForegroundWindow()
            return hwnd or 0
        except Exception as e:
            warnings.warn(f"get_foreground_window 异常: {e}", RuntimeWarning)
            return 0

    def get_window_title(self, hwnd: int) -> str:
        """获取窗口标题

        Parameters
        ----------
        hwnd : int
            目标窗口句柄

        Returns
        -------
        str
            窗口标题，失败返回空字符串
        """
        if not IS_WINDOWS:
            warnings.warn(
                "WindowManager.get_window_title: 非 Windows 平台，返回空字符串",
                RuntimeWarning,
            )
            return ""
        try:
            if not user32.IsWindow(hwnd):
                return ""
            return self._get_window_title(hwnd)
        except Exception as e:
            warnings.warn(f"get_window_title 异常: {e}", RuntimeWarning)
            return ""

    def set_window_topmost(self, hwnd: int, topmost: bool) -> bool:
        """设置窗口置顶/取消置顶

        Parameters
        ----------
        hwnd : int
            目标窗口句柄
        topmost : bool
            True 表示置顶，False 表示取消置顶

        Returns
        -------
        bool
            是否成功
        """
        if not IS_WINDOWS:
            warnings.warn(
                "WindowManager.set_window_topmost: 非 Windows 平台，返回 False",
                RuntimeWarning,
            )
            return False
        try:
            if not user32.IsWindow(hwnd):
                return False
            z_order = HWND_TOPMOST if topmost else HWND_NOTOPMOST
            flags = SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE
            result = user32.SetWindowPos(hwnd, z_order, 0, 0, 0, 0, flags)
            return bool(result)
        except Exception as e:
            warnings.warn(f"set_window_topmost 异常: {e}", RuntimeWarning)
            return False

    def list_all_windows(self) -> List[dict]:
        """枚举所有可见窗口

        Returns
        -------
        List[dict]
            每项格式:
            ``{"hwnd": int, "title": str, "class_name": str, "visible": bool}``
        """
        if not IS_WINDOWS:
            warnings.warn(
                "WindowManager.list_all_windows: 非 Windows 平台，返回空列表",
                RuntimeWarning,
            )
            return []

        results: List[dict] = []

        def _enum_callback(hwnd, _lparam):
            try:
                if not user32.IsWindow(hwnd):
                    return True
                if not user32.IsWindowVisible(hwnd):
                    return True
                title = self._get_window_title(hwnd)
                # 过滤掉无标题窗口
                if not title:
                    return True
                results.append(
                    {
                        "hwnd": hwnd,
                        "title": title,
                        "class_name": self._get_class_name(hwnd),
                        "visible": True,
                    }
                )
            except Exception:
                pass
            return True

        try:
            callback = WNDENUMPROC(_enum_callback)
            user32.EnumWindows(callback, 0)
        except Exception as e:
            warnings.warn(f"list_all_windows 异常: {e}", RuntimeWarning)

        return results
