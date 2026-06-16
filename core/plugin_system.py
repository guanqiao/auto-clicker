# -*- coding: utf-8 -*-
"""
插件系统模块
支持动态加载插件，类似按键精灵的 Plugin.插件名.方法名() 调用方式
"""

import abc
import importlib.util
import os
import sys
import threading
import time
import warnings
from typing import Any, Dict, List, Optional, Tuple

# 尝试导入可选依赖
try:
    import pyautogui
    _PYAUTOGUI_AVAILABLE = True
except Exception:
    pyautogui = None
    _PYAUTOGUI_AVAILABLE = False

try:
    from PIL import Image, ImageGrab
    _PIL_AVAILABLE = True
except Exception:
    Image = None
    ImageGrab = None
    _PIL_AVAILABLE = False

# 尝试导入已有的 window_manager 和 image_finder（用于内置插件复用）
try:
    from core.window_manager import WindowManager
    _WM_AVAILABLE = True
except Exception:
    WindowManager = None
    _WM_AVAILABLE = False

try:
    from core.image_finder import get_image_finder
    _IF_AVAILABLE = True
except Exception:
    get_image_finder = None
    _IF_AVAILABLE = False


# ---------------------------------------------------------------------------
# PluginBase 抽象基类
# ---------------------------------------------------------------------------
class PluginBase(abc.ABC):
    """
    插件抽象基类。
    所有插件必须继承此类并实现抽象方法。
    """

    name: str = ""
    version: str = "1.0.0"
    description: str = ""
    author: str = ""

    @abc.abstractmethod
    def initialize(self) -> bool:
        """初始化插件，返回是否成功。"""
        ...

    @abc.abstractmethod
    def shutdown(self) -> bool:
        """关闭插件，返回是否成功。"""
        ...

    @abc.abstractmethod
    def get_methods(self) -> List[str]:
        """返回插件提供的方法名称列表。"""
        ...

    @abc.abstractmethod
    def call_method(self, method_name: str, *args, **kwargs) -> Any:
        """调用插件方法，返回方法执行结果。"""
        ...


