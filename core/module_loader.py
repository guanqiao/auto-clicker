# -*- coding: utf-8 -*-
"""
模块加载器
统一管理模块导入，提供优雅降级机制
"""

import importlib
import sys
import threading
from typing import Any, Dict, Optional, Type, Callable

from core.utils.singleton import Singleton


class ModuleLoader(Singleton):
    """
    模块加载器（单例）
    统一管理模块导入，提供优雅降级机制

    功能：
    - 自动处理可选依赖的导入
    - 提供统一的优雅降级机制
    - 记录模块加载状态
    - 支持模块依赖检查
    """

    def __init__(self):
        """初始化模块加载器"""
        self._loaded_modules: Dict[str, Any] = {}
        self._module_status: Dict[str, bool] = {}  # 模块是否可用
        self._module_errors: Dict[str, str] = {}  # 模块加载错误信息
        self._lock = threading.RLock()

    def load_module(
        self,
        module_name: str,
        required: bool = False,
        package: str = None,
        aliases: Dict[str, str] = None
    ) -> Optional[Any]:
        """
        加载模块

        Args:
            module_name: 模块名称（如 'automation', 'ocr_engine'）
            required: 是否必需（如果为True，导入失败会抛出异常）
            package: 包名（如 'core.services'）
            aliases: 导入别名映射（如 {'ScriptManager': 'Manager'}）

        Returns:
            模块对象，如果导入失败且不是必需模块则返回None

        Raises:
            ImportError: 如果required=True且导入失败
        """
        full_module_name = module_name
        if package:
            full_module_name = f"{package}.{module_name}"

        with self._lock:
            # 如果已经加载过，直接返回
            if full_module_name in self._loaded_modules:
                return self._loaded_modules[full_module_name]

            # 尝试导入模块
            try:
                module = importlib.import_module(full_module_name)
                self._loaded_modules[full_module_name] = module
                self._module_status[full_module_name] = True

                # 处理别名
                if aliases:
                    for original_name, alias_name in aliases.items():
                        if hasattr(module, original_name):
                            setattr(module, alias_name, getattr(module, original_name))

                return module

            except ImportError as e:
                self._module_status[full_module_name] = False
                self._module_errors[full_module_name] = str(e)

                if required:
                    raise ImportError(f"无法加载必需模块 {full_module_name}: {e}")

                return None

    def load_class(
        self,
        module_name: str,
        class_name: str,
        required: bool = False,
        package: str = None
    ) -> Optional[Type]:
        """
        从模块中加载类

        Args:
            module_name: 模块名称
            class_name: 类名称
            required: 是否必需
            package: 包名

        Returns:
            类对象，如果导入失败且不是必需模块则返回None

        Raises:
            ImportError: 如果required=True且导入失败
        """
        module = self.load_module(module_name, required, package)

        if module is None:
            return None

        if hasattr(module, class_name):
            return getattr(module, class_name)

        if required:
            raise ImportError(f"模块 {module_name} 中找不到类 {class_name}")

        return None

    def load_function(
        self,
        module_name: str,
        function_name: str,
        required: bool = False,
        package: str = None
    ) -> Optional[Callable]:
        """
        从模块中加载函数

        Args:
            module_name: 模块名称
            function_name: 函数名称
            required: 是否必需
            package: 包名

        Returns:
            函数对象，如果导入失败且不是必需模块则返回None

        Raises:
            ImportError: 如果required=True且导入失败
        """
        module = self.load_module(module_name, required, package)

        if module is None:
            return None

        if hasattr(module, function_name):
            return getattr(module, function_name)

        if required:
            raise ImportError(f"模块 {module_name} 中找不到函数 {function_name}")

        return None

    def is_module_available(self, module_name: str, package: str = None) -> bool:
        """
        检查模块是否可用

        Args:
            module_name: 模块名称
            package: 包名

        Returns:
            模块是否可用
        """
        full_module_name = module_name
        if package:
            full_module_name = f"{package}.{module_name}"

        with self._lock:
            # 如果已经检查过，直接返回状态
            if full_module_name in self._module_status:
                return self._module_status[full_module_name]

            # 尝试导入以检查可用性
            try:
                importlib.import_module(full_module_name)
                self._module_status[full_module_name] = True
                return True
            except ImportError:
                self._module_status[full_module_name] = False
                return False

    def get_module_error(self, module_name: str, package: str = None) -> Optional[str]:
        """
        获取模块加载错误信息

        Args:
            module_name: 模块名称
            package: 包名

        Returns:
            错误信息，如果没有错误则返回None
        """
        full_module_name = module_name
        if package:
            full_module_name = f"{package}.{module_name}"

        with self._lock:
            return self._module_errors.get(full_module_name)

    def get_loaded_modules(self) -> Dict[str, Any]:
        """
        获取所有已加载的模块

        Returns:
            已加载模块字典
        """
        with self._lock:
            return dict(self._loaded_modules)

    def get_module_status_dict(self) -> Dict[str, bool]:
        """
        获取所有模块的状态

        Returns:
            模块状态字典
        """
        with self._lock:
            return dict(self._module_status)

    def clear_cache(self):
        """
        清除模块缓存（用于测试或重置）
        """
        with self._lock:
            self._loaded_modules.clear()
            self._module_status.clear()
            self._module_errors.clear()

    def preload_core_modules(self):
        """
        预加载核心模块
        加载基础层和服务层的核心模块
        """
        # 基础层模块（必需）
        base_modules = [
            ('event_bus', 'core.base'),
            ('config_manager', 'core.base'),
            ('logger', 'core.base'),
            ('debugger', 'core.base'),
            ('di_container', 'core.base'),
            ('application', 'core.base'),
        ]

        # 服务层模块（可选）- 使用新路径 core.services
        service_modules = [
            ('automation', 'core.services'),
            ('hotkey', 'core.services'),
            ('image_finder', 'core.services'),
            ('ocr_engine', 'core.services'),
            ('script_interpreter', 'core.services'),
            ('scheduler', 'core.services'),
            ('window_manager', 'core.services'),
            ('plugin_system', 'core.services'),
            ('thread_manager', 'core.services'),
            ('backend_input', 'core.services'),
            ('backend_screen_reader', 'core.services'),
            ('smart_recorder', 'core.services'),
            ('ai_detector', 'core.services'),
            ('version_control', 'core.services'),
            ('cloud_sync', 'core.services'),
            ('performance', 'core.services'),
            ('test_suite', 'core.services'),
            ('packager', 'core.services'),
            ('com_plugin_loader', 'core.services'),
        ]

        # 加载基础层模块
        for module_name, package in base_modules:
            self.load_module(module_name, required=True, package=package)

        # 加载服务层模块（可选）
        for module_name, package in service_modules:
            self.load_module(module_name, required=False, package=package)


