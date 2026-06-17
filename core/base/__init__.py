# -*- coding: utf-8 -*-
"""
AutoClicker 基础层模块包
提供基础设施，无业务逻辑
"""

from core.base.event_bus import EventBus, get_event_bus, Event, EventNames, EventPriority
from core.base.config_manager import ConfigManager, get_config_manager, ConfigItem
from core.base.logger import Logger, get_logger, get_main_logger, init_logging
from core.base.debugger import Debugger, get_debugger, Breakpoint, DebugState, DebugEvent
from core.base.di_container import (
    DIContainer,
    get_container,
    register_service,
    register_singleton,
    resolve,
    try_resolve,
    Lifetime,
)
from core.base.application import (
    Application,
    get_application,
    create_app,
    run_app,
    ApplicationState,
)
from core.base.health_check import (
    HealthChecker,
    get_health_checker,
    health_check,
    HealthStatus,
    ServiceHealth,
)

__all__ = [
    # 事件总线
    'EventBus', 'get_event_bus', 'Event', 'EventNames', 'EventPriority',

    # 配置管理
    'ConfigManager', 'get_config_manager', 'ConfigItem',

    # 日志系统
    'Logger', 'get_logger', 'get_main_logger', 'init_logging',

    # 调试器
    'Debugger', 'get_debugger', 'Breakpoint', 'DebugState', 'DebugEvent',

    # 依赖注入容器
    'DIContainer', 'get_container', 'register_service', 'register_singleton',
    'resolve', 'try_resolve', 'Lifetime',

    # 应用启动器
    'Application', 'get_application', 'create_app', 'run_app', 'ApplicationState',

    # 健康检查
    'HealthChecker', 'get_health_checker', 'health_check', 'HealthStatus', 'ServiceHealth',
]