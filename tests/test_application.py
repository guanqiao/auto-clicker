# -*- coding: utf-8 -*-
"""
应用启动器测试
"""

import pytest
from core.base.application import (
    Application,
    get_application,
    create_app,
    ApplicationState,
)


class TestApplication:
    """应用启动器测试类"""
    
    def setup_method(self):
        """每次测试前重置应用实例"""
        # 重置全局应用实例
        Application._instance = None
        
        # 重置全局变量
        import core.base.application
        core.base.application._application = None
    
    def test_application_is_singleton(self):
        """测试应用实例是单例"""
        app1 = get_application()
        app2 = get_application()
        
        assert app1 is app2
    
    def test_initial_state(self):
        """测试初始状态"""
        app = get_application()
        
        assert app.state == ApplicationState.NOT_STARTED
    
    def test_initialize_changes_state(self):
        """测试初始化改变状态"""
        app = get_application()
        app.initialize({'logging': {'level': 'DEBUG'}})
        
        assert app.state == ApplicationState.INITIALIZING
    
    def test_start_changes_state(self):
        """测试启动改变状态"""
        app = get_application()
        app.initialize({'logging': {'level': 'DEBUG'}})
        app.start()
        
        assert app.state == ApplicationState.RUNNING
    
    def test_stop_changes_state(self):
        """测试停止改变状态"""
        app = get_application()
        app.initialize({'logging': {'level': 'DEBUG'}})
        app.start()
        app.stop()
        
        assert app.state == ApplicationState.STOPPED
    
    def test_add_startup_hook(self):
        """测试添加启动钩子"""
        app = get_application()
        hook_called = []
        
        def test_hook():
            hook_called.append(True)
        
        app.add_startup_hook(test_hook)
        app.initialize({'logging': {'level': 'DEBUG'}})
        app.start()
        
        assert len(hook_called) == 1
    
    def test_add_shutdown_hook(self):
        """测试添加关闭钩子"""
        app = get_application()
        hook_called = []
        
        def test_hook():
            hook_called.append(True)
        
        app.add_shutdown_hook(test_hook)
        app.initialize({'logging': {'level': 'DEBUG'}})
        app.start()
        app.stop()
        
        assert len(hook_called) == 1
    
    def test_set_and_get_service(self):
        """测试设置和获取服务"""
        app = get_application()
        
        class TestService:
            pass
        
        service = TestService()
        app.set_service('test', service)
        
        assert app.has_service('test') is True
        assert app.get_service('test') is service
    
    def test_get_nonexistent_service(self):
        """测试获取不存在的服务"""
        app = get_application()
        
        assert app.get_service('nonexistent') is None
        assert app.has_service('nonexistent') is False
    
    def test_initialize_twice_raises(self):
        """测试重复初始化抛出异常"""
        app = get_application()
        app.initialize({'logging': {'level': 'DEBUG'}})
        
        with pytest.raises(RuntimeError):
            app.initialize({'logging': {'level': 'DEBUG'}})
    
    def test_start_before_initialize_raises(self):
        """测试未初始化就启动抛出异常"""
        app = get_application()
        
        with pytest.raises(RuntimeError):
            app.start()
    
    def test_create_app(self):
        """测试create_app便捷函数"""
        app = create_app({'logging': {'level': 'DEBUG'}})
        
        assert app.state == ApplicationState.INITIALIZING
        assert app._logger is not None
        assert app._config_manager is not None
        assert app._event_bus is not None
        assert app._container is not None
    
    def test_chained_method_calls(self):
        """测试链式方法调用"""
        hook_called = []
        
        def test_hook():
            hook_called.append(True)
        
        app = get_application()
        app.add_startup_hook(test_hook) \
           .add_shutdown_hook(test_hook) \
           .initialize({'logging': {'level': 'DEBUG'}}) \
           .start()
        
        assert len(hook_called) == 1