"""
后台输入模块
通过 Win32 API 向指定窗口发送键鼠消息，无需激活窗口
"""

import sys
import time
from typing import Tuple, Optional

_IS_WINDOWS = sys.platform.startswith("win")

if _IS_WINDOWS:
    try:
        import ctypes
        from ctypes import wintypes
    except Exception as _exc:
        ctypes = None  # type: ignore
        print(f"[backend_input] ctypes 导入失败: {_exc}")
else:
    ctypes = None  # type: ignore

# 尝试导入 pyautogui 作为前台降级方案
try:
    import pyautogui

    _HAS_PYAUTOGUI = True
except Exception as _exc:
    pyautogui = None  # type: ignore
    _HAS_PYAUTOGUI = False
    print(f"[backend_input] pyautogui 导入失败: {_exc}")


# Win32 API 常量
WM_MOUSEMOVE = 0x0200
WM_LBUTTONDOWN = 0x0201
WM_LBUTTONUP = 0x0202
WM_RBUTTONDOWN = 0x0204
WM_RBUTTONUP = 0x0205
WM_MBUTTONDOWN = 0x0207
WM_MBUTTONUP = 0x0208
WM_MOUSEWHEEL = 0x020A

WM_KEYDOWN = 0x0100
WM_KEYUP = 0x0101
WM_CHAR = 0x0102

MK_LBUTTON = 0x0001
MK_RBUTTON = 0x0002
MK_MBUTTON = 0x0010

WHEEL_DELTA = 120

# 虚拟键码映射表
VK_MAP = {
    # 字母
    "a": 0x41,
    "b": 0x42,
    "c": 0x43,
    "d": 0x44,
    "e": 0x45,
    "f": 0x46,
    "g": 0x47,
    "h": 0x48,
    "i": 0x49,
    "j": 0x4A,
    "k": 0x4B,
    "l": 0x4C,
    "m": 0x4D,
    "n": 0x4E,
    "o": 0x4F,
    "p": 0x50,
    "q": 0x51,
    "r": 0x52,
    "s": 0x53,
    "t": 0x54,
    "u": 0x55,
    "v": 0x56,
    "w": 0x57,
    "x": 0x58,
    "y": 0x59,
    "z": 0x5A,
    # 数字
    "0": 0x30,
    "1": 0x31,
    "2": 0x32,
    "3": 0x33,
    "4": 0x34,
    "5": 0x35,
    "6": 0x36,
    "7": 0x37,
    "8": 0x38,
    "9": 0x39,
    # 功能键
    "f1": 0x70,
    "f2": 0x71,
    "f3": 0x72,
    "f4": 0x73,
    "f5": 0x74,
    "f6": 0x75,
    "f7": 0x76,
    "f8": 0x77,
    "f9": 0x78,
    "f10": 0x79,
    "f11": 0x7A,
    "f12": 0x7B,
    # 控制键
    "enter": 0x0D,
    "return": 0x0D,
    "esc": 0x1B,
    "escape": 0x1B,
    "tab": 0x09,
    "space": 0x20,
    "backspace": 0x08,
    "delete": 0x2E,
    "del": 0x2E,
    "insert": 0x2D,
    "ins": 0x2D,
    "home": 0x24,
    "end": 0x23,
    "pageup": 0x21,
    "pagedown": 0x22,
    "up": 0x26,
    "down": 0x28,
    "left": 0x25,
    "right": 0x27,
    # 修饰键
    "shift": 0x10,
    "ctrl": 0x11,
    "control": 0x11,
    "alt": 0x12,
    "lshift": 0xA0,
    "rshift": 0xA1,
    "lctrl": 0xA2,
    "rctrl": 0xA3,
    "lalt": 0xA4,
    "ralt": 0xA5,
    "lwin": 0x5B,
    "rwin": 0x5C,
    "apps": 0x5D,
    # 锁定键
    "capslock": 0x14,
    "numlock": 0x90,
    "scrolllock": 0x91,
    # 小键盘
    "numpad0": 0x60,
    "numpad1": 0x61,
    "numpad2": 0x62,
    "numpad3": 0x63,
    "numpad4": 0x64,
    "numpad5": 0x65,
    "numpad6": 0x66,
    "numpad7": 0x67,
    "numpad8": 0x68,
    "numpad9": 0x69,
    "multiply": 0x6A,
    "add": 0x6B,
    "separator": 0x6C,
    "subtract": 0x6D,
    "decimal": 0x6E,
    "divide": 0x6F,
    # 符号
    ";": 0xBA,
    "=": 0xBB,
    ",": 0xBC,
    "-": 0xBD,
    ".": 0xBE,
    "/": 0xBF,
    "`": 0xC0,
    "[": 0xDB,
    "\\": 0xDC,
    "]": 0xDD,
    "'": 0xDE,
}