# ---------------------------------------------------------------------------
# PluginManager（单例）
# ---------------------------------------------------------------------------
class PluginManager:
    """
    插件管理器（单例）。
    统一管理所有插件的注册、注销、调用和动态加载。
    """

    _instance: Optional["PluginManager"] = None
    _instance_lock = threading.Lock()

    def __new__(cls) -> "PluginManager":
        if cls._instance is None:
            with cls._instance_lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self):
        if hasattr(self, "_initialized") and self._initialized:
            return
        self._initialized = True

        self.plugins: Dict[str, PluginBase] = {}
        self._lock = threading.Lock()

    # ------------------------------------------------------------------
    # 注册 / 注销 / 查询
    # ------------------------------------------------------------------
    def register_plugin(self, plugin: PluginBase) -> bool:
        """注册插件。"""
        try:
            if not isinstance(plugin, PluginBase):
                warnings.warn("register_plugin: 传入的对象不是 PluginBase 子类", RuntimeWarning)
                return False
            name = plugin.name
            if not name:
                warnings.warn("register_plugin: 插件名称为空", RuntimeWarning)
                return False
            with self._lock:
                if name in self.plugins:
                    warnings.warn(f"register_plugin: 插件 '{name}' 已存在，将被覆盖", RuntimeWarning)
                self.plugins[name] = plugin
            plugin.initialize()
            return True
        except Exception as e:
            warnings.warn(f"register_plugin 异常: {e}", RuntimeWarning)
            return False

    def unregister_plugin(self, name: str) -> bool:
        """注销插件。"""
        try:
            with self._lock:
                plugin = self.plugins.pop(name, None)
            if plugin is not None:
                plugin.shutdown()
                return True
            return False
        except Exception as e:
            warnings.warn(f"unregister_plugin 异常: {e}", RuntimeWarning)
            return False

    def get_plugin(self, name: str) -> Optional[PluginBase]:
        """获取指定名称的插件实例。"""
        with self._lock:
            return self.plugins.get(name)

    def list_plugins(self) -> List[dict]:
        """列出所有已注册插件的信息。"""
        with self._lock:
            return [
                {
                    "name": p.name,
                    "version": p.version,
                    "description": p.description,
                    "author": p.author,
                    "methods": p.get_methods(),
                }
                for p in self.plugins.values()
            ]

    # ------------------------------------------------------------------
    # 方法调用
    # ------------------------------------------------------------------
    def call_plugin_method(self, plugin_name: str, method_name: str, *args, **kwargs) -> Any:
        """
        调用插件方法，类似 Plugin.Window.Find() 的调用方式。
        """
        try:
            plugin = self.get_plugin(plugin_name)
            if plugin is None:
                raise RuntimeError(f"插件 '{plugin_name}' 未注册")
            return plugin.call_method(method_name, *args, **kwargs)
        except Exception as e:
            warnings.warn(f"call_plugin_method 异常: {e}", RuntimeWarning)
            raise

    # ------------------------------------------------------------------
    # 动态加载
    # ------------------------------------------------------------------
    def load_plugin_from_file(self, filepath: str) -> bool:
        """从 Python 文件动态加载插件。"""
        try:
            if not os.path.isfile(filepath):
                warnings.warn(f"load_plugin_from_file: 文件不存在 {filepath}", RuntimeWarning)
                return False

            module_name = os.path.splitext(os.path.basename(filepath))[0]
            # 避免模块名冲突
            unique_name = f"__ac_plugin_{module_name}_{id(self)}__"
            spec = importlib.util.spec_from_file_location(unique_name, filepath)
            if spec is None or spec.loader is None:
                warnings.warn(f"load_plugin_from_file: 无法加载模块 {filepath}", RuntimeWarning)
                return False

            module = importlib.util.module_from_spec(spec)
            sys.modules[unique_name] = module
            spec.loader.exec_module(module)

            # 查找模块中 PluginBase 的子类实例或类
            plugin_instance = None
            for attr_name in dir(module):
                attr = getattr(module, attr_name)
                if isinstance(attr, type) and issubclass(attr, PluginBase) and attr is not PluginBase:
                    plugin_instance = attr()
                    break
                elif isinstance(attr, PluginBase) and not isinstance(attr, type):
                    plugin_instance = attr
                    break

            if plugin_instance is None:
                warnings.warn(f"load_plugin_from_file: 在 {filepath} 中未找到 PluginBase 子类", RuntimeWarning)
                return False

            return self.register_plugin(plugin_instance)
        except Exception as e:
            warnings.warn(f"load_plugin_from_file 异常: {e}", RuntimeWarning)
            return False

    def load_builtin_plugins(self) -> None:
        """加载所有内置插件。"""
        builtins = [
            WindowPlugin(),
            PicPlugin(),
            SysPlugin(),
            MousePlugin(),
            KeyboardPlugin(),
        ]
        for plugin in builtins:
            try:
                self.register_plugin(plugin)
            except Exception as e:
                warnings.warn(f"load_builtin_plugins: 加载 {plugin.name} 失败: {e}", RuntimeWarning)


# ---------------------------------------------------------------------------
# 全局实例获取函数
# ---------------------------------------------------------------------------
_plugin_manager_instance: Optional[PluginManager] = None
_plugin_manager_lock = threading.Lock()


def get_plugin_manager() -> PluginManager:
    """获取 PluginManager 全局单例。"""
    global _plugin_manager_instance
    if _plugin_manager_instance is None:
        with _plugin_manager_lock:
            if _plugin_manager_instance is None:
                _plugin_manager_instance = PluginManager()
    return _plugin_manager_instance


# ---------------------------------------------------------------------------
# 内置插件实现
# ---------------------------------------------------------------------------

