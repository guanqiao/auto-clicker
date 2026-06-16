# -*- coding: utf-8 -*-
"""
COM插件加载模块
支持加载和调用COM组件，如大漠插件、超级模块等商业插件
对标按键精灵的插件调用方式

核心功能：
- 加载COM组件（支持 ProgID 和 CLSID）
- 调用COM对象的方法和属性
- 支持大漠插件的常用接口封装
- 统一的错误处理和日志记录

注意：
- 需要安装 pywin32 库 (pip install pywin32)
- COM组件需要已注册到系统中
"""

import sys
import threading
from typing import Optional, Dict, Any, Tuple, List
import warnings

try:
    import win32com.client
    import pythoncom
    WIN32COM_AVAILABLE = True
except ImportError:
    WIN32COM_AVAILABLE = False


class ComPlugin:
    """
    COM插件封装类
    提供统一的接口来操作COM对象
    """

    def __init__(self, prog_id: str, clsid: str = "", use_dispatch: bool = True):
        """
        初始化COM插件

        Args:
            prog_id: COM组件的ProgID（如 "dm.dmsoft"）
            clsid: COM组件的CLSID（可选）
            use_dispatch: 是否使用Dispatch方式加载
        """
        self.prog_id = prog_id
        self.clsid = clsid
        self.use_dispatch = use_dispatch
        self._com_object = None
        self._lock = threading.Lock()
        self._initialized = False
        self._error_info = ""

    def initialize(self) -> bool:
        """初始化COM插件，加载COM对象"""
        if not WIN32COM_AVAILABLE:
            self._error_info = "pywin32 模块未安装，请执行: pip install pywin32"
            return False

        with self._lock:
            if self._initialized:
                return True

            try:
                pythoncom.CoInitialize()

                if self.use_dispatch:
                    if self.prog_id:
                        self._com_object = win32com.client.Dispatch(self.prog_id)
                    elif self.clsid:
                        self._com_object = win32com.client.Dispatch(self.clsid)
                    else:
                        self._error_info = "必须提供 ProgID 或 CLSID"
                        return False
                else:
                    if self.clsid:
                        self._com_object = win32com.client.GetActiveObject(self.clsid)
                    else:
                        self._com_object = win32com.client.GetActiveObject(self.prog_id)

                self._initialized = True
                return True

            except Exception as e:
                self._error_info = f"加载COM组件失败: {e}"
                return False

    def shutdown(self) -> bool:
        """关闭COM插件，释放资源"""
        with self._lock:
            if self._com_object:
                try:
                    del self._com_object
                    self._com_object = None
                    pythoncom.CoUninitialize()
                except Exception:
                    pass

            self._initialized = False
            return True

    def call_method(self, method_name: str, *args, **kwargs) -> Any:
        """
        调用COM对象的方法

        Args:
            method_name: 方法名称
            *args: 位置参数
            **kwargs: 关键字参数

        Returns:
            方法执行结果
        """
        if not self._initialized or not self._com_object:
            raise RuntimeError(f"COM插件未初始化: {self._error_info}")

        with self._lock:
            try:
                method = getattr(self._com_object, method_name)
                return method(*args, **kwargs)
            except AttributeError:
                raise AttributeError(f"COM对象没有方法 '{method_name}'")
            except Exception as e:
                raise RuntimeError(f"调用方法 '{method_name}' 失败: {e}")

    def get_property(self, prop_name: str) -> Any:
        """获取COM对象的属性"""
        if not self._initialized or not self._com_object:
            raise RuntimeError(f"COM插件未初始化: {self._error_info}")

        with self._lock:
            try:
                return getattr(self._com_object, prop_name)
            except AttributeError:
                raise AttributeError(f"COM对象没有属性 '{prop_name}'")

    def set_property(self, prop_name: str, value: Any):
        """设置COM对象的属性"""
        if not self._initialized or not self._com_object:
            raise RuntimeError(f"COM插件未初始化: {self._error_info}")

        with self._lock:
            try:
                setattr(self._com_object, prop_name, value)
            except AttributeError:
                raise AttributeError(f"COM对象没有属性 '{prop_name}'")
            except Exception as e:
                raise RuntimeError(f"设置属性 '{prop_name}' 失败: {e}")

    def is_available(self) -> bool:
        """检查COM插件是否可用"""
        return self._initialized and self._com_object is not None

    def get_error_info(self) -> str:
        """获取错误信息"""
        return self._error_info


