# -*- coding: utf-8 -*-
"""
依赖注入容器测试
"""

import pytest
from core.base.di_container import (
    DIContainer,
    get_container,
    register_service,
    register_singleton,
    resolve,
    try_resolve,
    Lifetime,
)


class IService:
    """测试接口"""
    def get_name(self) -> str:
        pass


class ConcreteService(IService):
    """测试实现类"""
    def __init__(self):
        self.instance_id = id(self)
    
    def get_name(self) -> str:
        return "ConcreteService"


class ServiceWithDependency:
    """带依赖的服务"""
    def __init__(self, dep: IService):
        self.dependency = dep


class TestDIContainer:
    """依赖注入容器测试类"""
    
    def setup_method(self):
        """每次测试前重置容器"""
        container = get_container()
        container.clear()
    
    def test_register_and_resolve_singleton(self):
        """测试注册和解析单例服务"""
        container = get_container()
        container.register_singleton(IService, ConcreteService)
        
        instance1 = container.resolve(IService)
        instance2 = container.resolve(IService)
        
        assert isinstance(instance1, ConcreteService)
        assert instance1 is instance2  # 单例应该是同一个实例
    
    def test_register_and_resolve_prototype(self):
        """测试注册和解析原型服务"""
        container = get_container()
        container.register_prototype(IService, ConcreteService)
        
        instance1 = container.resolve(IService)
        instance2 = container.resolve(IService)
        
        assert isinstance(instance1, ConcreteService)
        assert isinstance(instance2, ConcreteService)
        assert instance1 is not instance2  # 原型应该是不同实例
    
    def test_constructor_injection(self):
        """测试构造函数注入"""
        container = get_container()
        container.register_singleton(IService, ConcreteService)
        container.register_singleton(ServiceWithDependency)
        
        instance = container.resolve(ServiceWithDependency)
        
        assert isinstance(instance, ServiceWithDependency)
        assert isinstance(instance.dependency, ConcreteService)
    
    def test_register_with_instance(self):
        """测试使用已存在实例注册"""
        container = get_container()
        existing_instance = ConcreteService()
        container.register_singleton(IService, instance=existing_instance)
        
        resolved = container.resolve(IService)
        
        assert resolved is existing_instance
    
    def test_register_with_factory_function(self):
        """测试使用工厂函数注册"""
        container = get_container()
        
        def factory(c):
            return ConcreteService()
        
        container.register_singleton(IService, factory)
        
        instance = container.resolve(IService)
        
        assert isinstance(instance, ConcreteService)
    
    def test_named_services(self):
        """测试命名服务"""
        container = get_container()
        container.register_singleton(IService, ConcreteService, name='service1')
        
        instance = container.resolve(IService, name='service1')
        
        assert isinstance(instance, ConcreteService)
    
    def test_try_resolve_returns_none_for_unregistered(self):
        """测试try_resolve对未注册服务返回None"""
        container = get_container()
        
        result = container.try_resolve(IService)
        
        assert result is None
    
    def test_resolve_raises_for_unregistered(self):
        """测试resolve对未注册服务抛出异常"""
        container = get_container()
        
        with pytest.raises(ValueError):
            container.resolve(IService)
    
    def test_is_registered(self):
        """测试is_registered方法"""
        container = get_container()
        container.register_singleton(IService, ConcreteService)
        
        assert container.is_registered(IService) is True
        assert container.is_registered(str) is False
    
    def test_unregister(self):
        """测试unregister方法"""
        container = get_container()
        container.register_singleton(IService, ConcreteService)
        
        assert container.is_registered(IService) is True
        
        container.unregister(IService)
        
        assert container.is_registered(IService) is False
        assert container.try_resolve(IService) is None
    
    def test_get_service_types(self):
        """测试get_service_types方法"""
        container = get_container()
        container.register_singleton(IService, ConcreteService)
        container.register_singleton(ServiceWithDependency)
        
        types = container.get_service_types()
        
        assert IService in types
        assert ServiceWithDependency in types
    
    def test_chained_registration(self):
        """测试链式注册"""
        container = get_container()
        
        container.register_singleton(IService, ConcreteService) \
                 .register_prototype(ServiceWithDependency)
        
        assert container.is_registered(IService) is True
        assert container.is_registered(ServiceWithDependency) is True
    
    def test_concurrent_access(self):
        """测试并发访问"""
        import threading
        
        container = get_container()
        container.register_singleton(IService, ConcreteService)
        
        instances = []
        
        def resolve_service():
            instances.append(container.resolve(IService))
        
        threads = [threading.Thread(target=resolve_service) for _ in range(10)]
        
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        
        # 所有实例应该是同一个（单例）
        assert len(set(id(i) for i in instances)) == 1


class TestConvenienceFunctions:
    """便捷函数测试类"""
    
    def setup_method(self):
        """每次测试前重置容器"""
        container = get_container()
        container.clear()
    
    def test_register_service(self):
        """测试register_service便捷函数"""
        register_service(IService, ConcreteService)
        
        instance = resolve(IService)
        
        assert isinstance(instance, ConcreteService)
    
    def test_register_singleton(self):
        """测试register_singleton便捷函数"""
        register_singleton(IService, ConcreteService)
        
        instance1 = resolve(IService)
        instance2 = resolve(IService)
        
        assert instance1 is instance2
    
    def test_try_resolve(self):
        """测试try_resolve便捷函数"""
        result = try_resolve(IService)
        
        assert result is None