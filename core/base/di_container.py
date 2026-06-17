# -*- coding: utf-8 -*-
"""
依赖注入容器
提供服务注册、解析、生命周期管理功能

核心特性：
- 支持单例（Singleton）和原型（Prototype）模式
- 支持构造函数注入
- 支持延迟加载
- 线程安全
"""

import threading
from typing import Any, Callable, Dict, Optional, Type, Union


class Lifetime:
    """服务生命周期枚举"""
    SINGLETON = 'singleton'
    PROTOTYPE = 'prototype'


class ServiceDescriptor:
    """服务描述符"""
    
    def __init__(
        self,
        service_type: Type,
        implementation: Union[Type, Callable],
        lifetime: str = Lifetime.SINGLETON,
        instance: Any = None
    ):
        self.service_type = service_type
        self.implementation = implementation
        self.lifetime = lifetime
        self.instance = instance


class DIContainer:
    """
    依赖注入容器（单例）
    
    提供服务注册和解析功能，支持多种生命周期模式。
    """
    
    _instance = None
    _lock = threading.RLock()
    
    def __new__(cls, *args, **kwargs):
        with cls._lock:
            if cls._instance is None:
                cls._instance = super().__new__(cls)
        return cls._instance
    
    def __init__(self):
        """初始化依赖注入容器"""
        self._services: Dict[Type, ServiceDescriptor] = {}
        self._named_services: Dict[str, ServiceDescriptor] = {}
        self._lock = threading.RLock()
    
    def register(
        self,
        service_type: Type,
        implementation: Optional[Union[Type, Callable]] = None,
        lifetime: str = Lifetime.SINGLETON,
        name: Optional[str] = None
    ) -> 'DIContainer':
        """
        注册服务
        
        Args:
            service_type: 服务类型（接口或基类）
            implementation: 实现类或工厂函数，如果为None则使用service_type
            lifetime: 生命周期（singleton/prototype）
            name: 服务名称（用于区分同类型的多个服务）
        
        Returns:
            DIContainer实例，支持链式调用
        """
        if implementation is None:
            implementation = service_type
        
        descriptor = ServiceDescriptor(
            service_type=service_type,
            implementation=implementation,
            lifetime=lifetime
        )
        
        with self._lock:
            self._services[service_type] = descriptor
            if name:
                self._named_services[name] = descriptor
        
        return self
    
    def register_singleton(
        self,
        service_type: Type,
        implementation: Optional[Union[Type, Callable]] = None,
        instance: Optional[Any] = None,
        name: Optional[str] = None
    ) -> 'DIContainer':
        """
        注册单例服务
        
        Args:
            service_type: 服务类型
            implementation: 实现类或工厂函数
            instance: 已创建的实例（用于注册已存在的对象）
            name: 服务名称
        
        Returns:
            DIContainer实例，支持链式调用
        """
        descriptor = ServiceDescriptor(
            service_type=service_type,
            implementation=implementation or service_type,
            lifetime=Lifetime.SINGLETON,
            instance=instance
        )
        
        with self._lock:
            self._services[service_type] = descriptor
            if name:
                self._named_services[name] = descriptor
        
        return self
    
    def register_prototype(
        self,
        service_type: Type,
        implementation: Optional[Union[Type, Callable]] = None,
        name: Optional[str] = None
    ) -> 'DIContainer':
        """
        注册原型服务（每次解析返回新实例）
        
        Args:
            service_type: 服务类型
            implementation: 实现类或工厂函数
            name: 服务名称
        
        Returns:
            DIContainer实例，支持链式调用
        """
        return self.register(service_type, implementation, Lifetime.PROTOTYPE, name)
    
    def resolve(self, service_type: Type, name: Optional[str] = None) -> Any:
        """
        解析服务
        
        Args:
            service_type: 服务类型
            name: 服务名称（可选，用于区分同类型的多个服务）
        
        Returns:
            服务实例
        
        Raises:
            ValueError: 如果服务未注册
        """
        with self._lock:
            if name and name in self._named_services:
                descriptor = self._named_services[name]
            elif service_type in self._services:
                descriptor = self._services[service_type]
            else:
                raise ValueError(f"服务未注册: {service_type.__name__}")
            
            return self._create_instance(descriptor)
    
    def try_resolve(self, service_type: Type, name: Optional[str] = None) -> Optional[Any]:
        """
        尝试解析服务，如果未注册则返回None
        
        Args:
            service_type: 服务类型
            name: 服务名称
        
        Returns:
            服务实例或None
        """
        try:
            return self.resolve(service_type, name)
        except ValueError:
            return None
    
    def _create_instance(self, descriptor: ServiceDescriptor) -> Any:
        """
        创建服务实例
        
        Args:
            descriptor: 服务描述符
        
        Returns:
            服务实例
        """
        # 单例模式：如果已有实例，直接返回
        if descriptor.lifetime == Lifetime.SINGLETON and descriptor.instance is not None:
            return descriptor.instance
        
        implementation = descriptor.implementation
        
        # 如果是工厂函数，调用它
        if callable(implementation) and not isinstance(implementation, type):
            instance = implementation(self)
        else:
            # 构造函数注入：解析构造函数参数
            instance = self._instantiate_with_dependencies(implementation)
        
        # 单例模式：保存实例
        if descriptor.lifetime == Lifetime.SINGLETON:
            descriptor.instance = instance
        
        return instance
    
    def _instantiate_with_dependencies(self, cls: Type) -> Any:
        """
        使用构造函数注入实例化类
        
        Args:
            cls: 要实例化的类
        
        Returns:
            实例化的对象
        """
        import inspect
        
        # 获取构造函数签名
        if hasattr(cls, '__init__'):
            sig = inspect.signature(cls.__init__)
        else:
            return cls()
        
        # 解析构造函数参数
        args = []
        kwargs = {}
        
        for param_name, param in sig.parameters.items():
            if param_name == 'self':
                continue
            
            # 尝试解析参数类型
            if param.annotation != inspect.Parameter.empty:
                try:
                    dependency = self.resolve(param.annotation)
                    if param.kind == inspect.Parameter.VAR_POSITIONAL:
                        args.append(dependency)
                    else:
                        kwargs[param_name] = dependency
                    continue
                except ValueError:
                    pass
            
            # 如果有默认值，使用默认值
            if param.default != inspect.Parameter.empty:
                kwargs[param_name] = param.default
            else:
                # 无法解析依赖且无默认值
                raise ValueError(
                    f"无法解析构造函数参数 '{param_name}' 的依赖: {cls.__name__}"
                )
        
        return cls(*args, **kwargs)
    
    def get_service_types(self) -> list:
        """获取所有已注册的服务类型"""
        with self._lock:
            return list(self._services.keys())
    
    def get_named_services(self) -> dict:
        """获取所有已命名的服务"""
        with self._lock:
            return dict(self._named_services)
    
    def is_registered(self, service_type: Type, name: Optional[str] = None) -> bool:
        """
        检查服务是否已注册
        
        Args:
            service_type: 服务类型
            name: 服务名称
        
        Returns:
            是否已注册
        """
        with self._lock:
            if name:
                return name in self._named_services
            return service_type in self._services
    
    def unregister(self, service_type: Type, name: Optional[str] = None) -> bool:
        """
        注销服务
        
        Args:
            service_type: 服务类型
            name: 服务名称
        
        Returns:
            是否成功注销
        """
        with self._lock:
            removed = False
            if service_type in self._services:
                del self._services[service_type]
                removed = True
            if name and name in self._named_services:
                del self._named_services[name]
                removed = True
            return removed
    
    def clear(self) -> None:
        """清除所有注册的服务"""
        with self._lock:
            self._services.clear()
            self._named_services.clear()


# 全局容器实例
_container = None


def get_container() -> DIContainer:
    """获取全局依赖注入容器实例"""
    global _container
    if _container is None:
        _container = DIContainer()
    return _container


def register_service(
    service_type: Type,
    implementation: Optional[Union[Type, Callable]] = None,
    lifetime: str = Lifetime.SINGLETON,
    name: Optional[str] = None
) -> None:
    """便捷函数：注册服务到全局容器"""
    get_container().register(service_type, implementation, lifetime, name)


def register_singleton(
    service_type: Type,
    implementation: Optional[Union[Type, Callable]] = None,
    instance: Optional[Any] = None,
    name: Optional[str] = None
) -> None:
    """便捷函数：注册单例服务到全局容器"""
    get_container().register_singleton(service_type, implementation, instance, name)


def resolve(service_type: Type, name: Optional[str] = None) -> Any:
    """便捷函数：从全局容器解析服务"""
    return get_container().resolve(service_type, name)


def try_resolve(service_type: Type, name: Optional[str] = None) -> Optional[Any]:
    """便捷函数：尝试从全局容器解析服务"""
    return get_container().try_resolve(service_type, name)