class DaMoPlugin(ComPlugin):
    """
    大漠插件封装类
    提供大漠插件的常用接口封装，方便脚本调用

    大漠插件常用接口：
    - FindPic: 找图
    - FindColor: 找色
    - FindStr: 找字
    - MoveTo: 移动鼠标
    - LeftClick: 左键点击
    - RightClick: 右键点击
    - KeyPress: 按键
    - BindWindow: 绑定窗口
    - UnBindWindow: 解绑窗口
    """

    def __init__(self, prog_id: str = "dm.dmsoft"):
        super().__init__(prog_id)
        self._binded_hwnd = 0

    def bind_window(self, hwnd: int, display_mode: str = "normal",
                    mouse_mode: str = "normal", key_mode: str = "normal",
                    public_mode: str = "") -> bool:
        """
        绑定窗口

        Args:
            hwnd: 窗口句柄
            display_mode: 显示模式（normal/gdi/gdi2/d3d/d3d2）
            mouse_mode: 鼠标模式（normal/windows/windows2/direct）
            key_mode: 键盘模式（normal/windows/windows2/direct）
            public_mode: 公共模式

        Returns:
            是否成功
        """
        try:
            result = self.call_method("BindWindow", hwnd, display_mode,
                                     mouse_mode, key_mode, public_mode)
            if result == 1:
                self._binded_hwnd = hwnd
                return True
            return False
        except Exception:
            return False

    def unbind_window(self) -> bool:
        """解绑窗口"""
        try:
            result = self.call_method("UnBindWindow")
            self._binded_hwnd = 0
            return result == 1
        except Exception:
            return False

    def find_pic(self, x1: int, y1: int, x2: int, y2: int,
                 pic_path: str, delta_color: str, similarity: float,
                 dir_flag: int = 0) -> Tuple[int, int]:
        """
        在指定区域查找图像

        Args:
            x1, y1: 左上角坐标
            x2, y2: 右下角坐标
            pic_path: 图片路径（支持多个图片用|分隔）
            delta_color: 颜色偏差（如 "000000"）
            similarity: 相似度 (0-1)
            dir_flag: 查找方向（0=从左到右从上到下，1=从右到左，2=从上到下，3=从下到上）

        Returns:
            (x, y) 找到的坐标，未找到返回 (-1, -1)
        """
        try:
            result = self.call_method(
                "FindPic", x1, y1, x2, y2, pic_path, delta_color, similarity, dir_flag
            )
            parts = str(result).split("|")
            if len(parts) >= 2:
                return (int(parts[0]), int(parts[1]))
            return (-1, -1)
        except Exception:
            return (-1, -1)

    def find_color(self, x1: int, y1: int, x2: int, y2: int,
                   color: str, delta_color: str, similarity: float,
                   dir_flag: int = 0) -> Tuple[int, int]:
        """
        在指定区域查找颜色

        Args:
            x1, y1: 左上角坐标
            x2, y2: 右下角坐标
            color: 颜色值（如 "FF0000"）
            delta_color: 颜色偏差
            similarity: 相似度
            dir_flag: 查找方向

        Returns:
            (x, y) 找到的坐标，未找到返回 (-1, -1)
        """
        try:
            result = self.call_method(
                "FindColor", x1, y1, x2, y2, color, delta_color, similarity, dir_flag
            )
            parts = str(result).split("|")
            if len(parts) >= 2:
                return (int(parts[0]), int(parts[1]))
            return (-1, -1)
        except Exception:
            return (-1, -1)

    def find_str(self, x1: int, y1: int, x2: int, y2: int,
                 text: str, color_format: str, similarity: float,
                 dir_flag: int = 0) -> Tuple[int, int]:
        """
        在指定区域查找文字

        Args:
            x1, y1: 左上角坐标
            x2, y2: 右下角坐标
            text: 要查找的文字
            color_format: 颜色格式（如 "ffffff-000000"）
            similarity: 相似度
            dir_flag: 查找方向

        Returns:
            (x, y) 找到的坐标，未找到返回 (-1, -1)
        """
        try:
            result = self.call_method(
                "FindStr", x1, y1, x2, y2, text, color_format, similarity, dir_flag
            )
            parts = str(result).split("|")
            if len(parts) >= 2:
                return (int(parts[0]), int(parts[1]))
            return (-1, -1)
        except Exception:
            return (-1, -1)

    def move_to(self, x: int, y: int) -> bool:
        """移动鼠标到指定坐标"""
        try:
            return self.call_method("MoveTo", x, y) == 1
        except Exception:
            return False

    def left_click(self, x: int = 0, y: int = 0) -> bool:
        """左键点击（指定坐标或当前位置）"""
        try:
            if x == 0 and y == 0:
                return self.call_method("LeftClick") == 1
            return self.call_method("LeftClick", x, y) == 1
        except Exception:
            return False

    def right_click(self, x: int = 0, y: int = 0) -> bool:
        """右键点击"""
        try:
            if x == 0 and y == 0:
                return self.call_method("RightClick") == 1
            return self.call_method("RightClick", x, y) == 1
        except Exception:
            return False

    def key_press(self, key: str) -> bool:
        """按下并释放按键"""
        try:
            return self.call_method("KeyPress", key) == 1
        except Exception:
            return False

    def key_down(self, key: str) -> bool:
        """按下按键（不释放）"""
        try:
            return self.call_method("KeyDown", key) == 1
        except Exception:
            return False

    def key_up(self, key: str) -> bool:
        """释放按键"""
        try:
            return self.call_method("KeyUp", key) == 1
        except Exception:
            return False

    def get_pixel_color(self, x: int, y: int) -> str:
        """获取指定坐标的颜色"""
        try:
            return str(self.call_method("GetColor", x, y))
        except Exception:
            return ""

    def get_window_size(self, hwnd: int = 0) -> Tuple[int, int]:
        """获取窗口大小"""
        try:
            target_hwnd = hwnd if hwnd != 0 else self._binded_hwnd
            if target_hwnd == 0:
                return (0, 0)
            result = self.call_method("GetWindowSize", target_hwnd)
            parts = str(result).split("|")
            if len(parts) >= 2:
                return (int(parts[0]), int(parts[1]))
            return (0, 0)
        except Exception:
            return (0, 0)

    def get_mouse_pos(self) -> Tuple[int, int]:
        """获取鼠标位置"""
        try:
            result = self.call_method("GetCursorPos")
            parts = str(result).split("|")
            if len(parts) >= 2:
                return (int(parts[0]), int(parts[1]))
            return (0, 0)
        except Exception:
            return (0, 0)


