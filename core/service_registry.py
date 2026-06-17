# -*- coding: utf-8 -*-
"""
模块注册表
统一管理所有服务模块的注册和获取

核心特性：
- 支持装饰器注册服务
- 支持配置文件注册
- 提供统一的服务获取接口
- 集成模块加载器
"""

import threading
from typing import Any, Callable, Dict, List, Optional, Type, Union

from core.module_loader import get_module_loader, ModuleLoader


class ServiceRegistry:
    """
    服务注册表
    
    统一管理所有服务模块的注册和获取，提供以下功能：
    - 装饰器注册服务类
    - 配置文件注册服务
    - 统一的服务获取接口
    - 模块加载状态查询
    """
    
    _instance = None
    _lock = threading.RLock()
    
    def __new__(cls, *args, **kwargs):
        with cls._lock:
            if cls._instance is None:
                cls._instance = super().__new__(cls)
        return cls._instance
    
    def __init__(self):
        """初始化服务注册表"""
        self._services: Dict[str, Dict[str, Any]] = {}
        self._service_types: Dict[Type, str] = {}
        self._modules: Dict[str, Any] = {}
        self._module_loader: ModuleLoader = get_module_loader()
        self._lock = threading.RLock()
    
    def register(
        self,
        name: str,
        module_name: str,
        class_name: Optional[str] = None,
        factory_func: Optional[Callable] = None,
        package: str = 'core',
        required: bool = False,
        singleton: bool = True
    ) -> 'ServiceRegistry':
        """
        注册服务
        
        Args:
            name: 服务名称（用于获取服务）
            module_name: 模块名称（如 'automation'）
            class_name: 类名称（如果为None则直接返回模块）
            factory_func: 工厂函数（用于创建服务实例）
            package: 包名（如 'core.services'）
            required: 是否必需
            singleton: 是否单例
        
        Returns:
            ServiceRegistry实例，支持链式调用
        """
        with self._lock:
            self._services[name] = {
                'module_name': module_name,
                'class_name': class_name,
                'factory_func': factory_func,
                'package': package,
                'required': required,
                'singleton': singleton,
                'instance': None,
                'loaded': False,
            }
        
        return self
    
    def register_decorator(self, name: str, **kwargs) -> Callable:
        """
        装饰器注册服务
        
        Args:
            name: 服务名称
            **kwargs: 其他参数（package, singleton等）
        
        Returns:
            装饰器函数
        """
        def decorator(cls):
            self.register(
                name=name,
                module_name=cls.__module__.split('.')[-1],
                class_name=cls.__name__,
                **kwargs
            )
            return cls
        return decorator
    
    def get(self, name: str) -> Optional[Any]:
        """
        获取服务实例
        
        Args:
            name: 服务名称
        
        Returns:
            服务实例或None
        """
        with self._lock:
            if name not in self._services:
                return None
            
            service_info = self._services[name]
            
            # 如果是单例且已创建，直接返回
            if service_info['singleton'] and service_info['instance'] is not None:
                return service_info['instance']
            
            # 加载模块
            module = self._module_loader.load_module(
                service_info['module_name'],
                required=service_info['required'],
                package=service_info['package']
            )
            
            if module is None:
                return None
            
            # 创建实例
            if service_info['factory_func']:
                instance = service_info['factory_func'](module)
            elif service_info['class_name']:
                cls = getattr(module, service_info['class_name'], None)
                if cls is None:
                    return None
                instance = cls()
            else:
                instance = module
            
            # 单例模式保存实例
            if service_info['singleton']:
                service_info['instance'] = instance
            
            service_info['loaded'] = True
            
            return instance
    
    def try_get(self, name: str) -> Optional[Any]:
        """
        尝试获取服务，如果失败返回None
        
        Args:
            name: 服务名称
        
        Returns:
            服务实例或None
        """
        try:
            return self.get(name)
        except Exception:
            return None
    
    def is_available(self, name: str) -> bool:
        """
        检查服务是否可用
        
        Args:
            name: 服务名称
        
        Returns:
            是否可用
        """
        with self._lock:
            if name not in self._services:
                return False
            
            service_info = self._services[name]
            return self._module_loader.is_module_available(
                service_info['module_name'],
                package=service_info['package']
            )
    
    def get_all_services(self) -> Dict[str, Dict[str, Any]]:
        """
        获取所有已注册的服务
        
        Returns:
            服务字典
        """
        with self._lock:
            return dict(self._services)
    
    def get_available_services(self) -> List[str]:
        """
        获取所有可用的服务名称
        
        Returns:
            可用服务名称列表
        """
        return [name for name in self._services if self.is_available(name)]
    
    def register_core_services(self) -> 'ServiceRegistry':
        """
        注册核心服务模块（使用新路径 core.services）
        
        Returns:
            ServiceRegistry实例，支持链式调用
        """
        # 自动化模块
        self.register(
            name='script_manager',
            module_name='automation',
            class_name='ScriptManager',
            factory_func=lambda m: m.ScriptManager(),
            package='core.services',
            singleton=True
        )
        
        # 热键管理器
        self.register(
            name='hotkey_manager',
            module_name='hotkey',
            factory_func=lambda m: m.get_hotkey_manager(),
            package='core.services',
            singleton=True
        )
        
        # 图像查找器
        self.register(
            name='image_finder',
            module_name='image_finder',
            factory_func=lambda m: m.get_image_finder(),
            package='core.services',
            singleton=True
        )
        
        # 窗口管理器
        self.register(
            name='window_manager',
            module_name='window_manager',
            class_name='WindowManager',
            package='core.services',
            singleton=True
        )
        
        # 脚本解释器
        self.register(
            name='script_interpreter',
            module_name='script_interpreter',
            class_name='ScriptInterpreter',
            package='core.services',
            singleton=False
        )
        
        # 任务调度器
        self.register(
            name='task_scheduler',
            module_name='scheduler',
            class_name='TaskScheduler',
            package='core.services',
            singleton=True
        )
        
        # 插件管理器
        self.register(
            name='plugin_manager',
            module_name='plugin_system',
            factory_func=lambda m: m.get_plugin_manager(),
            package='core.services',
            singleton=True
        )
        
        # 线程管理器
        self.register(
            name='thread_manager',
            module_name='thread_manager',
            factory_func=lambda m: m.get_thread_manager(),
            package='core.services',
            singleton=True
        )
        
        # 后台输入
        self.register(
            name='backend_input',
            module_name='backend_input',
            factory_func=lambda m: m.get_backend_input(),
            package='core.services',
            singleton=True
        )
        
        # 后台屏幕读取器
        self.register(
            name='backend_screen_reader',
            module_name='backend_screen_reader',
            factory_func=lambda m: m.get_backend_screen_reader(),
            package='core.services',
            singleton=True
        )
        
        # COM插件管理器
        self.register(
            name='com_plugin_manager',
            module_name='com_plugin_loader',
            factory_func=lambda m: m.get_com_plugin_manager(),
            package='core.services',
            singleton=True
        )
        
        # OCR引擎
        self.register(
            name='ocr_engine',
            module_name='ocr_engine',
            class_name='OcrEngine',
            package='core.services',
            singleton=True
        )
        
        # AI检测器
        self.register(
            name='ai_detector',
            module_name='ai_detector',
            class_name='AiDetector',
            package='core.services',
            singleton=True
        )
        
        # 智能录制器
        self.register(
            name='smart_recorder',
            module_name='smart_recorder',
            class_name='SmartRecorder',
            package='core.services',
            singleton=True
        )
        
        # 版本控制
        self.register(
            name='version_control',
            module_name='version_control',
            class_name='ScriptVersionControl',
            package='core.services',
            singleton=True
        )
        
        # 云同步
        self.register(
            name='cloud_sync',
            module_name='cloud_sync',
            class_name='CloudSync',
            package='core.services',
            singleton=True
        )
        
        # 性能分析器
        self.register(
            name='performance_profiler',
            module_name='performance',
            class_name='PerformanceProfiler',
            package='core.services',
            singleton=True
        )
        
        # 打包器
        self.register(
            name='packager',
            module_name='packager',
            class_name='ScriptPackager',
            package='core.services',
            singleton=True
        )
        
        return self
    
    def load_all(self) -> Dict[str, Any]:
        """
        加载所有已注册的服务
        
        Returns:
            服务实例字典
        """
        instances = {}
        for name in self._services:
            instance = self.get(name)
            if instance is not None:
                instances[name] = instance
        return instances


# 全局服务注册表实例
_registry = None


def get_registry() -> ServiceRegistry:
    """获取全局服务注册表实例"""
    global _registry
    if _registry is None:
        _registry = ServiceRegistry()
    return _registry


def register_service(
    name: str,
    module_name: str,
    class_name: Optional[str] = None,
    factory_func: Optional[Callable] = None,
    package: str = 'core',
    required: bool = False,
    singleton: bool = True
) -> None:
    """便捷函数：注册服务"""
    get_registry().register(name, module_name, class_name, factory_func, package, required, singleton)


def get_service(name: str) -> Optional[Any]:
    """便捷函数：获取服务"""
    return get_registry().get(name)


def try_get_service(name: str) -> Optional[Any]:
    """便捷函数：尝试获取服务"""
    return get_registry().try_get(name)


def is_service_available(name: str) -> bool:
    """便捷函数：检查服务是否可用"""
    return get_registry().is_available(name)


def register_all_core_services() -> None:
    """便捷函数：注册所有核心服务"""
    get_registry().register_core_services()


def load_all_services() -> Dict[str, Any]:
    """便捷函数：加载所有服务"""
    return get_registry().load_all()