class BackendInput:
    """
    后台键鼠输入类
    通过 Win32 API 向指定窗口发送键鼠消息，无需激活窗口。
    在非 Windows 平台自动降级为前台 pyautogui 操作。
    """

    def __init__(self):
        self._bound_hwnd: Optional[int] = None
        self._user32: Optional[ctypes.CDLL] = None  # type: ignore

        if _IS_WINDOWS and ctypes is not None:
            try:
                self._user32 = ctypes.windll.user32
            except Exception as exc:
                print(f"[BackendInput] 无法加载 user32: {exc}")
                self._user32 = None

    # ------------------------------------------------------------------
    # 窗口绑定
    # ------------------------------------------------------------------
    def bind_window(self, hwnd: int) -> bool:
        """绑定目标窗口句柄。"""
        try:
            self._bound_hwnd = int(hwnd)
            return True
        except Exception as exc:
            print(f"[BackendInput] bind_window 失败: {exc}")
            return False

    def unbind_window(self) -> None:
        """解除窗口绑定。"""
        self._bound_hwnd = None

    def get_bound_window(self) -> int:
        """获取当前绑定的窗口句柄，未绑定返回 0。"""
        return self._bound_hwnd if self._bound_hwnd is not None else 0

    # ------------------------------------------------------------------
    # 辅助方法
    # ------------------------------------------------------------------
    def _key_to_vk(self, key: str) -> int:
        """
        将键名转换为虚拟键码。
        支持单字符和常用键名映射。
        """
        key_lower = key.lower()
        if key_lower in VK_MAP:
            return VK_MAP[key_lower]
        if len(key) == 1:
            # 尝试直接取 ASCII
            return ord(key.upper())
        raise ValueError(f"不支持的键名: {key}")

    def _client_to_screen(self, hwnd: int, x: int, y: int) -> Tuple[int, int]:
        """
        将客户端坐标转换为屏幕坐标。
        非 Windows 平台直接返回原坐标。
        """
        if not _IS_WINDOWS or self._user32 is None:
            return x, y
        try:
            point = wintypes.POINT()
            point.x = x
            point.y = y
            if self._user32.ClientToScreen(hwnd, ctypes.byref(point)):
                return point.x, point.y
        except Exception as exc:
            print(f"[BackendInput] ClientToScreen 失败: {exc}")
        return x, y

    def _make_lparam(self, x: int, y: int) -> int:
        """构造鼠标消息的 lParam（低 16 位 x，高 16 位 y）。"""
        return (y << 16) | (x & 0xFFFF)

    def _post_or_send(
        self, hwnd: int, msg: int, wparam: int = 0, lparam: int = 0, use_send: bool = False
    ) -> bool:
        """
        封装 PostMessage / SendMessage 调用。
        优先使用 PostMessage，失败时尝试 SendMessage。
        """
        if not _IS_WINDOWS or self._user32 is None:
            return False
        try:
            if use_send:
                result = self._user32.SendMessageW(hwnd, msg, wparam, lparam)
            else:
                result = self._user32.PostMessageW(hwnd, msg, wparam, lparam)
            # PostMessage 返回非零表示成功；SendMessage 返回值视消息而定
            if not use_send:
                return result != 0
            return True
        except Exception as exc:
            print(f"[BackendInput] Post/SendMessage 失败: {exc}")
            return False

    # ------------------------------------------------------------------
    # 后台鼠标操作
    # ------------------------------------------------------------------
    def send_click(self, hwnd: int, x: int, y: int, button: str = "left") -> bool:
        """
        向指定窗口发送后台鼠标点击。
        button: left / right / middle
        """
        hwnd = hwnd or self._bound_hwnd
        if hwnd is None or hwnd == 0:
            print("[BackendInput] send_click: 未指定有效的窗口句柄")
            return False

        try:
            lparam = self._make_lparam(x, y)
            if button == "left":
                down_ok = self._post_or_send(hwnd, WM_LBUTTONDOWN, MK_LBUTTON, lparam)
                time.sleep(0.05)
                up_ok = self._post_or_send(hwnd, WM_LBUTTONUP, 0, lparam)
                ok = down_ok and up_ok
            elif button == "right":
                down_ok = self._post_or_send(hwnd, WM_RBUTTONDOWN, MK_RBUTTON, lparam)
                time.sleep(0.05)
                up_ok = self._post_or_send(hwnd, WM_RBUTTONUP, 0, lparam)
                ok = down_ok and up_ok
            elif button == "middle":
                down_ok = self._post_or_send(hwnd, WM_MBUTTONDOWN, MK_MBUTTON, lparam)
                time.sleep(0.05)
                up_ok = self._post_or_send(hwnd, WM_MBUTTONUP, 0, lparam)
                ok = down_ok and up_ok
            else:
                print(f"[BackendInput] 不支持的鼠标按钮: {button}")
                return False

            if ok:
                return True

            # 降级到前台
            print("[BackendInput] 后台点击失败，尝试前台 pyautogui 降级")
            return self._fallback_click(x, y, button)
        except Exception as exc:
            print(f"[BackendInput] send_click 异常: {exc}")
            return self._fallback_click(x, y, button)

    def send_move(self, hwnd: int, x: int, y: int) -> bool:
        """向指定窗口发送后台鼠标移动消息。"""
        hwnd = hwnd or self._bound_hwnd
        if hwnd is None or hwnd == 0:
            print("[BackendInput] send_move: 未指定有效的窗口句柄")
            return False

        try:
            lparam = self._make_lparam(x, y)
            ok = self._post_or_send(hwnd, WM_MOUSEMOVE, 0, lparam)
            if ok:
                return True
            print("[BackendInput] 后台移动失败，尝试前台 pyautogui 降级")
            return self._fallback_move(x, y)
        except Exception as exc:
            print(f"[BackendInput] send_move 异常: {exc}")
            return self._fallback_move(x, y)

    def send_scroll(self, hwnd: int, delta: int) -> bool:
        """
        向指定窗口发送鼠标滚轮消息。
        delta: 正值向上滚动，负值向下滚动（单位为 WHEEL_DELTA 的倍数）。
        """
        hwnd = hwnd or self._bound_hwnd
        if hwnd is None or hwnd == 0:
            print("[BackendInput] send_scroll: 未指定有效的窗口句柄")
            return False

        try:
            wparam = delta * WHEEL_DELTA
            # lParam 使用当前鼠标位置（简化处理，传 0）
            ok = self._post_or_send(hwnd, WM_MOUSEWHEEL, wparam, 0)
            if ok:
                return True
            print("[BackendInput] 后台滚动失败，尝试前台 pyautogui 降级")
            return self._fallback_scroll(delta)
        except Exception as exc:
            print(f"[BackendInput] send_scroll 异常: {exc}")
            return self._fallback_scroll(delta)

    # ------------------------------------------------------------------
    # 后台键盘操作
    # ------------------------------------------------------------------
    def send_key(self, hwnd: int, key: str) -> bool:
        """
        向指定窗口发送单个按键（按下+释放）。
        key: 键名或单字符，如 'a', 'enter', 'ctrl' 等。
        """
        hwnd = hwnd or self._bound_hwnd
        if hwnd is None or hwnd == 0:
            print("[BackendInput] send_key: 未指定有效的窗口句柄")
            return False

        try:
            vk = self._key_to_vk(key)
            # 构造 lParam:
            # 0-15: 重复次数(1)
            # 16-23: 扫描码（简化传 0）
            # 24: 扩展键标志
            # 25-28: 保留
            # 29: 上下文代码
            # 30: 前一次键状态
            # 31: 转换状态
            lparam_down = 0x00000001  # 重复 1 次
            lparam_up = 0xC0000001    # 重复 1 次 + 前一次按下 + 转换状态

            down_ok = self._post_or_send(hwnd, WM_KEYDOWN, vk, lparam_down)
            time.sleep(0.05)
            up_ok = self._post_or_send(hwnd, WM_KEYUP, vk, lparam_up)
            ok = down_ok and up_ok

            if ok:
                return True
            print("[BackendInput] 后台按键失败，尝试前台 pyautogui 降级")
            return self._fallback_key(key)
        except Exception as exc:
            print(f"[BackendInput] send_key 异常: {exc}")
            return self._fallback_key(key)

    def send_text(self, hwnd: int, text: str) -> bool:
        """
        向指定窗口逐字符发送文本。
        使用 WM_CHAR 消息，适合输入普通可见字符。
        """
        hwnd = hwnd or self._bound_hwnd
        if hwnd is None or hwnd == 0:
            print("[BackendInput] send_text: 未指定有效的窗口句柄")
            return False

        try:
            for ch in text:
                char_code = ord(ch)
                lparam = 0x00000001
                ok = self._post_or_send(hwnd, WM_CHAR, char_code, lparam)
                if not ok:
                    # 单字符失败也尝试前台降级
                    if _HAS_PYAUTOGUI and pyautogui is not None:
                        pyautogui.typewrite(ch, interval=0.01)
                    else:
                        return False
                time.sleep(0.01)
            return True
        except Exception as exc:
            print(f"[BackendInput] send_text 异常: {exc}")
            return self._fallback_text(text)

    # ------------------------------------------------------------------
    # 前台降级（备用）
    # ------------------------------------------------------------------
    def _fallback_click(self, x: int, y: int, button: str = "left") -> bool:
        """前台鼠标点击降级。"""
        if not _HAS_PYAUTOGUI or pyautogui is None:
            print("[BackendInput] pyautogui 不可用，无法执行前台点击")
            return False
        try:
            if button == "left":
                pyautogui.click(x, y)
            elif button == "right":
                pyautogui.rightClick(x, y)
            elif button == "middle":
                pyautogui.middleClick(x, y)
            else:
                return False
            return True
        except Exception as exc:
            print(f"[BackendInput] 前台点击降级失败: {exc}")
            return False

    def _fallback_move(self, x: int, y: int) -> bool:
        """前台鼠标移动降级。"""
        if not _HAS_PYAUTOGUI or pyautogui is None:
            print("[BackendInput] pyautogui 不可用，无法执行前台移动")
            return False
        try:
            pyautogui.moveTo(x, y)
            return True
        except Exception as exc:
            print(f"[BackendInput] 前台移动降级失败: {exc}")
            return False

    def _fallback_scroll(self, delta: int) -> bool:
        """前台鼠标滚动降级。"""
        if not _HAS_PYAUTOGUI or pyautogui is None:
            print("[BackendInput] pyautogui 不可用，无法执行前台滚动")
            return False
        try:
            pyautogui.scroll(delta * WHEEL_DELTA)
            return True
        except Exception as exc:
            print(f"[BackendInput] 前台滚动降级失败: {exc}")
            return False

    def _fallback_key(self, key: str) -> bool:
        """前台按键降级。"""
        if not _HAS_PYAUTOGUI or pyautogui is None:
            print("[BackendInput] pyautogui 不可用，无法执行前台按键")
            return False
        try:
            # pyautogui 键名映射差异处理
            pg_key = key.lower()
            if pg_key in ("enter", "return"):
                pg_key = "return"
            elif pg_key == "esc":
                pg_key = "escape"
            elif pg_key == "ctrl":
                pg_key = "ctrl"
            elif pg_key == "alt":
                pg_key = "alt"
            elif pg_key == "shift":
                pg_key = "shift"
            pyautogui.press(pg_key)
            return True
        except Exception as exc:
            print(f"[BackendInput] 前台按键降级失败: {exc}")
            return False

    def _fallback_text(self, text: str) -> bool:
        """前台文本输入降级。"""
        if not _HAS_PYAUTOGUI or pyautogui is None:
            print("[BackendInput] pyautogui 不可用，无法执行前台文本输入")
            return False
        try:
            pyautogui.typewrite(text, interval=0.01)
            return True
        except Exception as exc:
            print(f"[BackendInput] 前台文本降级失败: {exc}")
            return False


# 全局单例实例
_backend_input_instance: Optional[BackendInput] = None


def get_backend_input() -> BackendInput:
    """获取 BackendInput 全局单例。"""
    global _backend_input_instance
    if _backend_input_instance is None:
        _backend_input_instance = BackendInput()
    return _backend_input_instance
