# -*- coding: utf-8 -*-
"""
应用启动器
统一管理应用的初始化、启动、关闭流程

核心特性：
- 统一管理初始化顺序（日志 -> 配置 -> 事件总线 -> 服务注册）
- 集成全局异常处理
- 提供启动、关闭、重启方法
- 支持启动钩子和关闭钩子
"""

import sys
import os
import traceback
import threading
from typing import Any, Callable, Dict, List, Optional


class ApplicationState:
    """应用状态枚举"""
    NOT_STARTED = 'not_started'
    INITIALIZING = 'initializing'
    STARTING = 'starting'
    RUNNING = 'running'
    STOPPING = 'stopping'
    STOPPED = 'stopped'


class Application:
    """
    统一应用启动器
    
    管理应用的完整生命周期：
    1. 初始化阶段：日志 -> 配置 -> 事件总线 -> DI容器
    2. 启动阶段：注册服务 -> 初始化GUI -> 启动事件循环
    3. 运行阶段：处理用户交互
    4. 关闭阶段：保存状态 -> 释放资源 -> 关闭事件循环
    """
    
    _instance = None
    _lock = threading.RLock()
    
    def __new__(cls, *args, **kwargs):
        with cls._lock:
            if cls._instance is None:
                cls._instance = super().__new__(cls)
        return cls._instance
    
    def __init__(self):
        """初始化应用启动器"""
        self._state = ApplicationState.NOT_STARTED
        self._startup_hooks: List[Callable[[], None]] = []
        self._shutdown_hooks: List[Callable[[], None]] = []
        self._services: Dict[str, Any] = {}
        self._config: Dict[str, Any] = {}
        self._logger = None
        self._event_bus = None
        self._container = None
        self._lock = threading.RLock()
    
    @property
    def state(self) -> str:
        """获取应用当前状态"""
        return self._state
    
    def add_startup_hook(self, hook: Callable[[], None]) -> 'Application':
        """
        添加启动钩子（在启动前执行）
        
        Args:
            hook: 钩子函数
        
        Returns:
            Application实例，支持链式调用
        """
        self._startup_hooks.append(hook)
        return self
    
    def add_shutdown_hook(self, hook: Callable[[], None]) -> 'Application':
        """
        添加关闭钩子（在关闭前执行）
        
        Args:
            hook: 钩子函数
        
        Returns:
            Application实例，支持链式调用
        """
        self._shutdown_hooks.append(hook)
        return self
    
    def set_service(self, name: str, service: Any) -> 'Application':
        """
        设置服务实例
        
        Args:
            name: 服务名称
            service: 服务实例
        
        Returns:
            Application实例，支持链式调用
        """
        with self._lock:
            self._services[name] = service
        return self
    
    def get_service(self, name: str) -> Optional[Any]:
        """
        获取服务实例
        
        Args:
            name: 服务名称
        
        Returns:
            服务实例或None
        """
        with self._lock:
            return self._services.get(name)
    
    def has_service(self, name: str) -> bool:
        """
        检查服务是否已注册
        
        Args:
            name: 服务名称
        
        Returns:
            是否已注册
        """
        with self._lock:
            return name in self._services
    
    def initialize(self, config: Optional[Dict[str, Any]] = None) -> 'Application':
        """
        初始化应用（第一阶段）
        
        初始化顺序：
        1. 设置状态为INITIALIZING
        2. 初始化日志系统
        3. 初始化配置管理器
        4. 初始化事件总线
        5. 初始化DI容器
        6. 注册基础服务到容器
        
        Args:
            config: 初始化配置
        
        Returns:
            Application实例，支持链式调用
        """
        with self._lock:
            if self._state != ApplicationState.NOT_STARTED:
                raise RuntimeError(f"应用已初始化，当前状态: {self._state}")
            
            self._state = ApplicationState.INITIALIZING
            
            # 保存配置
            if config:
                self._config.update(config)
            
            try:
                # 1. 初始化日志系统（最先初始化）
                from core.base.logger import init_logging, get_main_logger
                log_dir = os.path.join(
                    os.path.dirname(os.path.dirname(os.path.dirname(__file__))),
                    "logs"
                )
                os.makedirs(log_dir, exist_ok=True)
                
                log_config = self._config.get('logging', {})
                log_config.setdefault('level', 'INFO')
                log_config.setdefault('log_dir', log_dir)
                
                init_logging(log_config)
                self._logger = get_main_logger()
                self._logger.info("[Application] 日志系统初始化完成")
                
                # 2. 初始化配置管理器
                from core.base.config_manager import get_config_manager
                self._config_manager = get_config_manager()
                self._logger.info("[Application] 配置管理器初始化完成")
                
                # 3. 初始化事件总线
                from core.base.event_bus import get_event_bus
                self._event_bus = get_event_bus()
                self._logger.info("[Application] 事件总线初始化完成")
                
                # 4. 初始化DI容器
                from core.base.di_container import get_container
                self._container = get_container()
                self._logger.info("[Application] DI容器初始化完成")
                
                # 5. 注册基础服务到容器
                self._register_core_services()
                
                self._logger.info("[Application] 初始化完成")
                
            except Exception as e:
                self._state = ApplicationState.NOT_STARTED
                error_msg = f"初始化失败: {e}\n{traceback.format_exc()}"
                if self._logger:
                    self._logger.error(error_msg)
                else:
                    print(error_msg)
                raise
        
        return self
    
    def _register_core_services(self):
        """注册核心服务到DI容器"""
        if not self._container:
            return
        
        # 注册配置管理器
        from core.base.config_manager import ConfigManager
        self._container.register_singleton(ConfigManager, instance=self._config_manager)
        
        # 注册事件总线
        from core.base.event_bus import EventBus
        self._container.register_singleton(EventBus, instance=self._event_bus)
        
        # 注册日志记录器
        from core.base.logger import Logger
        self._container.register_singleton(Logger, instance=self._logger, name='main_logger')
        
        self._logger.info("[Application] 核心服务注册完成")
    
    def start(self) -> int:
        """
        启动应用（第二阶段）
        
        启动顺序：
        1. 设置状态为STARTING
        2. 执行启动钩子
        3. 注册服务层模块
        4. 初始化GUI
        5. 启动事件循环
        6. 设置状态为RUNNING
        
        Returns:
            退出码
        """
        with self._lock:
            if self._state != ApplicationState.INITIALIZING:
                if self._state == ApplicationState.RUNNING:
                    self._logger.warning("[Application] 应用已在运行中")
                    return 0
                raise RuntimeError(f"应用未初始化，当前状态: {self._state}")
            
            self._state = ApplicationState.STARTING
        
        try:
            # 1. 执行启动钩子
            self._logger.info("[Application] 执行启动钩子...")
            for hook in self._startup_hooks:
                try:
                    hook()
                except Exception as e:
                    self._logger.error(f"启动钩子执行失败: {hook.__name__}: {e}")
            
            # 2. 注册服务层模块
            self._logger.info("[Application] 注册服务层模块...")
            self._register_service_modules()
            
            # 3. 设置状态为RUNNING
            with self._lock:
                self._state = ApplicationState.RUNNING
            
            self._logger.info("[Application] 启动完成")
            
            return 0
            
        except Exception as e:
            self._state = ApplicationState.STOPPED
            error_msg = f"启动失败: {e}\n{traceback.format_exc()}"
            self._logger.error(error_msg)
            
            # 显示错误对话框
            self._show_error_dialog(error_msg)
            
            return 1
    
    def _register_service_modules(self):
        """注册服务层模块"""
        try:
            from core import load_service_modules
            load_service_modules()
            self._logger.info("[Application] 服务层模块注册完成")
        except Exception as e:
            self._logger.warning(f"服务层模块注册失败: {e}")
    
    def run(self) -> int:
        """
        运行应用（完整流程）
        
        调用顺序：
        1. initialize() - 初始化
        2. start() - 启动
        3. 启动GUI事件循环
        
        Returns:
            退出码
        """
        try:
            # 初始化
            self.initialize()
            
            # 启动
            result = self.start()
            if result != 0:
                return result
            
            # 启动GUI事件循环
            return self._run_gui_event_loop()
            
        except Exception as e:
            error_msg = f"运行失败: {e}\n{traceback.format_exc()}"
            if self._logger:
                self._logger.error(error_msg)
            else:
                print(error_msg)
            
            self._show_error_dialog(error_msg)
            return 1
    
    def _run_gui_event_loop(self) -> int:
        """运行GUI事件循环"""
        try:
            from PyQt6.QtWidgets import QApplication
            from gui.main_window import MainWindow
            
            # 获取已创建的QApplication实例（可能已在别处创建）
            app = QApplication.instance()
            if app is None:
                app = QApplication(sys.argv)
            
            # 设置应用属性
            app.setApplicationName("AutoClicker")
            app.setApplicationVersion("3.0.0")
            app.setQuitOnLastWindowClosed(False)
            
            # 设置全局字体
            from PyQt6.QtGui import QFont
            font = QFont("Microsoft YaHei", 9)
            app.setFont(font)
            
            # 创建主窗口
            window = MainWindow()
            window.show()
            
            self._logger.info("[Application] 主窗口创建成功")
            
            # 注册关闭钩子到QApplication
            app.aboutToQuit.connect(self.stop)
            
            # 运行事件循环
            return app.exec()
            
        except Exception as e:
            self._logger.error(f"GUI启动失败: {e}", exc_info=True)
            raise
    
    def stop(self) -> None:
        """
        停止应用
        
        停止顺序：
        1. 设置状态为STOPPING
        2. 执行关闭钩子
        3. 释放资源
        4. 设置状态为STOPPED
        """
        with self._lock:
            if self._state == ApplicationState.STOPPED:
                return
            if self._state == ApplicationState.STOPPING:
                return
            
            self._state = ApplicationState.STOPPING
        
        try:
            self._logger.info("[Application] 正在关闭...")
            
            # 执行关闭钩子
            for hook in reversed(self._shutdown_hooks):
                try:
                    hook()
                except Exception as e:
                    self._logger.error(f"关闭钩子执行失败: {hook.__name__}: {e}")
            
            # 清理资源
            self._cleanup_resources()
            
            self._logger.info("[Application] 关闭完成")
            
        except Exception as e:
            error_msg = f"关闭失败: {e}\n{traceback.format_exc()}"
            if self._logger:
                self._logger.error(error_msg)
            
        finally:
            with self._lock:
                self._state = ApplicationState.STOPPED
    
    def _cleanup_resources(self):
        """清理资源"""
        try:
            # 停止热键管理器
            if self.has_service('hotkey_manager'):
                hotkey_manager = self.get_service('hotkey_manager')
                hotkey_manager.stop()
            
            # 停止事件总线
            if self._event_bus:
                self._event_bus.shutdown()
            
            # 清除DI容器
            if self._container:
                self._container.clear()
            
            self._services.clear()
            
            self._logger.info("[Application] 资源清理完成")
            
        except Exception as e:
            self._logger.error(f"资源清理失败: {e}")
    
    def restart(self) -> int:
        """
        重启应用
        
        Returns:
            退出码
        """
        self._logger.info("[Application] 正在重启...")
        self.stop()
        return self.run()
    
    def _show_error_dialog(self, message: str):
        """显示错误对话框"""
        try:
            import ctypes
            ctypes.windll.user32.MessageBoxW(
                None,
                f"程序异常退出！\n\n详情请查看日志文件。",
                "AutoClicker - 错误",
                0x10  # MB_ICONERROR
            )
        except Exception:
            pass
    
    def setup_global_exception_handler(self):
        """设置全局异常处理器"""
        def global_excepthook(exc_type, exc_value, exc_traceback):
            if exc_type == KeyboardInterrupt:
                try:
                    self._logger.info("[Application] 程序被用户中断")
                except Exception:
                    pass
                return
            
            try:
                error_msg = "".join(traceback.format_exception(exc_type, exc_value, exc_traceback))
                self._logger.error(f"程序异常退出:\n{error_msg}")
            except Exception:
                pass
            
            try:
                self._show_error_dialog(error_msg)
            except Exception:
                pass
            
            try:
                sys.__excepthook__(exc_type, exc_value, exc_traceback)
            except Exception:
                pass
        
        sys.excepthook = global_excepthook
        self._logger.info("[Application] 全局异常处理器已设置")


# 全局应用实例
_application = None


def get_application() -> Application:
    """获取全局应用实例"""
    global _application
    if _application is None:
        _application = Application()
    return _application


def create_app(config: Optional[Dict[str, Any]] = None) -> Application:
    """
    创建并初始化应用
    
    Args:
        config: 初始化配置
    
    Returns:
        Application实例
    """
    app = get_application()
    app.initialize(config)
    return app


def run_app(config: Optional[Dict[str, Any]] = None) -> int:
    """
    运行应用（便捷函数）
    
    Args:
        config: 初始化配置
    
    Returns:
        退出码
    """
    app = get_application()
    return app.run()