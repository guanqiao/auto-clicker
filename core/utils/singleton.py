# -*- coding: utf-8 -*-
"""
单例模式工具模块
提供统一的单例实现方式，包括单例装饰器和单例基类
"""

import threading
from typing import Any, Callable, Optional, Type, TypeVar

T = TypeVar('T')


class Singleton:
    """
    单例基类
    继承此类的所有子类都将实现单例模式

    使用示例：
        class MyClass(Singleton):
            def __init__(self):
                self.value = 0

        instance1 = MyClass()
        instance2 = MyClass()
        assert instance1 is instance2  # True
    """

    _instances: dict = {}
    _lock: threading.Lock = threading.Lock()

    def __new__(cls: Type[T], *args, **kwargs) -> T:
        """
        创建单例实例

        Args:
            cls: 类类型
            args: 构造参数
            kwargs: 构造关键字参数

        Returns:
            单例实例
        """
        if cls not in cls._instances:
            with cls._lock:
                # 双重检查锁定
                if cls not in cls._instances:
                    instance = super().__new__(cls)
                    cls._instances[cls] = instance
        return cls._instances[cls]

    @classmethod
    def get_instance(cls: Type[T]) -> T:
        """
        获取单例实例

        Args:
            cls: 类类型

        Returns:
            单例实例
        """
        return cls()

    @classmethod
    def clear_instance(cls: Type[T]) -> None:
        """
        清除单例实例（用于测试或重置）

        Args:
            cls: 类类型
        """
        with cls._lock:
            if cls in cls._instances:
                del cls._instances[cls]


def singleton(cls: Type[T]) -> Callable[..., T]:
    """
    单例装饰器
    将类装饰为单例模式

    使用示例：
        @singleton
        class MyClass:
            def __init__(self):
                self.value = 0

        instance1 = MyClass()
        instance2 = MyClass()
        assert instance1 is instance2  # True

    Args:
        cls: 要装饰的类

    Returns:
        装饰后的类工厂函数
    """
    instances: dict = {}
    lock: threading.Lock = threading.Lock()

    def get_instance(*args, **kwargs) -> T:
        """
        获取单例实例

        Args:
            args: 构造参数
            kwargs: 构造关键字参数

        Returns:
            单例实例
        """
        if cls not in instances:
            with lock:
                # 双重检查锁定
                if cls not in instances:
                    instance = cls(*args, **kwargs)
                    instances[cls] = instance
        return instances[cls]

    # 添加清除实例的方法（用于测试）
    def clear_instance() -> None:
        """
        清除单例实例（用于测试或重置）
        """
        with lock:
            if cls in instances:
                del instances[cls]

    # 为返回的函数添加清除方法
    get_instance.clear_instance = clear_instance
    get_instance.__name__ = cls.__name__
    get_instance.__doc__ = cls.__doc__

    return get_instance


def get_singleton_factory(cls_type: Type[T]) -> Callable[[], T]:
    """
    创建单例工厂函数
    用于生成 get_xxx() 形式的单例获取函数

    使用示例：
        class MyClass:
            def __init__(self):
                self.value = 0

        get_my_class = get_singleton_factory(MyClass)

        instance1 = get_my_class()
        instance2 = get_my_class()
        assert instance1 is instance2  # True

    Args:
        cls_type: 类类型

    Returns:
        单例工厂函数
    """
    instance: Optional[T] = None
    lock: threading.Lock = threading.Lock()

    def factory() -> T:
        """
        单例工厂函数

        Returns:
            单例实例
        """
        nonlocal instance
        if instance is None:
            with lock:
                # 双重检查锁定
                if instance is None:
                    instance = cls_type()
        return instance

    # 添加清除实例的方法（用于测试）
    def clear() -> None:
        """
        清除单例实例（用于测试或重置）
        """
        nonlocal instance
        with lock:
            instance = None

    factory.clear = clear
    return factory


if __name__ == "__main__":
    # 测试单例基类
    class TestSingleton(Singleton):
        def __init__(self):
            self.value = 0

    instance1 = TestSingleton()
    instance2 = TestSingleton()
    print(f"单例基类测试: {instance1 is instance2}")  # True

    # 测试单例装饰器
    @singleton
    class TestDecorated:
        def __init__(self):
            self.value = 0

    instance3 = TestDecorated()
    instance4 = TestDecorated()
    print(f"单例装饰器测试: {instance3 is instance4}")  # True

    # 测试单例工厂
    class TestFactory:
        def __init__(self):
            self.value = 0

    get_test = get_singleton_factory(TestFactory)
    instance5 = get_test()
    instance6 = get_test()
    print(f"单例工厂测试: {instance5 is instance6}")  # True