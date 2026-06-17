# -*- coding: utf-8 -*-
"""
AutoClicker 核心模块包
提供统一的模块导入接口
"""

# 模块加载器
from core.module_loader import (
    ModuleLoader,
    get_module_loader,
    load_module,
    is_module_available,
    load_class,
    load_function
)

# 基础层模块（必需）
from core.base import (
    # 事件总线
    EventBus,
    get_event_bus,
    Event,
    EventNames,
    EventPriority,

    # 配置管理
    ConfigManager,
    get_config_manager,
    ConfigItem,

    # 日志系统
    Logger,
    get_logger,
    get_main_logger,
    init_logging,

    # 调试器
    Debugger,
    get_debugger,
    Breakpoint,
    DebugState,
    DebugEvent,
)

# 服务层模块（按需导入）
# 使用模块加载器来导入可选模块，避免大量try-except块

__all__ = [
    # 模块加载器
    'ModuleLoader',
    'get_module_loader',
    'load_module',
    'is_module_available',
    'load_class',
    'load_function',

    # 基础层
    'EventBus',
    'get_event_bus',
    'Event',
    'EventNames',
    'EventPriority',
    'ConfigManager',
    'get_config_manager',
    'ConfigItem',
    'Logger',
    'get_logger',
    'get_main_logger',
    'init_logging',
    'Debugger',
    'get_debugger',
    'Breakpoint',
    'DebugState',
    'DebugEvent',
]


def load_service_modules():
    """
    加载服务层模块
    提供便捷的服务模块加载函数
    """
    loader = get_module_loader()

    # 服务层模块列表
    service_modules = {
        'automation': ('core', 'automation'),
        'hotkey': ('core', 'hotkey'),
        'image_finder': ('core', 'image_finder'),
        'ocr_engine': ('core', 'ocr_engine'),
        'script_interpreter': ('core', 'script_interpreter'),
        'scheduler': ('core', 'scheduler'),
        'window_manager': ('core', 'window_manager'),
        'plugin_system': ('core', 'plugin_system'),
        'thread_manager': ('core', 'thread_manager'),
        'backend_input': ('core', 'backend_input'),
        'backend_screen_reader': ('core', 'backend_screen_reader'),
        'smart_recorder': ('core', 'smart_recorder'),
        'ai_detector': ('core', 'ai_detector'),
        'version_control': ('core', 'version_control'),
        'cloud_sync': ('core', 'cloud_sync'),
        'performance': ('core', 'performance'),
        'test_suite': ('core', 'test_suite'),
        'packager': ('core', 'packager'),
        'com_plugin_loader': ('core', 'com_plugin_loader'),
    }

    # 加载所有服务模块
    loaded = {}
    for name, (package, module) in service_modules.items():
        loaded[name] = loader.load_module(module, required=False, package=package)

    return loaded


# 为向后兼容提供便捷导入函数
def get_automation():
    """获取自动化模块"""
    return load_module('automation', package='core')


def get_hotkey_manager():
    """获取热键管理器"""
    module = load_module('hotkey', package='core')
    if module:
        return module.get_hotkey_manager()
    return None


def get_image_finder():
    """获取图像查找器"""
    module = load_module('image_finder', package='core')
    if module:
        return module.get_image_finder()
    return None


def get_plugin_manager():
    """获取插件管理器"""
    module = load_module('plugin_system', package='core')
    if module:
        return module.get_plugin_manager()
    return None


def get_thread_manager():
    """获取线程管理器"""
    module = load_module('thread_manager', package='core')
    if module:
        return module.get_thread_manager()
    return None


def get_backend_input():
    """获取后台输入模块"""
    module = load_module('backend_input', package='core')
    if module:
        return module.get_backend_input()
    return None


def get_backend_screen_reader():
    """获取后台屏幕读取器"""
    module = load_module('backend_screen_reader', package='core')
    if module:
        return module.get_backend_screen_reader()
    return None


def get_com_plugin_manager():
    """获取COM插件管理器"""
    module = load_module('com_plugin_loader', package='core')
    if module:
        return module.get_com_plugin_manager()
    return None


# 添加到导出列表
__all__.extend([
    'load_service_modules',
    'get_automation',
    'get_hotkey_manager',
    'get_image_finder',
    'get_plugin_manager',
    'get_thread_manager',
    'get_backend_input',
    'get_backend_screen_reader',
    'get_com_plugin_manager',
])