class WindowPlugin(PluginBase):
    """窗口插件 - 提供窗口查找、激活、枚举等功能。"""

    name = "Window"
    version = "1.0.0"
    description = "窗口管理插件，支持查找、激活、枚举窗口"
    author = "AutoClicker"

    def __init__(self):
        self._wm = WindowManager() if _WM_AVAILABLE else None

    def initialize(self) -> bool:
        return True

    def shutdown(self) -> bool:
        return True

    def get_methods(self) -> List[str]:
        return [
            "Find", "FindByTitle", "Activate", "GetRect",
            "SetPos", "GetTitle", "Close", "ListAll",
        ]

    def call_method(self, method_name: str, *args, **kwargs) -> Any:
        try:
            method_name = method_name.lower()
            if method_name == "find":
                return self.Find(*args, **kwargs)
            elif method_name == "findbytitle":
                return self.FindByTitle(*args, **kwargs)
            elif method_name == "activate":
                return self.Activate(*args, **kwargs)
            elif method_name == "getrect":
                return self.GetRect(*args, **kwargs)
            elif method_name == "setpos":
                return self.SetPos(*args, **kwargs)
            elif method_name == "gettitle":
                return self.GetTitle(*args, **kwargs)
            elif method_name == "close":
                return self.Close(*args, **kwargs)
            elif method_name == "listall":
                return self.ListAll(*args, **kwargs)
            else:
                raise AttributeError(f"WindowPlugin 没有方法 '{method_name}'")
        except Exception as e:
            warnings.warn(f"WindowPlugin.call_method 异常: {e}", RuntimeWarning)
            raise

    def Find(self, title: str, class_name: str = "") -> int:
        """通过标题或类名查找窗口句柄。"""
        try:
            if self._wm:
                return self._wm.find_window(title=title, class_name=class_name)
            return 0
        except Exception as e:
            warnings.warn(f"WindowPlugin.Find 异常: {e}", RuntimeWarning)
            return 0

    def FindByTitle(self, keyword: str) -> List[dict]:
        """模糊查找包含关键字的窗口。"""
        try:
            if self._wm:
                return self._wm.find_windows_by_title(keyword)
            return []
        except Exception as e:
            warnings.warn(f"WindowPlugin.FindByTitle 异常: {e}", RuntimeWarning)
            return []

    def Activate(self, hwnd: int) -> bool:
        """激活指定窗口。"""
        try:
            if self._wm:
                return self._wm.activate_window(hwnd)
            return False
        except Exception as e:
            warnings.warn(f"WindowPlugin.Activate 异常: {e}", RuntimeWarning)
            return False

    def GetRect(self, hwnd: int) -> dict:
        """获取窗口位置和大小。"""
        try:
            if self._wm:
                return self._wm.get_window_rect(hwnd)
            return {"left": 0, "top": 0, "right": 0, "bottom": 0, "width": 0, "height": 0}
        except Exception as e:
            warnings.warn(f"WindowPlugin.GetRect 异常: {e}", RuntimeWarning)
            return {"left": 0, "top": 0, "right": 0, "bottom": 0, "width": 0, "height": 0}

    def SetPos(self, hwnd: int, x: int, y: int, w: int, h: int) -> bool:
        """设置窗口位置和大小。"""
        try:
            if self._wm:
                return self._wm.set_window_pos(hwnd, x, y, w, h)
            return False
        except Exception as e:
            warnings.warn(f"WindowPlugin.SetPos 异常: {e}", RuntimeWarning)
            return False

    def GetTitle(self, hwnd: int) -> str:
        """获取窗口标题。"""
        try:
            if self._wm:
                return self._wm.get_window_title(hwnd)
            return ""
        except Exception as e:
            warnings.warn(f"WindowPlugin.GetTitle 异常: {e}", RuntimeWarning)
            return ""

    def Close(self, hwnd: int) -> bool:
        """关闭窗口。"""
        try:
            if self._wm:
                return self._wm.close_window(hwnd)
            return False
        except Exception as e:
            warnings.warn(f"WindowPlugin.Close 异常: {e}", RuntimeWarning)
            return False

    def ListAll(self) -> List[dict]:
        """枚举所有可见窗口。"""
        try:
            if self._wm:
                return self._wm.list_all_windows()
            return []
        except Exception as e:
            warnings.warn(f"WindowPlugin.ListAll 异常: {e}", RuntimeWarning)
            return []


