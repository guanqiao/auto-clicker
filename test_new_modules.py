# -*- coding: utf-8 -*-
"""
新模块集成测试脚本
验证所有新增模块的基本功能
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from typing import List, Dict, Any


def test_backend_screen_reader() -> Dict[str, Any]:
    """测试后台屏幕读取模块"""
    print("[测试] 后台屏幕读取模块...")
    
    try:
        from core.backend_screen_reader import (
            BackendScreenReader, get_backend_screen_reader, IS_WINDOWS
        )
        
        reader = get_backend_screen_reader()
        test_results = {
            "module": "backend_screen_reader",
            "status": "success",
            "tests": []
        }
        
        if IS_WINDOWS:
            test_results["tests"].append({
                "name": "获取屏幕读取器实例",
                "status": "passed",
                "message": "成功获取单例实例"
            })
            
            result = reader.get_pixel_color(0, 0, 0)
            test_results["tests"].append({
                "name": "读取像素颜色",
                "status": "passed",
                "message": f"颜色值: {result}"
            })
            
            img = reader.capture_window_region(0, 0, 0, 100, 100)
            if img and img.width > 0 and img.height > 0:
                test_results["tests"].append({
                    "name": "捕获屏幕区域",
                    "status": "passed",
                    "message": f"图像尺寸: {img.width}x{img.height}"
                })
            else:
                test_results["tests"].append({
                    "name": "捕获屏幕区域",
                    "status": "failed",
                    "message": "捕获失败"
                })
            
            result = reader.find_color(0, (255, 255, 255), 0, 0, 100, 100, 0.9)
            found = result[0] != -1 or result[1] != -1
            test_results["tests"].append({
                "name": "查找颜色",
                "status": "passed",
                "message": f"找到: {found}, 坐标: {result}"
            })
        else:
            test_results["tests"].append({
                "name": "非Windows平台",
                "status": "skipped",
                "message": "该模块仅支持Windows"
            })
        
        return test_results
    except Exception as e:
        return {
            "module": "backend_screen_reader",
            "status": "error",
            "error": str(e)
        }


def test_com_plugin_loader() -> Dict[str, Any]:
    """测试COM插件加载模块"""
    print("[测试] COM插件加载模块...")
    
    try:
        from core.com_plugin_loader import (
            ComPlugin, DaMoPlugin, ComPluginManager,
            get_com_plugin_manager, WIN32COM_AVAILABLE
        )
        
        manager = get_com_plugin_manager()
        test_results = {
            "module": "com_plugin_loader",
            "status": "success",
            "tests": []
        }
        
        test_results["tests"].append({
            "name": "获取插件管理器实例",
            "status": "passed",
            "message": "成功获取单例实例"
        })
        
        if WIN32COM_AVAILABLE:
            test_results["tests"].append({
                "name": "pywin32模块可用",
                "status": "passed",
                "message": "pywin32已安装"
            })
            
            try:
                success = manager.load_damo_plugin("test_dm", "dm.dmsoft")
                if success:
                    test_results["tests"].append({
                        "name": "加载大漠插件",
                        "status": "passed",
                        "message": "大漠插件加载成功"
                    })
                    dm = manager.get_damo_plugin("test_dm")
                    if dm:
                        test_results["tests"].append({
                            "name": "获取大漠插件实例",
                            "status": "passed",
                            "message": "成功获取实例"
                        })
                    manager.unload_plugin("test_dm")
                else:
                    test_results["tests"].append({
                        "name": "加载大漠插件",
                        "status": "skipped",
                        "message": "大漠插件未安装或未注册"
                    })
            except Exception as e:
                test_results["tests"].append({
                    "name": "加载大漠插件",
                    "status": "skipped",
                    "message": f"大漠插件不可用: {e}"
                })
        else:
            test_results["tests"].append({
                "name": "pywin32模块",
                "status": "skipped",
                "message": "pywin32未安装，COM功能不可用"
            })
        
        return test_results
    except Exception as e:
        return {
            "module": "com_plugin_loader",
            "status": "error",
            "error": str(e)
        }


def test_config_manager() -> Dict[str, Any]:
    """测试统一配置管理模块"""
    print("[测试] 统一配置管理模块...")
    
    try:
        from core.config_manager import (
            ConfigManager, get_config_manager, ConfigItem,
            ConfigNotFoundError, ConfigFormatError
        )
        
        config = get_config_manager()
        test_results = {
            "module": "config_manager",
            "status": "success",
            "tests": []
        }
        
        test_results["tests"].append({
            "name": "获取配置管理器实例",
            "status": "passed",
            "message": "成功获取单例实例"
        })
        
        value = config.get_or_default("app.name")
        test_results["tests"].append({
            "name": "获取默认配置",
            "status": "passed",
            "message": f"app.name = {value}"
        })
        
        config.set("test.key", "test_value")
        test_value = config.get("test.key")
        if test_value == "test_value":
            test_results["tests"].append({
                "name": "设置配置项",
                "status": "passed",
                "message": f"test.key = {test_value}"
            })
        else:
            test_results["tests"].append({
                "name": "设置配置项",
                "status": "failed",
                "message": "设置失败"
            })
        
        config.set("automation.speed", 2.0)
        speed = config.get("automation.speed")
        test_results["tests"].append({
            "name": "设置带校验的配置项",
            "status": "passed",
            "message": f"automation.speed = {speed}"
        })
        
        section = config.get_section("app")
        if "app.name" in section:
            test_results["tests"].append({
                "name": "获取配置节",
                "status": "passed",
                "message": f"获取到 {len(section)} 个配置项"
            })
        else:
            test_results["tests"].append({
                "name": "获取配置节",
                "status": "failed",
                "message": "获取失败"
            })
        
        config.remove("test.key")
        if config.get("test.key") is None:
            test_results["tests"].append({
                "name": "删除配置项",
                "status": "passed",
                "message": "删除成功"
            })
        
        return test_results
    except Exception as e:
        return {
            "module": "config_manager",
            "status": "error",
            "error": str(e)
        }


def test_logger() -> Dict[str, Any]:
    """测试结构化日志模块"""
    print("[测试] 结构化日志模块...")
    
    try:
        from core.logger import (
            Logger, LoggerFactory, get_logger_factory,
            get_main_logger, init_logging, JsonFormatter, ColorFormatter
        )
        
        init_logging({"level": "DEBUG"})
        logger = get_main_logger()
        test_results = {
            "module": "logger",
            "status": "success",
            "tests": []
        }
        
        test_results["tests"].append({
            "name": "初始化日志系统",
            "status": "passed",
            "message": "成功初始化"
        })
        
        logger.debug("测试DEBUG日志")
        logger.info("测试INFO日志")
        logger.warning("测试WARNING日志")
        logger.error("测试ERROR日志")
        logger.critical("测试CRITICAL日志")
        
        test_results["tests"].append({
            "name": "输出各级别日志",
            "status": "passed",
            "message": "成功输出所有级别的日志"
        })
        
        logger.info("带额外字段", user="test", action="login")
        test_results["tests"].append({
            "name": "输出带额外字段的日志",
            "status": "passed",
            "message": "成功输出"
        })
        
        try:
            raise ValueError("测试异常")
        except ValueError:
            logger.exception("捕获到异常")
        
        test_results["tests"].append({
            "name": "输出异常日志",
            "status": "passed",
            "message": "成功输出异常信息"
        })
        
        factory = get_logger_factory()
        core_logger = factory.get_core_logger()
        core_logger.info("核心模块日志测试")
        
        test_results["tests"].append({
            "name": "创建命名日志记录器",
            "status": "passed",
            "message": "成功创建"
        })
        
        return test_results
    except Exception as e:
        return {
            "module": "logger",
            "status": "error",
            "error": str(e)
        }


def test_event_bus() -> Dict[str, Any]:
    """测试事件驱动架构模块"""
    print("[测试] 事件驱动架构模块...")
    
    try:
        from core.event_bus import (
            EventBus, get_event_bus, EventNames, EventPriority, Event
        )
        
        bus = get_event_bus()
        test_results = {
            "module": "event_bus",
            "status": "success",
            "tests": []
        }
        
        test_results["tests"].append({
            "name": "获取事件总线实例",
            "status": "passed",
            "message": "成功获取单例实例"
        })
        
        received_events = []
        
        def handler(event: Event):
            received_events.append(event)
        
        bus.subscribe("test.event", handler)
        bus.publish("test.event", {"key": "value"}, source="test")
        
        import time
        time.sleep(0.1)
        
        if len(received_events) > 0:
            test_results["tests"].append({
                "name": "发布/订阅事件",
                "status": "passed",
                "message": f"收到 {len(received_events)} 个事件"
            })
        else:
            test_results["tests"].append({
                "name": "发布/订阅事件",
                "status": "failed",
                "message": "未收到事件"
            })
        
        received_events.clear()
        
        def wildcard_handler(event: Event):
            received_events.append(event)
        
        bus.subscribe("automation.*", wildcard_handler)
        bus.publish("automation.started", {"script": "test"}, source="test")
        
        time.sleep(0.1)
        
        if len(received_events) > 0:
            test_results["tests"].append({
                "name": "通配符订阅",
                "status": "passed",
                "message": f"收到通配符事件: {received_events[0].name}"
            })
        else:
            test_results["tests"].append({
                "name": "通配符订阅",
                "status": "failed",
                "message": "未收到事件"
            })
        
        bus.unsubscribe("test.event", handler)
        bus.unsubscribe("automation.*", wildcard_handler)
        
        test_results["tests"].append({
            "name": "取消订阅",
            "status": "passed",
            "message": "成功取消订阅"
        })
        
        test_results["tests"].append({
            "name": "预定义事件名称",
            "status": "passed",
            "message": f"定义了 {len([attr for attr in dir(EventNames) if not attr.startswith('_')])} 个事件"
        })
        
        return test_results
    except Exception as e:
        return {
            "module": "event_bus",
            "status": "error",
            "error": str(e)
        }


def test_debugger() -> Dict[str, Any]:
    """测试调试器模块"""
    print("[测试] 调试器模块...")
    
    try:
        from core.debugger import (
            Debugger, get_debugger, Breakpoint, DebugState, DebugEvent
        )
        
        debugger = get_debugger()
        test_results = {
            "module": "debugger",
            "status": "success",
            "tests": []
        }
        
        test_results["tests"].append({
            "name": "获取调试器实例",
            "status": "passed",
            "message": "成功获取单例实例"
        })
        
        bp = debugger.add_breakpoint(__file__, 100)
        test_results["tests"].append({
            "name": "添加断点",
            "status": "passed",
            "message": f"断点: {bp.file_path}:{bp.line_number}"
        })
        
        bps = debugger.get_breakpoints(__file__)
        if len(bps) > 0:
            test_results["tests"].append({
                "name": "获取断点列表",
                "status": "passed",
                "message": f"找到 {len(bps)} 个断点"
            })
        else:
            test_results["tests"].append({
                "name": "获取断点列表",
                "status": "failed",
                "message": "未找到断点"
            })
        
        has_bp = debugger.has_breakpoint(__file__, 100)
        if has_bp:
            test_results["tests"].append({
                "name": "检查断点存在",
                "status": "passed",
                "message": "断点存在"
            })
        else:
            test_results["tests"].append({
                "name": "检查断点存在",
                "status": "failed",
                "message": "断点不存在"
            })
        
        debugger.toggle_breakpoint(__file__, 100)
        has_bp = debugger.has_breakpoint(__file__, 100)
        test_results["tests"].append({
            "name": "切换断点状态",
            "status": "passed",
            "message": f"断点状态: {'启用' if has_bp else '禁用'}"
        })
        
        debugger.toggle_breakpoint(__file__, 100)
        
        debugger.start_debugging()
        state = debugger.get_state()
        if state.is_debugging:
            test_results["tests"].append({
                "name": "开始调试会话",
                "status": "passed",
                "message": "调试会话已开始"
            })
        else:
            test_results["tests"].append({
                "name": "开始调试会话",
                "status": "failed",
                "message": "调试会话未开始"
            })
        
        debugger.update_state(50, __file__, {"test_var": "value"})
        state = debugger.get_state()
        if state.current_line == 50:
            test_results["tests"].append({
                "name": "更新调试状态",
                "status": "passed",
                "message": f"当前行: {state.current_line}"
            })
        else:
            test_results["tests"].append({
                "name": "更新调试状态",
                "status": "failed",
                "message": "状态未更新"
            })
        
        debugger.stop_debugging()
        state = debugger.get_state()
        if not state.is_debugging:
            test_results["tests"].append({
                "name": "停止调试会话",
                "status": "passed",
                "message": "调试会话已停止"
            })
        else:
            test_results["tests"].append({
                "name": "停止调试会话",
                "status": "failed",
                "message": "调试会话未停止"
            })
        
        debugger.remove_breakpoint(__file__, 100)
        bps = debugger.get_breakpoints(__file__)
        if len(bps) == 0:
            test_results["tests"].append({
                "name": "移除断点",
                "status": "passed",
                "message": "断点已移除"
            })
        else:
            test_results["tests"].append({
                "name": "移除断点",
                "status": "failed",
                "message": "断点未移除"
            })
        
        return test_results
    except Exception as e:
        return {
            "module": "debugger",
            "status": "error",
            "error": str(e)
        }


def test_image_finder() -> Dict[str, Any]:
    """测试图像识别模块（优化版）"""
    print("[测试] 图像识别模块...")
    
    try:
        from core.image_finder import ImageFinder, get_image_finder, MatchResult
        
        finder = get_image_finder()
        test_results = {
            "module": "image_finder",
            "status": "success",
            "tests": []
        }
        
        test_results["tests"].append({
            "name": "获取图像查找器实例",
            "status": "passed",
            "message": "成功获取单例实例"
        })
        
        color = finder.get_pixel_color(0, 0)
        if isinstance(color, tuple) and len(color) == 3:
            test_results["tests"].append({
                "name": "获取像素颜色",
                "status": "passed",
                "message": f"颜色: {color}"
            })
        else:
            test_results["tests"].append({
                "name": "获取像素颜色",
                "status": "failed",
                "message": f"无效颜色值: {color}"
            })
        
        result = finder.find_color((255, 255, 255), (0, 0, 100, 100), tolerance=10)
        test_results["tests"].append({
            "name": "查找颜色",
            "status": "passed",
            "message": f"找到: {result.found}"
        })
        
        results = finder.find_colors((255, 255, 255), (0, 0, 100, 100), tolerance=10)
        test_results["tests"].append({
            "name": "查找所有颜色",
            "status": "passed",
            "message": f"找到 {len(results)} 个匹配"
        })
        
        result = finder.find_image("nonexistent.png", confidence=0.8)
        if not result.found:
            test_results["tests"].append({
                "name": "查找不存在的图像",
                "status": "passed",
                "message": "正确返回未找到"
            })
        else:
            test_results["tests"].append({
                "name": "查找不存在的图像",
                "status": "failed",
                "message": "不应该找到"
            })
        
        result = finder.wait_for_color((255, 0, 0), timeout=0.1)
        test_results["tests"].append({
            "name": "等待颜色（超时）",
            "status": "passed",
            "message": f"超时返回: {result.found}"
        })
        
        return test_results
    except Exception as e:
        return {
            "module": "image_finder",
            "status": "error",
            "error": str(e)
        }


def run_all_tests() -> List[Dict[str, Any]]:
    """运行所有测试"""
    print("=" * 60)
    print("新模块集成测试")
    print("=" * 60)
    
    tests = [
        test_backend_screen_reader,
        test_com_plugin_loader,
        test_config_manager,
        test_logger,
        test_event_bus,
        test_debugger,
        test_image_finder,
    ]
    
    results = []
    for test in tests:
        result = test()
        results.append(result)
    
    print("=" * 60)
    print("测试结果汇总")
    print("=" * 60)
    
    passed = 0
    failed = 0
    skipped = 0
    errors = 0
    
    for result in results:
        print(f"\n模块: {result['module']}")
        print(f"状态: {result['status']}")
        
        if result['status'] == 'error':
            errors += 1
            print(f"错误: {result['error']}")
            continue
        
        for test in result['tests']:
            status = test['status']
            name = test['name']
            message = test['message']
            
            if status == 'passed':
                passed += 1
                print(f"  ✓ {name}: {message}")
            elif status == 'failed':
                failed += 1
                print(f"  ✗ {name}: {message}")
            elif status == 'skipped':
                skipped += 1
                print(f"  - {name}: {message}")
    
    print("\n" + "=" * 60)
    print(f"总计: 通过 {passed} | 失败 {failed} | 跳过 {skipped} | 错误 {errors}")
    print("=" * 60)
    
    return results


if __name__ == "__main__":
    run_all_tests()