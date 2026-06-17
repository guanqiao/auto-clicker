# -*- coding: utf-8 -*-
"""
健康检查模块
提供所有模块状态的检查 API

核心功能：
- 检查所有已注册服务的状态
- 返回详细信息（版本、依赖、状态）
- 支持JSON格式输出
- 集成到启动器中
"""

import platform
import sys
import threading
from typing import Any, Dict, List, Optional


class HealthStatus:
    """健康状态枚举"""
    HEALTHY = 'healthy'
    DEGRADED = 'degraded'
    UNHEALTHY = 'unhealthy'


class ServiceHealth:
    """服务健康信息"""
    
    def __init__(
        self,
        name: str,
        module_name: str,
        package: str,
        available: bool,
        version: Optional[str] = None,
        error: Optional[str] = None,
        dependencies: Optional[List[str]] = None
    ):
        self.name = name
        self.module_name = module_name
        self.package = package
        self.available = available
        self.version = version
        self.error = error
        self.dependencies = dependencies or []
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            'name': self.name,
            'module_name': self.module_name,
            'package': self.package,
            'available': self.available,
            'version': self.version,
            'error': self.error,
            'dependencies': self.dependencies,
        }


class SystemInfo:
    """系统信息"""
    
    def __init__(self):
        self.platform = platform.system()
        self.platform_version = platform.version()
        self.python_version = sys.version.split()[0]
        self.python_implementation = platform.python_implementation()
        self.architecture = platform.architecture()[0]
        self.cpu_count = os.cpu_count()
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            'platform': self.platform,
            'platform_version': self.platform_version,
            'python_version': self.python_version,
            'python_implementation': self.python_implementation,
            'architecture': self.architecture,
            'cpu_count': self.cpu_count,
        }


import os