class ComPluginManager:
    """
    COM插件管理器
    管理多个COM插件的加载和调用
    """

    def __init__(self):
        self._plugins: Dict[str, ComPlugin] = {}
        self._lock = threading.Lock()

    def load_plugin(self, name: str, prog_id: str, clsid: str = "") -> bool:
        """
        加载COM插件

        Args:
            name: 插件名称（用于标识）
            prog_id: ProgID
            clsid: CLSID（可选）

        Returns:
            是否成功
        """
        with self._lock:
            if name in self._plugins:
                warnings.warn(f"COM插件 '{name}' 已存在，将被覆盖", RuntimeWarning)

            plugin = ComPlugin(prog_id, clsid)
            if plugin.initialize():
                self._plugins[name] = plugin
                return True
            return False

    def load_damo_plugin(self, name: str = "dm", prog_id: str = "dm.dmsoft") -> bool:
        """
        加载大漠插件

        Args:
            name: 插件名称
            prog_id: 大漠插件的ProgID

        Returns:
            是否成功
        """
        with self._lock:
            if name in self._plugins:
                warnings.warn(f"COM插件 '{name}' 已存在，将被覆盖", RuntimeWarning)

            plugin = DaMoPlugin(prog_id)
            if plugin.initialize():
                self._plugins[name] = plugin
                return True
            return False

    def get_plugin(self, name: str) -> Optional[ComPlugin]:
        """获取指定名称的COM插件"""
        with self._lock:
            return self._plugins.get(name)

    def get_damo_plugin(self, name: str = "dm") -> Optional[DaMoPlugin]:
        """获取大漠插件实例"""
        plugin = self.get_plugin(name)
        if isinstance(plugin, DaMoPlugin):
            return plugin
        return None

    def unload_plugin(self, name: str) -> bool:
        """卸载指定名称的COM插件"""
        with self._lock:
            plugin = self._plugins.pop(name, None)
            if plugin:
                plugin.shutdown()
                return True
            return False

    def unload_all(self):
        """卸载所有COM插件"""
        with self._lock:
            for plugin in self._plugins.values():
                plugin.shutdown()
            self._plugins.clear()

    def list_plugins(self) -> List[Dict[str, Any]]:
        """列出所有已加载的COM插件"""
        with self._lock:
            return [
                {
                    "name": name,
                    "prog_id": plugin.prog_id,
                    "clsid": plugin.clsid,
                    "available": plugin.is_available(),
                    "error_info": plugin.get_error_info(),
                    "type": "DaMo" if isinstance(plugin, DaMoPlugin) else "Generic"
                }
                for name, plugin in self._plugins.items()
            ]