class PicPlugin(PluginBase):
    """图像插件 - 提供截图、找色、找图等功能。"""

    name = "Pic"
    version = "1.0.0"
    description = "图像处理插件，支持截图、找色、找图"
    author = "AutoClicker"

    def __init__(self):
        self._finder = get_image_finder() if _IF_AVAILABLE else None

    def initialize(self) -> bool:
        return True

    def shutdown(self) -> bool:
        return True

    def get_methods(self) -> List[str]:
        return ["PrintScreen", "FindColor", "GetColor", "FindPic"]

    def call_method(self, method_name: str, *args, **kwargs) -> Any:
        try:
            method_name = method_name.lower()
            if method_name == "printscreen":
                return self.PrintScreen(*args, **kwargs)
            elif method_name == "findcolor":
                return self.FindColor(*args, **kwargs)
            elif method_name == "getcolor":
                return self.GetColor(*args, **kwargs)
            elif method_name == "findpic":
                return self.FindPic(*args, **kwargs)
            else:
                raise AttributeError(f"PicPlugin 没有方法 '{method_name}'")
        except Exception as e:
            warnings.warn(f"PicPlugin.call_method 异常: {e}", RuntimeWarning)
            raise

    def PrintScreen(self, region: tuple = None) -> str:
        """截取屏幕截图并保存，返回保存路径。"""
        try:
            if not _PIL_AVAILABLE or ImageGrab is None:
                warnings.warn("Pillow 未安装，无法截图", RuntimeWarning)
                return ""
            screenshot = ImageGrab.grab(bbox=region)
            # 保存到临时目录
            temp_dir = os.path.join(os.path.expanduser("~"), "AutoClicker", "screenshots")
            os.makedirs(temp_dir, exist_ok=True)
            filename = time.strftime("screenshot_%Y%m%d_%H%M%S.png")
            filepath = os.path.join(temp_dir, filename)
            screenshot.save(filepath)
            return filepath
        except Exception as e:
            warnings.warn(f"PicPlugin.PrintScreen 异常: {e}", RuntimeWarning)
            return ""

    def FindColor(self, x1: int, y1: int, x2: int, y2: int, color: str) -> tuple:
        """在指定区域查找颜色，返回 (x, y) 或 (-1, -1)。"""
        try:
            if self._finder:
                # 解析颜色字符串如 "#FF0000" 或 "255,0,0"
                rgb = self._parse_color(color)
                if rgb is None:
                    return (-1, -1)
                result = self._finder.find_color(rgb, region=(x1, y1, x2, y2))
                if result.found:
                    return (result.x, result.y)
            return (-1, -1)
        except Exception as e:
            warnings.warn(f"PicPlugin.FindColor 异常: {e}", RuntimeWarning)
            return (-1, -1)

    def GetColor(self, x: int, y: int) -> str:
        """获取指定坐标的颜色，返回十六进制字符串如 #FF0000。"""
        try:
            if self._finder:
                r, g, b = self._finder.get_pixel_color(x, y)
                return f"#{r:02X}{g:02X}{b:02X}"
            return "#000000"
        except Exception as e:
            warnings.warn(f"PicPlugin.GetColor 异常: {e}", RuntimeWarning)
            return "#000000"

    def FindPic(self, x1: int, y1: int, x2: int, y2: int, pic_path: str) -> tuple:
        """在指定区域查找图片，返回 (x, y) 或 (-1, -1)。"""
        try:
            if self._finder and os.path.isfile(pic_path):
                result = self._finder.find_image(pic_path, region=(x1, y1, x2, y2))
                if result.found:
                    return (result.x, result.y)
            return (-1, -1)
        except Exception as e:
            warnings.warn(f"PicPlugin.FindPic 异常: {e}", RuntimeWarning)
            return (-1, -1)

    @staticmethod
    def _parse_color(color: str) -> Optional[Tuple[int, int, int]]:
        """解析颜色字符串为 RGB 元组。"""
        try:
            color = color.strip()
            if color.startswith("#"):
                color = color[1:]
                if len(color) == 6:
                    return (int(color[0:2], 16), int(color[2:4], 16), int(color[4:6], 16))
            parts = color.split(",")
            if len(parts) == 3:
                return (int(parts[0]), int(parts[1]), int(parts[2]))
        except Exception:
            pass
        return None