class HealthChecker:
    """
    健康检查器
    
    提供所有模块状态的检查 API，支持以下功能：
    - 检查所有已注册服务的状态
    - 返回详细信息（版本、依赖、状态）
    - 支持JSON格式输出
    """
    
    _instance = None
    _lock = threading.RLock()
    
    def __new__(cls, *args, **kwargs):
        with cls._lock:
            if cls._instance is None:
                cls._instance = super().__new__(cls)
        return cls._instance
    
    def __init__(self):
        """初始化健康检查器"""
        self._service_health_cache: Dict[str, ServiceHealth] = {}
        self._lock = threading.RLock()
    
    def check_service(self, name: str, module_name: str, package: str = 'core') -> ServiceHealth:
        """
        检查单个服务的健康状态
        
        Args:
            name: 服务名称
            module_name: 模块名称
            package: 包名
        
        Returns:
            服务健康信息
        """
        full_module_name = f"{package}.{module_name}"
        
        try:
            # 尝试导入模块
            module = __import__(full_module_name, fromlist=[''])
            
            # 获取版本信息
            version = getattr(module, '__version__', None)
            
            # 获取依赖信息
            dependencies = getattr(module, '__dependencies__', [])
            
            return ServiceHealth(
                name=name,
                module_name=module_name,
                package=package,
                available=True,
                version=version,
                dependencies=dependencies
            )
            
        except ImportError as e:
            return ServiceHealth(
                name=name,
                module_name=module_name,
                package=package,
                available=False,
                error=str(e)
            )
        except Exception as e:
            return ServiceHealth(
                name=name,
                module_name=module_name,
                package=package,
                available=False,
                error=f"加载异常: {e}"
            )
    
    def check_all_services(self, services: Dict[str, Dict[str, Any]]) -> Dict[str, ServiceHealth]:
        """
        检查所有服务的健康状态
        
        Args:
            services: 服务字典（来自 ServiceRegistry）
        
        Returns:
            服务健康信息字典
        """
        results = {}
        
        for name, service_info in services.items():
            health = self.check_service(
                name=name,
                module_name=service_info['module_name'],
                package=service_info['package']
            )
            results[name] = health
        
        with self._lock:
            self._service_health_cache = results
        
        return results
    
    def get_overall_status(self, services: Optional[Dict[str, ServiceHealth]] = None) -> str:
        """
        获取整体健康状态
        
        Args:
            services: 服务健康信息字典（可选）
        
        Returns:
            整体健康状态（healthy/degraded/unhealthy）
        """
        if services is None:
            services = self._service_health_cache
        
        if not services:
            return HealthStatus.DEGRADED
        
        available_count = sum(1 for s in services.values() if s.available)
        total_count = len(services)
        
        if available_count == total_count:
            return HealthStatus.HEALTHY
        elif available_count > 0:
            return HealthStatus.DEGRADED
        else:
            return HealthStatus.UNHEALTHY
    
    def get_report(self, services: Optional[Dict[str, Dict[str, Any]]] = None) -> Dict[str, Any]:
        """
        获取完整的健康检查报告
        
        Args:
            services: 服务字典（来自 ServiceRegistry）
        
        Returns:
            健康检查报告字典
        """
        # 检查服务
        service_health = {}
        if services:
            service_health = self.check_all_services(services)
        
        # 获取整体状态
        overall_status = self.get_overall_status(service_health)
        
        # 获取系统信息
        system_info = SystemInfo()
        
        # 统计信息
        total_services = len(service_health)
        available_services = sum(1 for s in service_health.values() if s.available)
        unavailable_services = total_services - available_services
        
        return {
            'status': overall_status,
            'system': system_info.to_dict(),
            'services': {
                name: health.to_dict() for name, health in service_health.items()
            },
            'summary': {
                'total_services': total_services,
                'available_services': available_services,
                'unavailable_services': unavailable_services,
                'availability_rate': f"{(available_services / total_services * 100):.1f}%" if total_services > 0 else "N/A"
            },
            'timestamp': __import__('datetime').datetime.now().isoformat(),
        }
    
    def get_available_services(self, services: Optional[Dict[str, Dict[str, Any]]] = None) -> List[str]:
        """
        获取所有可用的服务名称
        
        Args:
            services: 服务字典（来自 ServiceRegistry）
        
        Returns:
            可用服务名称列表
        """
        if services:
            service_health = self.check_all_services(services)
        else:
            service_health = self._service_health_cache
        
        return [name for name, health in service_health.items() if health.available]
    
    def get_unavailable_services(self, services: Optional[Dict[str, Dict[str, Any]]] = None) -> List[Dict[str, Any]]:
        """
        获取所有不可用的服务及其错误信息
        
        Args:
            services: 服务字典（来自 ServiceRegistry）
        
        Returns:
            不可用服务列表（包含名称和错误信息）
        """
        if services:
            service_health = self.check_all_services(services)
        else:
            service_health = self._service_health_cache
        
        return [
            {'name': name, 'error': health.error}
            for name, health in service_health.items()
            if not health.available
        ]
    
    def check_core_modules(self) -> Dict[str, ServiceHealth]:
        """
        检查核心模块（基础层）的健康状态
        
        Returns:
            核心模块健康信息字典
        """
        core_modules = {
            'event_bus': {'module_name': 'event_bus', 'package': 'core.base'},
            'config_manager': {'module_name': 'config_manager', 'package': 'core.base'},
            'logger': {'module_name': 'logger', 'package': 'core.base'},
            'debugger': {'module_name': 'debugger', 'package': 'core.base'},
            'di_container': {'module_name': 'di_container', 'package': 'core.base'},
            'application': {'module_name': 'application', 'package': 'core.base'},
        }
        
        return self.check_all_services(core_modules)


# 全局健康检查器实例
_checker = None


def get_health_checker() -> HealthChecker:
    """获取全局健康检查器实例"""
    global _checker
    if _checker is None:
        _checker = HealthChecker()
    return _checker


def health_check(services: Optional[Dict[str, Dict[str, Any]]] = None) -> Dict[str, Any]:
    """
    执行健康检查（便捷函数）
    
    Args:
        services: 服务字典
    
    Returns:
        健康检查报告
    """
    return get_health_checker().get_report(services)