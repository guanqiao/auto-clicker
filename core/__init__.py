# -*- coding: utf-8 -*-
"""
AutoClicker 核心模块包
"""

# 基础自动化模块
from core.automation import ScriptManager, Action, ActionType, ScriptRecorder, ScriptPlayer

# 热键管理
from core.hotkey import get_hotkey_manager, GlobalHotkeyManager

# 图像识别
try:
    from core.image_finder import get_image_finder, ImageFinder, MatchResult
except ImportError:
    pass

# 窗口管理
try:
    from core.window_manager import WindowManager
except ImportError:
    pass

# 脚本解释器
try:
    from core.script_interpreter import ScriptInterpreter
except ImportError:
    pass

# 任务调度
try:
    from core.scheduler import TaskScheduler, ScheduledTask
except ImportError:
    pass

# 插件系统
try:
    from core.plugin_system import get_plugin_manager, PluginManager, PluginBase
except ImportError:
    pass

# 后台输入
try:
    from core.backend_input import get_backend_input
except ImportError:
    pass

# 线程管理
try:
    from core.thread_manager import get_thread_manager, get_shared_vars
except ImportError:
    pass

# OCR引擎
try:
    from core.ocr_engine import OcrEngine
except ImportError:
    pass

# AI检测
try:
    from core.ai_detector import AiDetector
except ImportError:
    pass

# 智能录制
try:
    from core.smart_recorder import SmartRecorder
except ImportError:
    pass

# 版本控制
try:
    from core.version_control import ScriptVersionControl
except ImportError:
    pass

# 云同步
try:
    from core.cloud_sync import CloudSync
except ImportError:
    pass

# 性能分析
try:
    from core.performance import PerformanceProfiler, MemoryOptimizer
except ImportError:
    pass

# 测试套件
try:
    from core.test_suite import ScriptTestSuite
except ImportError:
    pass

# 打包器
try:
    from core.packager import ScriptPackager
except ImportError:
    pass

# ===== 新增模块 =====

# 后台屏幕读取
try:
    from core.backend_screen_reader import get_backend_screen_reader, BackendScreenReader, BackendImage
except ImportError:
    pass

# COM插件加载
try:
    from core.com_plugin_loader import get_com_plugin_manager, ComPluginManager, ComPlugin, DaMoPlugin
except ImportError:
    pass

# 统一配置管理
try:
    from core.config_manager import get_config_manager, ConfigManager, ConfigItem
except ImportError:
    pass

# 结构化日志
try:
    from core.logger import get_logger, get_main_logger, init_logging, Logger, LoggerFactory
except ImportError:
    pass

# 事件总线
try:
    from core.event_bus import get_event_bus, EventBus, Event, EventNames, EventPriority
except ImportError:
    pass

# 调试器
try:
    from core.debugger import get_debugger, Debugger, Breakpoint, DebugState, DebugEvent
except ImportError:
    pass


__all__ = [
    # 基础模块
    'ScriptManager', 'Action', 'ActionType', 'ScriptRecorder', 'ScriptPlayer',
    'get_hotkey_manager', 'GlobalHotkeyManager',
    'get_image_finder', 'ImageFinder', 'MatchResult',
    'WindowManager',
    'ScriptInterpreter',
    'TaskScheduler', 'ScheduledTask',
    'get_plugin_manager', 'PluginManager', 'PluginBase',
    
    # 新增模块
    'get_backend_screen_reader', 'BackendScreenReader', 'BackendImage',
    'get_com_plugin_manager', 'ComPluginManager', 'ComPlugin', 'DaMoPlugin',
    'get_config_manager', 'ConfigManager', 'ConfigItem',
    'get_logger', 'get_main_logger', 'init_logging', 'Logger', 'LoggerFactory',
    'get_event_bus', 'EventBus', 'Event', 'EventNames', 'EventPriority',
    'get_debugger', 'Debugger', 'Breakpoint', 'DebugState', 'DebugEvent',
]