_com_plugin_manager: Optional[ComPluginManager] = None


def get_com_plugin_manager() -> ComPluginManager:
    """获取COM插件管理器单例"""
    global _com_plugin_manager
    if _com_plugin_manager is None:
        _com_plugin_manager = ComPluginManager()
    return _com_plugin_manager


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="COM插件测试工具")
    parser.add_argument("--prog-id", default="dm.dmsoft", help="COM组件的ProgID")
    parser.add_argument("--test-damo", action="store_true", help="测试大漠插件")
    parser.add_argument("--test-generic", action="store_true", help="测试通用COM组件")
    args = parser.parse_args()

    if not WIN32COM_AVAILABLE:
        print("错误: pywin32 模块未安装")
        print("请执行: pip install pywin32")
        sys.exit(1)

    manager = get_com_plugin_manager()

    if args.test_damo:
        print(f"尝试加载大漠插件: {args.prog_id}")
        success = manager.load_damo_plugin("dm", args.prog_id)
        if success:
            print("大漠插件加载成功")
            dm = manager.get_damo_plugin("dm")
            if dm:
                print(f"版本信息: {dm.call_method('Ver')}")
                print("插件列表:", manager.list_plugins())
        else:
            dm = manager.get_damo_plugin("dm")
            print(f"大漠插件加载失败: {dm.get_error_info() if dm else '未知错误'}")

    if args.test_generic:
        print(f"尝试加载通用COM组件: {args.prog_id}")
        success = manager.load_plugin("test", args.prog_id)
        if success:
            print("COM组件加载成功")
            plugin = manager.get_plugin("test")
            if plugin:
                print("插件列表:", manager.list_plugins())
        else:
            plugin = manager.get_plugin("test")
            print(f"加载失败: {plugin.get_error_info() if plugin else '未知错误'}")