class SysPlugin(PluginBase):
    """系统插件 - 提供屏幕尺寸、时间、鼠标位置、系统版本等信息。"""

    name = "Sys"
    version = "1.0.0"
    description = "系统信息插件，提供屏幕尺寸、时间、鼠标位置等"
    author = "AutoClicker"

    def initialize(self) -> bool:
        return True

    def shutdown(self) -> bool:
        return True

    def get_methods(self) -> List[str]:
        return ["GetScreenSize", "GetTime", "GetCursorPos", "GetOSVersion"]

    def call_method(self, method_name: str, *args, **kwargs) -> Any:
        try:
            method_name = method_name.lower()
            if method_name == "getscreensize":
                return self.GetScreenSize(*args, **kwargs)
            elif method_name == "gettime":
                return self.GetTime(*args, **kwargs)
            elif method_name == "getcursorpos":
                return self.GetCursorPos(*args, **kwargs)
            elif method_name == "getosversion":
                return self.GetOSVersion(*args, **kwargs)
            else:
                raise AttributeError(f"SysPlugin 没有方法 '{method_name}'")
        except Exception as e:
            warnings.warn(f"SysPlugin.call_method 异常: {e}", RuntimeWarning)
            raise

    def GetScreenSize(self) -> tuple:
        """获取屏幕尺寸。"""
        try:
            if _PYAUTOGUI_AVAILABLE and pyautogui is not None:
                return pyautogui.size()
            return (1920, 1080)
        except Exception as e:
            warnings.warn(f"SysPlugin.GetScreenSize 异常: {e}", RuntimeWarning)
            return (1920, 1080)

    def GetTime(self) -> str:
        """获取当前时间字符串。"""
        try:
            return time.strftime("%Y-%m-%d %H:%M:%S")
        except Exception as e:
            warnings.warn(f"SysPlugin.GetTime 异常: {e}", RuntimeWarning)
            return ""

    def GetCursorPos(self) -> tuple:
        """获取当前鼠标坐标。"""
        try:
            if _PYAUTOGUI_AVAILABLE and pyautogui is not None:
                return pyautogui.position()
            return (0, 0)
        except Exception as e:
            warnings.warn(f"SysPlugin.GetCursorPos 异常: {e}", RuntimeWarning)
            return (0, 0)

    def GetOSVersion(self) -> str:
        """获取操作系统版本信息。"""
        try:
            return f"{sys.platform} {sys.version}"
        except Exception as e:
            warnings.warn(f"SysPlugin.GetOSVersion 异常: {e}", RuntimeWarning)
            return "Unknown"