# 全局模块加载器实例
_loader: Optional[ModuleLoader] = None
_loader_lock = threading.Lock()


def get_module_loader() -> ModuleLoader:
    """
    获取模块加载器单例

    Returns:
        模块加载器实例
    """
    global _loader
    if _loader is None:
        with _loader_lock:
            if _loader is None:
                _loader = ModuleLoader()
    return _loader


def load_module(
    module_name: str,
    required: bool = False,
    package: str = None,
    aliases: Dict[str, str] = None
) -> Optional[Any]:
    """
    加载模块（便捷函数）

    Args:
        module_name: 模块名称
        required: 是否必需
        package: 包名
        aliases: 导入别名映射

    Returns:
        模块对象
    """
    return get_module_loader().load_module(module_name, required, package, aliases)


def is_module_available(module_name: str, package: str = None) -> bool:
    """
    检查模块是否可用（便捷函数）

    Args:
        module_name: 模块名称
        package: 包名

    Returns:
        模块是否可用
    """
    return get_module_loader().is_module_available(module_name, package)


def load_class(
    module_name: str,
    class_name: str,
    required: bool = False,
    package: str = None
) -> Optional[Type]:
    """
    加载类（便捷函数）

    Args:
        module_name: 模块名称
        class_name: 类名称
        required: 是否必需
        package: 包名

    Returns:
        类对象
    """
    return get_module_loader().load_class(module_name, class_name, required, package)


def load_function(
    module_name: str,
    function_name: str,
    required: bool = False,
    package: str = None
) -> Optional[Callable]:
    """
    加载函数（便捷函数）

    Args:
        module_name: 模块名称
        function_name: 函数名称
        required: 是否必需
        package: 包名

    Returns:
        函数对象
    """
    return get_module_loader().load_function(module_name, function_name, required, package)


if __name__ == "__main__":
    # 测试模块加载器
    loader = get_module_loader()

    # 测试加载必需模块
    try:
        automation = loader.load_module('automation', required=True, package='core')
        print(f"加载 automation 模块: {automation}")
    except ImportError as e:
        print(f"加载 automation 失败: {e}")

    # 测试加载可选模块
    ocr = loader.load_module('ocr_engine', required=False, package='core')
    if ocr:
        print(f"加载 ocr_engine 模块: {ocr}")
    else:
        print("ocr_engine 模块不可用")

    # 测试模块可用性检查
    available = loader.is_module_available('automation', package='core')
    print(f"automation 模块可用: {available}")

    # 测试便捷函数
    module = load_module('hotkey', package='core')
    print(f"使用便捷函数加载 hotkey: {module}")