class MousePlugin(PluginBase):
    """鼠标插件 - 提供鼠标点击、移动、滚轮等功能。"""

    name = "Mouse"
    version = "1.0.0"
    description = "鼠标控制插件，支持点击、移动、滚轮"
    author = "AutoClicker"

    def initialize(self) -> bool:
        return True

    def shutdown(self) -> bool:
        return True

    def get_methods(self) -> List[str]:
        return ["Click", "Move", "GetPos", "Wheel"]

    def call_method(self, method_name: str, *args, **kwargs) -> Any:
        try:
            method_name = method_name.lower()
            if method_name == "click":
                return self.Click(*args, **kwargs)
            elif method_name == "move":
                return self.Move(*args, **kwargs)
            elif method_name == "getpos":
                return self.GetPos(*args, **kwargs)
            elif method_name == "wheel":
                return self.Wheel(*args, **kwargs)
            else:
                raise AttributeError(f"MousePlugin 没有方法 '{method_name}'")
        except Exception as e:
            warnings.warn(f"MousePlugin.call_method 异常: {e}", RuntimeWarning)
            raise

    def Click(self, x: int, y: int, button: str = "left") -> bool:
        """在指定坐标点击鼠标。"""
        try:
            if _PYAUTOGUI_AVAILABLE and pyautogui is not None:
                pyautogui.click(x, y, button=button)
                return True
            return False
        except Exception as e:
            warnings.warn(f"MousePlugin.Click 异常: {e}", RuntimeWarning)
            return False

    def Move(self, x: int, y: int) -> bool:
        """移动鼠标到指定坐标。"""
        try:
            if _PYAUTOGUI_AVAILABLE and pyautogui is not None:
                pyautogui.moveTo(x, y)
                return True
            return False
        except Exception as e:
            warnings.warn(f"MousePlugin.Move 异常: {e}", RuntimeWarning)
            return False

    def GetPos(self) -> tuple:
        """获取当前鼠标位置。"""
        try:
            if _PYAUTOGUI_AVAILABLE and pyautogui is not None:
                return pyautogui.position()
            return (0, 0)
        except Exception as e:
            warnings.warn(f"MousePlugin.GetPos 异常: {e}", RuntimeWarning)
            return (0, 0)

    def Wheel(self, delta: int) -> bool:
        """滚动鼠标滚轮。"""
        try:
            if _PYAUTOGUI_AVAILABLE and pyautogui is not None:
                pyautogui.scroll(delta)
                return True
            return False
        except Exception as e:
            warnings.warn(f"MousePlugin.Wheel 异常: {e}", RuntimeWarning)
            return False


class KeyboardPlugin(PluginBase):
    """键盘插件 - 提供按键按下、释放、发送字符串等功能。"""

    name = "Keyboard"
    version = "1.0.0"
    description = "键盘控制插件，支持按键、发送字符串"
    author = "AutoClicker"

    def initialize(self) -> bool:
        return True

    def shutdown(self) -> bool:
        return True

    def get_methods(self) -> List[str]:
        return ["Press", "Down", "Up", "SendString"]

    def call_method(self, method_name: str, *args, **kwargs) -> Any:
        try:
            method_name = method_name.lower()
            if method_name == "press":
                return self.Press(*args, **kwargs)
            elif method_name == "down":
                return self.Down(*args, **kwargs)
            elif method_name == "up":
                return self.Up(*args, **kwargs)
            elif method_name == "sendstring":
                return self.SendString(*args, **kwargs)
            else:
                raise AttributeError(f"KeyboardPlugin 没有方法 '{method_name}'")
        except Exception as e:
            warnings.warn(f"KeyboardPlugin.call_method 异常: {e}", RuntimeWarning)
            raise

    def Press(self, key: str) -> bool:
        """按下并释放指定按键。"""
        try:
            if _PYAUTOGUI_AVAILABLE and pyautogui is not None:
                pyautogui.press(key)
                return True
            return False
        except Exception as e:
            warnings.warn(f"KeyboardPlugin.Press 异常: {e}", RuntimeWarning)
            return False

    def Down(self, key: str) -> bool:
        """按下指定按键（不释放）。"""
        try:
            if _PYAUTOGUI_AVAILABLE and pyautogui is not None:
                pyautogui.keyDown(key)
                return True
            return False
        except Exception as e:
            warnings.warn(f"KeyboardPlugin.Down 异常: {e}", RuntimeWarning)
            return False

    def Up(self, key: str) -> bool:
        """释放指定按键。"""
        try:
            if _PYAUTOGUI_AVAILABLE and pyautogui is not None:
                pyautogui.keyUp(key)
                return True
            return False
        except Exception as e:
            warnings.warn(f"KeyboardPlugin.Up 异常: {e}", RuntimeWarning)
            return False

    def SendString(self, text: str) -> bool:
        """发送字符串（逐字符输入）。"""
        try:
            if _PYAUTOGUI_AVAILABLE and pyautogui is not None:
                pyautogui.typewrite(text, interval=0.01)
                return True
            return False
        except Exception as e:
            warnings.warn(f"KeyboardPlugin.SendString 异常: {e}", RuntimeWarning)
            return False
