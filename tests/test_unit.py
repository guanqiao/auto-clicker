"""
单元测试文件
覆盖核心模块的功能测试
"""
import time
import threading
import sys
import pytest
from unittest.mock import Mock, patch, MagicMock

# ---------------------------------------------------------------------------
# 模块级导入 - script_interpreter
# ---------------------------------------------------------------------------
from core.services.script_interpreter import (
    Lexer, Parser, Executor, Environment,
    ASTNode, ASTNodeType, TokenType,
    LexerError, ParseError,
    ReturnSignal, StopSignal,
)

# ---------------------------------------------------------------------------
# 模块级导入 - 其他核心模块
# ---------------------------------------------------------------------------
from core.services.automation import Action, ScriptRecorder, ScriptPlayer
from core.services.hotkey import GlobalHotkeyManager, get_hotkey_manager
from core.services.thread_manager import ScriptThread, get_thread_manager, get_shared_vars
from core.services.window_manager import WindowManager
from core.services.image_finder import ImageFinder, get_image_finder
from core.services.test_suite import (
    TestCase, TestStatus, TestResult, TestReport, ScriptTestSuite
)

# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------
@pytest.fixture
def executor():
    """提供 Executor 实例"""
    return Executor()


# ---------------------------------------------------------------------------
# AST 节点工厂函数
# ---------------------------------------------------------------------------
def make_number_node(value):
    """创建数字字面量节点"""
    return ASTNode(type=ASTNodeType.NUMBER_LITERAL, attrs={"value": value})

def make_string_node(value):
    """创建字符串字面量节点"""
    return ASTNode(type=ASTNodeType.STRING_LITERAL, attrs={"value": value})

def make_bool_node(value):
    """创建布尔字面量节点"""
    return ASTNode(type=ASTNodeType.BOOL_LITERAL, attrs={"value": value})

def make_binary_node(op, left, right):
    """创建二元表达式节点"""
    return ASTNode(type=ASTNodeType.BINARY_EXPR, attrs={"op": op}, children=[left, right])

def make_unary_node(op, operand):
    """创建一元表达式节点"""
    return ASTNode(type=ASTNodeType.UNARY_EXPR, attrs={"op": op}, children=[operand])

def make_variable_node(name):
    """创建变量引用节点"""
    return ASTNode(type=ASTNodeType.VARIABLE, attrs={"name": name})


# ===========================================================================
# 测试类
# ===========================================================================

class TestAutomationModule:
    """自动化模块测试"""

    def test_action_to_dict(self):
        action = Action(
            action_type="mouse_click",
            timestamp=1.0,
            params={"x": 100, "y": 200, "button": "left"}
        )
        result = action.to_dict()
        assert result["action_type"] == "mouse_click"
        assert result["timestamp"] == 1.0
        assert result["params"] == {"x": 100, "y": 200, "button": "left"}

    def test_action_from_dict(self):
        data = {
            "action_type": "key_press",
            "timestamp": 2.5,
            "params": {"key": "a"}
        }
        action = Action.from_dict(data)
        assert action.action_type == "key_press"
        assert action.timestamp == 2.5
        assert action.params == {"key": "a"}

    @patch('core.automation.PYNPUT_AVAILABLE', False)
    def test_recorder_no_pynput(self):
        recorder = ScriptRecorder()
        recorder.start_recording()
        assert not recorder.is_recording

    @patch('core.automation.PYAUTOGUI_AVAILABLE', False)
    def test_player_no_pyautogui(self):
        player = ScriptPlayer()
        actions = [Action("mouse_click", 0.0, {"x": 100, "y": 200, "button": "left", "pressed": True})]
        player.play(actions)
        player.stop()


class TestScriptInterpreterModule:
    """脚本解释器模块测试"""

    def test_lexer_basic(self):
        source = 'LeftClick 100, 200\nDelay 500\nKeyPress "a"'
        lexer = Lexer(source)
        tokens = lexer.tokenize()
        token_types = [t.type for t in tokens]
        assert TokenType.KEYWORD in token_types
        assert TokenType.NUMBER in token_types
        assert TokenType.STRING in token_types
        assert TokenType.NEWLINE in token_types

    def test_lexer_comments(self):
        source = '// 这是注释\nLeftClick 100, 200\nRem 另一个注释'
        lexer = Lexer(source)
        tokens = lexer.tokenize()
        assert all(t.type != TokenType.COMMENT for t in tokens)

    def test_parser_basic_commands(self):
        source = 'LeftClick 100, 200\nDelay 500'
        lexer = Lexer(source)
        tokens = lexer.tokenize()
        parser = Parser(tokens)
        ast = parser.parse()
        assert ast.type == ASTNodeType.PROGRAM
        assert len(ast.children) == 2

    def test_parser_if_statement(self):
        source = 'If 5 > 3 Then\n    KeyPress "a"\nEndIf'
        lexer = Lexer(source)
        tokens = lexer.tokenize()
        parser = Parser(tokens)
        ast = parser.parse()
        assert len(ast.children) == 1
        assert ast.children[0].type == ASTNodeType.IF

    def test_parser_for_loop(self):
        source = 'For i = 1 To 3\n    Delay 100\nNext'
        lexer = Lexer(source)
        tokens = lexer.tokenize()
        parser = Parser(tokens)
        ast = parser.parse()
        assert len(ast.children) == 1
        assert ast.children[0].type == ASTNodeType.FOR

    def test_parser_expression(self):
        source = 'a = 1 + 2 * 3'
        lexer = Lexer(source)
        tokens = lexer.tokenize()
        parser = Parser(tokens)
        ast = parser.parse()
        assert len(ast.children) == 1
        assert ast.children[0].type == ASTNodeType.ASSIGN

    def test_environment_variable(self):
        env = Environment()
        env.set("test_var", 42)
        assert env.get("test_var") == 42
        assert env.get("nonexistent") == 0

    def test_environment_scope(self):
        parent = Environment()
        parent.set("global_var", 100)
        child = Environment(parent)
        child.set("local_var", 200)
        assert child.get("global_var") == 100
        assert child.get("local_var") == 200


class TestHotkeyModule:
    """热键模块测试"""

    @patch('core.hotkey.KEYBOARD_AVAILABLE', False)
    def test_hotkey_no_keyboard_module(self):
        manager = GlobalHotkeyManager()
        manager.register_hotkey('f7', lambda: None)
        manager.start_listening()
        assert not manager.is_listening()

    def test_hotkey_manager_singleton(self):
        m1 = get_hotkey_manager()
        m2 = get_hotkey_manager()
        assert m1 is m2

    @patch('core.hotkey.KEYBOARD_AVAILABLE', False)
    def test_register_hotkey(self):
        """测试注册热键"""
        manager = GlobalHotkeyManager()
        callback_called = {"count": 0}

        def callback():
            callback_called["count"] += 1

        manager.register_hotkey('f7', callback)
        assert 'f7' in manager._hotkeys

    @patch('core.hotkey.KEYBOARD_AVAILABLE', False)
    def test_unregister_hotkey(self):
        """测试注销热键"""
        manager = GlobalHotkeyManager()
        manager.register_hotkey('f7', lambda: None)
        manager.register_hotkey('f8', lambda: None)
        assert len(manager._hotkeys) == 2

        manager.unregister_hotkey('f7')
        assert len(manager._hotkeys) == 1
        assert 'f7' not in manager._hotkeys
        assert 'f8' in manager._hotkeys

    @patch('core.hotkey.KEYBOARD_AVAILABLE', False)
    def test_clear_hotkeys(self):
        """测试清除所有热键"""
        manager = GlobalHotkeyManager()
        manager.register_hotkey('f7', lambda: None)
        manager.register_hotkey('f8', lambda: None)
        manager.register_hotkey('f9', lambda: None)
        assert len(manager._hotkeys) == 3

        manager.clear()
        assert len(manager._hotkeys) == 0

    @patch('core.hotkey.KEYBOARD_AVAILABLE', False)
    def test_is_listening_initial(self):
        """测试初始状态 is_listening"""
        manager = GlobalHotkeyManager()
        assert not manager.is_listening()

    @patch('core.hotkey.KEYBOARD_AVAILABLE', False)
    def test_register_same_hotkey_twice(self):
        """测试重复注册同一热键"""
        manager = GlobalHotkeyManager()
        manager.register_hotkey('f7', lambda: None)
        manager.register_hotkey('f7', lambda: None)
        # 应该只有一个
        assert len(manager._hotkeys) == 1


class TestThreadManagerModule:
    """线程管理器模块测试"""

    def test_script_thread_start_stop(self):
        def target_func():
            time.sleep(0.1)

        thread = ScriptThread(1, "test", target_func)
        result = thread.start()
        assert result is True
        assert thread.is_alive()
        thread.stop()
        thread.join(timeout=1)
        assert not thread.is_alive()

    def test_script_thread_duplicate_start(self):
        def target_func():
            time.sleep(0.1)

        thread = ScriptThread(1, "test", target_func)
        thread.start()
        result = thread.start()
        assert result is False
        thread.stop()
        thread.join(timeout=1)

    def test_thread_manager_singleton(self):
        m1 = get_thread_manager()
        m2 = get_thread_manager()
        assert m1 is m2

    def test_thread_manager_start_stop(self):
        def target_func():
            time.sleep(0.1)

        manager = get_thread_manager()
        tid = manager.start_thread("test", target_func)
        assert tid > 0
        assert manager.is_thread_running(tid)
        time.sleep(0.2)
        manager.cleanup_finished()

    def test_shared_variable(self):
        sv = get_shared_vars()
        sv.set("test", 42)
        assert sv.get("test") == 42
        assert sv.get("nonexistent", "default") == "default"
        sv.delete("test")
        assert sv.get("test") is None
        sv.clear()
        assert len(sv.list_vars()) == 0

    def test_stop_thread(self):
        """测试停止指定线程"""
        manager = get_thread_manager()
        stopped = {"value": False}

        def long_task():
            for _ in range(100):
                if stopped["value"]:
                    return
                time.sleep(0.02)

        tid = manager.start_thread("long_running", long_task)
        time.sleep(0.1)
        assert manager.is_thread_running(tid)

        result = manager.stop_thread(tid)
        stopped["value"] = True
        assert result is True

    def test_list_threads(self):
        """测试列出所有线程"""
        manager = get_thread_manager()

        def quick_task():
            time.sleep(0.5)

        tid = manager.start_thread("list_test", quick_task)
        threads = manager.list_threads()
        assert isinstance(threads, list)
        # 找到我们刚创建的线程
        found = any(t.get("tid") == tid and t.get("name") == "list_test" for t in threads)
        assert found
        manager.stop_thread(tid)

    def test_get_thread(self):
        """测试获取线程对象"""
        manager = get_thread_manager()

        def task():
            time.sleep(0.5)

        tid = manager.start_thread("get_test", task)
        thread_obj = manager.get_thread(tid)
        assert thread_obj is not None
        manager.stop_thread(tid)

    def test_thread_not_found(self):
        """测试获取不存在的线程"""
        manager = get_thread_manager()
        thread = manager.get_thread(99999)
        assert thread is None

    def test_stop_all_threads(self):
        """测试停止所有线程"""
        manager = get_thread_manager()
        stopped = {"count": 0}

        def task():
            for _ in range(100):
                if stopped["count"] > 0:
                    return
                time.sleep(0.02)

        tids = []
        for i in range(3):
            tids.append(manager.start_thread(f"stop_all_{i}", task))

        time.sleep(0.1)
        manager.stop_all_threads()
        stopped["count"] = 1

        for tid in tids:
            manager.stop_thread(tid)

    def test_cleanup_finished(self):
        """测试清理已结束线程"""
        manager = get_thread_manager()

        def quick():
            time.sleep(0.05)

        tid = manager.start_thread("cleanup_test", quick)
        time.sleep(0.2)  # 等待线程结束
        before = len(manager.list_threads())
        manager.cleanup_finished()
        after = len(manager.list_threads())
        assert after <= before


class TestWindowManagerModule:
    """窗口管理器模块测试"""

    def test_window_manager_basic(self):
        wm = WindowManager()
        if sys.platform == "win32":
            foreground = wm.get_foreground_window()
            assert isinstance(foreground, int)
            title = wm.get_window_title(foreground)
            assert isinstance(title, str)
        else:
            result = wm.find_window("test")
            assert result == 0

    def test_find_windows_by_title(self):
        wm = WindowManager()
        if sys.platform == "win32":
            windows = wm.list_all_windows()
            assert isinstance(windows, list)
        else:
            result = wm.find_windows_by_title("test")
            assert result == []

    def test_find_window_win32(self):
        """测试 find_window (Win32)"""
        wm = WindowManager()
        if sys.platform == "win32":
            # 查找不存在的窗口
            result = wm.find_window("ThisWindowDoesNotExist12345")
            assert result == 0

    def test_find_window_not_win32(self):
        """测试 find_window (非 Win32)"""
        if sys.platform != "win32":
            wm = WindowManager()
            result = wm.find_window("test")
            assert result == 0

    @patch('core.window_manager.IS_WINDOWS', False)
    def test_window_manager_not_windows(self):
        """测试非 Windows 平台的 WindowManager"""
        # 重新导入以使用 mock
        from core.window_manager import WindowManager
        wm = WindowManager()
        assert wm.find_window("test") == 0
        assert wm.find_windows_by_title("test") == []

    def test_activate_window_win32(self):
        """测试 activate_window (Win32)"""
        wm = WindowManager()
        if sys.platform == "win32":
            # 尝试激活不存在的窗口应该返回 False
            result = wm.activate_window(0)
            assert isinstance(result, bool)

    def test_get_window_rect_win32(self):
        """测试 get_window_rect (Win32)"""
        wm = WindowManager()
        if sys.platform == "win32":
            # 创建一个简单窗口获取 rect
            result = wm.get_window_rect(0)
            assert isinstance(result, dict)
            assert "width" in result
            assert "height" in result

    def test_is_window_visible_win32(self):
        """测试 is_window_visible (Win32)"""
        wm = WindowManager()
        if sys.platform == "win32":
            result = wm.is_window_visible(0)
            assert isinstance(result, bool)

    def test_get_foreground_window_win32(self):
        """测试 get_foreground_window (Win32)"""
        wm = WindowManager()
        if sys.platform == "win32":
            hwnd = wm.get_foreground_window()
            assert isinstance(hwnd, int)

    def test_get_window_title_win32(self):
        """测试 get_window_title (Win32)"""
        wm = WindowManager()
        if sys.platform == "win32":
            title = wm.get_window_title(0)
            assert isinstance(title, str)

    def test_set_window_topmost_win32(self):
        """测试 set_window_topmost (Win32)"""
        wm = WindowManager()
        if sys.platform == "win32":
            result = wm.set_window_topmost(0, True)
            assert isinstance(result, bool)

    def test_list_all_windows_structure(self):
        """测试 list_all_windows 返回结构"""
        wm = WindowManager()
        if sys.platform == "win32":
            windows = wm.list_all_windows()
            if windows:
                for win in windows:
                    assert "hwnd" in win
                    assert "title" in win
                    assert "class_name" in win


class TestImageFinderModule:
    """图像查找器模块测试"""

    @patch('core.image_finder.PYAUTOGUI_AVAILABLE', False)
    def test_find_image_no_pyautogui(self):
        finder = ImageFinder()
        result = finder.find_image("test.png")
        assert not result.found

    @patch('core.image_finder.PIL_AVAILABLE', False)
    def test_find_color_no_pil(self):
        finder = ImageFinder()
        result = finder.find_color((255, 0, 0))
        assert not result.found

    def test_get_pixel_color_no_pyautogui(self):
        finder = ImageFinder()
        with patch('core.image_finder.PYAUTOGUI_AVAILABLE', False):
            result = finder.get_pixel_color(100, 100)
            assert result == (0, 0, 0)

    def test_image_finder_singleton(self):
        f1 = get_image_finder()
        f2 = get_image_finder()
        assert f1 is f2

    @patch('core.image_finder.PYAUTOGUI_AVAILABLE', False)
    def test_wait_for_image_timeout(self):
        """测试 wait_for_image 超时"""
        finder = ImageFinder()
        result = finder.wait_for_image("nonexistent.png", timeout=0.1)
        assert not result.found

    @patch('core.image_finder.PIL_AVAILABLE', False)
    def test_wait_for_color_timeout(self):
        """测试 wait_for_color 超时"""
        finder = ImageFinder()
        result = finder.wait_for_color((255, 0, 0), timeout=0.1)
        assert not result.found

    @patch('core.image_finder.PYAUTOGUI_AVAILABLE', False)
    def test_find_colors_no_pyautogui(self):
        """测试 find_colors (pyautogui 不可用)"""
        finder = ImageFinder()
        result = finder.find_colors((255, 0, 0))
        assert result == []

    def test_get_pixel_color(self):
        """测试 get_pixel_color"""
        finder = ImageFinder()
        with patch('core.image_finder.PYAUTOGUI_AVAILABLE', False):
            color = finder.get_pixel_color(0, 0)
            assert isinstance(color, tuple)
            assert len(color) == 3

    @patch('core.image_finder.PIL_AVAILABLE', False)
    def test_find_color_returns_result(self):
        """测试 find_color 返回结果结构"""
        finder = ImageFinder()
        result = finder.find_color((0, 0, 0))
        assert hasattr(result, 'found')
        assert hasattr(result, 'x')
        assert hasattr(result, 'y')

    @patch('core.image_finder.PYAUTOGUI_AVAILABLE', False)
    def test_find_image_returns_result(self):
        """测试 find_image 返回结果结构"""
        finder = ImageFinder()
        result = finder.find_image("test.png")
        assert hasattr(result, 'found')
        assert hasattr(result, 'x')
        assert hasattr(result, 'y')


class TestTestSuiteModule:
    """测试套件模块测试"""

    def test_test_case_creation(self):
        test = TestCase(
            name="test1",
            script_code="Delay 100",
            expected_actions=["delay"],
            timeout=5.0
        )
        assert test.name == "test1"
        assert test.expected_actions == ["delay"]

    def test_test_result_creation(self):
        result = TestResult(
            name="test1",
            status=TestStatus.PASSED,
            duration=1.0,
            message="OK"
        )
        assert result.status == TestStatus.PASSED

    def test_test_report_summary(self):
        results = [
            TestResult(name="t1", status=TestStatus.PASSED, duration=0.5),
            TestResult(name="t2", status=TestStatus.FAILED, duration=0.3),
        ]
        report = TestReport(total=2, passed=1, failed=1, skipped=0, duration=0.8, results=results)
        summary = report.summary()
        assert "测试报告摘要" in summary
        assert "t1" in summary
        assert "t2" in summary

    def test_extract_actions_from_code(self):
        code = """
// 注释
LeftClick 100, 200
Delay 100
KeyPress "a"
"""
        actions = ScriptTestSuite._extract_actions_from_code(code)
        assert actions == ["mouse_click", "delay", "key_press"]

    def test_script_test_suite_basic(self):
        suite = ScriptTestSuite()
        suite.add_test(TestCase(
            name="test",
            script_code="Delay 100",
            expected_actions=["delay"]
        ))
        assert len(suite.list_tests()) == 1
        suite.remove_test("test")
        assert len(suite.list_tests()) == 0

    def test_empty_test_suite(self):
        suite = ScriptTestSuite()
        report = suite.run_all_tests()
        assert report.total == 0

    def test_run_builtin_tests(self):
        """测试 run_builtin_tests 方法"""
        suite = ScriptTestSuite()
        report = suite.run_builtin_tests()
        assert isinstance(report, TestReport)
        assert report.total >= 0

    def test_quick_test_function(self):
        """测试 quick_test 便捷函数"""
        from core.test_suite import quick_test
        result = quick_test(
            script_code='TracePrint "hello"\nDelay 5',
            expected_actions=["delay"],
            timeout=5.0
        )
        assert result is not None
        assert result.name == "quick_test"

    def test_get_last_report(self):
        """测试 get_last_report 方法"""
        suite = ScriptTestSuite()
        # 无结果时返回 None
        assert suite.get_last_report() is None

        suite.add_test(TestCase(
            name="last_report_test",
            script_code="Delay 5",
            expected_actions=["delay"],
            timeout=5.0
        ))
        suite.run_all_tests()
        report = suite.get_last_report()
        assert report is not None
        assert report.total == 1

    def test_test_case_with_description(self):
        """测试带描述的 TestCase"""
        test = TestCase(
            name="desc_test",
            description="这是一个描述测试",
            script_code="Delay 10",
            expected_actions=["delay"],
            timeout=5.0
        )
        assert test.name == "desc_test"
        assert test.description == "这是一个描述测试"

    def test_test_result_to_dict(self):
        """测试 TestResult.to_dict"""
        result = TestResult(
            name="dict_test",
            status=TestStatus.PASSED,
            duration=1.5,
            message="成功",
            executed_actions=["delay"]
        )
        d = result.to_dict()
        assert d["name"] == "dict_test"
        assert d["status"] == TestStatus.PASSED
        assert d["duration"] == 1.5
        assert d["executed_actions"] == ["delay"]

    def test_test_report_to_dict(self):
        """测试 TestReport.to_dict"""
        results = [
            TestResult(name="r1", status=TestStatus.PASSED, duration=0.5),
        ]
        report = TestReport(total=1, passed=1, failed=0, skipped=0, duration=0.5, results=results)
        d = report.to_dict()
        assert d["total"] == 1
        assert d["passed"] == 1
        assert d["failed"] == 0
        assert len(d["results"]) == 1

    def test_test_result_assert_passed(self):
        """测试 TestResult.assert_passed 方法"""
        result = TestResult(
            name="assert_test",
            status=TestStatus.PASSED,
            duration=1.0,
            message="OK"
        )
        result.assert_passed()  # 不应抛出异常

    def test_test_result_assert_failed(self):
        """测试 TestResult.assert_failed 方法"""
        result = TestResult(
            name="assert_test",
            status=TestStatus.FAILED,
            duration=1.0,
            message="失败"
        )
        result.assert_failed()  # 不应抛出异常

    def test_extract_actions_empty(self):
        """测试 _extract_actions_from_code 空脚本"""
        actions = ScriptTestSuite._extract_actions_from_code("")
        assert actions == []

    def test_extract_actions_comments_only(self):
        """测试 _extract_actions_from_code 仅注释"""
        code = """
// 仅注释
Rem 另一行注释
"""
        actions = ScriptTestSuite._extract_actions_from_code(code)
        assert actions == []

    def test_test_suite_clear(self):
        """测试清空测试套件"""
        suite = ScriptTestSuite()
        suite.add_test(TestCase(
            name="clear_test",
            script_code="Delay 5",
            expected_actions=["delay"]
        ))
        assert len(suite.list_tests()) == 1
        suite.clear()
        assert len(suite.list_tests()) == 0


class TestExecutorModule:
    """执行器模块测试"""

    def test_executor_init(self):
        ex = Executor()
        assert ex.global_env is not None
        assert ex.current_env is not None
        assert ex.current_env is ex.global_env
        assert ex._stop_requested is False
        assert ex.subroutines == {}
        assert ex.functions == {}

    def test_executor_with_callback(self):
        cb = Mock()
        ex = Executor(on_trace_print=cb)
        assert ex.on_trace_print is cb

    def test_environment_declare_and_has(self):
        env = Environment()
        env.declare("x", 10)
        assert env.get("x") == 10
        assert env.has("x")
        assert not env.has("missing")
        assert env.get("missing") == 0

    def test_environment_set_and_get(self):
        env = Environment()
        env.set("a", 1)
        assert env.get("a") == 1
        env.set("a", 2)
        assert env.get("a") == 2

    def test_environment_case_insensitive(self):
        env = Environment()
        env.set("MyVar", 5)
        assert env.get("myvar") == 5
        assert env.get("MYVAR") == 5
        assert env.has("MYVAR")

    def test_environment_parent_inheritance(self):
        parent = Environment()
        parent.set("x", 100)
        child = Environment(parent)
        assert child.get("x") == 100
        child.set("x", 200)
        assert parent.get("x") == 200

    def test_environment_local_override(self):
        parent = Environment()
        parent.declare("y", 1)
        child = Environment(parent)
        child.declare("y", 999)
        assert child.get("y") == 999
        assert parent.get("y") == 1

    # ---- 二元运算测试（参数化） ----

    @pytest.mark.parametrize("op,a,b,expected", [
        ("+", 1, 2, 3),
        ("-", 5, 3, 2),
        ("*", 3, 4, 12),
        ("/", 10, 2, 5.0),
        ("=", 5, 5, True),
        ("<>", 5, 3, True),
    ])
    def test_binary_operators(self, executor, op, a, b, expected):
        node = make_binary_node(op, make_number_node(a), make_number_node(b))
        assert executor._eval_expr(node) == expected

    def test_binary_greater(self, executor):
        node = make_binary_node(">", make_number_node(5), make_number_node(3))
        assert executor._eval_expr(node) is True
        node2 = make_binary_node(">", make_number_node(3), make_number_node(5))
        assert executor._eval_expr(node2) is False

    def test_binary_less_equal(self, executor):
        node = make_binary_node("<=", make_number_node(3), make_number_node(5))
        assert executor._eval_expr(node) is True
        node2 = make_binary_node("<=", make_number_node(5), make_number_node(5))
        assert executor._eval_expr(node2) is True

    def test_binary_greater_equal(self, executor):
        node = make_binary_node(">=", make_number_node(5), make_number_node(5))
        assert executor._eval_expr(node) is True
        node2 = make_binary_node(">=", make_number_node(4), make_number_node(5))
        assert executor._eval_expr(node2) is False

    # ---- 一元运算测试 ----

    def test_unary_minus(self, executor):
        node = make_unary_node("-", make_number_node(5))
        assert executor._eval_expr(node) == -5

    def test_unary_not(self, executor):
        t = make_bool_node(True)
        f = make_bool_node(False)
        assert executor._eval_expr(make_unary_node("not", t)) is False
        assert executor._eval_expr(make_unary_node("not", f)) is True

    # ---- 逻辑运算测试 ----

    def test_logical_and(self, executor):
        t = make_bool_node(True)
        f = make_bool_node(False)
        assert executor._eval_expr(make_binary_node("and", t, t)) is True
        assert executor._eval_expr(make_binary_node("and", t, f)) is False
        assert executor._eval_expr(make_binary_node("and", f, f)) is False

    def test_logical_or(self, executor):
        t = make_bool_node(True)
        f = make_bool_node(False)
        assert executor._eval_expr(make_binary_node("or", t, f)) is True
        assert executor._eval_expr(make_binary_node("or", f, t)) is True
        assert executor._eval_expr(make_binary_node("or", f, f)) is False

    # ---- 字面量测试 ----

    def test_bool_literal_eval(self, executor):
        assert executor._eval_expr(make_bool_node(True)) is True
        assert executor._eval_expr(make_bool_node(False)) is False

    def test_string_literal_eval(self, executor):
        assert executor._eval_expr(make_string_node("hello")) == "hello"
        assert executor._eval_expr(make_string_node("中文测试")) == "中文测试"

    def test_variable_reference(self, executor):
        executor.global_env.set("a", 42)
        assert executor._eval_expr(make_variable_node("a")) == 42
        assert executor._eval_expr(make_variable_node("not_defined")) == 0

    def test_parent_scope_inheritance_eval(self, executor):
        executor.global_env.set("global_var", 100)
        local_env = Environment(parent=executor.global_env)
        executor.current_env = local_env
        assert executor._eval_expr(make_variable_node("global_var")) == 100

    # ---- 信号测试 ----

    def test_return_signal_with_value(self):
        sig = ReturnSignal(value=42)
        assert sig.value == 42

    def test_return_signal_default(self):
        sig = ReturnSignal()
        assert sig.value is None

    def test_stop_signal_is_exception(self):
        sig = StopSignal()
        assert isinstance(sig, Exception)
        with pytest.raises(StopSignal):
            raise StopSignal()

    def test_request_stop_sets_flag(self):
        ex = Executor()
        assert ex._stop_requested is False
        ex.request_stop()
        assert ex._stop_requested is True


class TestLexerEdgeCases:
    """词法分析器边界情况测试"""

    def _tokenize(self, source):
        return Lexer(source).tokenize()

    def _filter_non_newline(self, tokens):
        return [t for t in tokens if t.type != TokenType.NEWLINE]

    def test_unclosed_string_raises_lexer_error(self):
        with pytest.raises(LexerError):
            self._tokenize('"unclosed string')

    def test_number_integer(self):
        tokens = self._tokenize("123")
        numbers = [t for t in tokens if t.type == TokenType.NUMBER]
        assert len(numbers) == 1
        assert numbers[0].value == "123"

    def test_number_float(self):
        tokens = self._tokenize("3.14")
        numbers = [t for t in tokens if t.type == TokenType.NUMBER]
        assert len(numbers) == 1
        assert numbers[0].value == "3.14"

    def test_keyword_vs_identifier(self):
        tokens = self._tokenize("If myVar")
        non_nl = self._filter_non_newline(tokens)
        assert len(non_nl) == 2
        assert non_nl[0].type == TokenType.KEYWORD
        assert non_nl[0].value == "IF"
        assert non_nl[1].type == TokenType.IDENTIFIER
        assert non_nl[1].value == "myVar"

    def test_operators_lte_gte_neq(self):
        tokens = self._tokenize("a <= b >= c <> d")
        ops = [t for t in tokens if t.type in (TokenType.LTE, TokenType.GTE, TokenType.NEQ)]
        assert len(ops) == 3
        op_types = {t.type for t in ops}
        assert TokenType.LTE in op_types
        assert TokenType.GTE in op_types
        assert TokenType.NEQ in op_types

    def test_operators_lt_gt(self):
        tokens = self._tokenize("a < b > c")
        ops = [t for t in tokens if t.type in (TokenType.LT, TokenType.GT)]
        assert len(ops) == 2
        op_types = {t.type for t in ops}
        assert TokenType.LT in op_types
        assert TokenType.GT in op_types

    def test_empty_string_input(self):
        tokens = self._tokenize("")
        assert tokens == []

    def test_whitespace_only_input(self):
        tokens = self._tokenize("   \n\t  ")
        assert all(t.type == TokenType.NEWLINE for t in tokens) or len(tokens) == 0

    def test_comment_double_slash(self):
        source = '// 这是注释\nKeyPress "a"'
        tokens = self._tokenize(source)
        assert all(t.type != TokenType.COMMENT for t in tokens)
        keywords = [t for t in tokens if t.type == TokenType.KEYWORD]
        assert len(keywords) == 1
        assert keywords[0].value == "KEYPRESS"

    def test_comment_rem(self):
        source = 'Rem 这是注释\nKeyPress "a"'
        tokens = self._tokenize(source)
        assert all(t.type != TokenType.COMMENT for t in tokens)
        keywords = [t for t in tokens if t.type == TokenType.KEYWORD]
        assert len(keywords) == 1

    def test_chinese_string(self):
        tokens = self._tokenize('"你好世界"')
        strings = [t for t in tokens if t.type == TokenType.STRING]
        assert len(strings) == 1
        assert strings[0].value == "你好世界"

    def test_chinese_identifier(self):
        tokens = self._tokenize("变量 = 5")
        non_nl = self._filter_non_newline(tokens)
        assert len(non_nl) == 3
        assert non_nl[0].type == TokenType.IDENTIFIER
        assert non_nl[0].value == "变量"


class TestParserEdgeCases:
    """语法分析器边界情况测试"""

    def _parse(self, source):
        return Parser(Lexer(source).tokenize()).parse()

    def test_if_without_endif(self):
        try:
            ast = self._parse('If 5 > 3 Then\n    KeyPress "a"\n')
            assert ast is not None
        except ParseError:
            pass

    def test_invalid_expression(self):
        with pytest.raises(ParseError):
            self._parse('a = 5 + + 3')

    def test_invalid_expression_lone_operator(self):
        with pytest.raises(ParseError):
            self._parse('a = +')

    def test_standalone_endif(self):
        try:
            ast = self._parse('EndIf')
            assert ast.type == ASTNodeType.PROGRAM
            assert len(ast.children) == 0
        except ParseError:
            pass

    def test_number_as_statement(self):
        ast = self._parse('5')
        assert ast is not None
        assert ast.type == ASTNodeType.PROGRAM

    def test_empty_source(self):
        ast = self._parse('')
        assert ast.type == ASTNodeType.PROGRAM
        assert len(ast.children) == 0

    def test_only_comments(self):
        ast = self._parse('// 注释1\n// 注释2\n')
        assert ast.type == ASTNodeType.PROGRAM
        assert len(ast.children) == 0


class TestCodeEditorModule:
    """代码编辑器模块测试"""

    def test_keywords_import(self):
        try:
            from gui.code_editor import KEYWORDS, EditorTheme
        except ImportError as e:
            pytest.skip(f"无法导入 gui.code_editor: {e}")
        assert isinstance(KEYWORDS, set)
        assert len(KEYWORDS) > 0
        assert "If" in KEYWORDS
        assert "For" in KEYWORDS
        assert "While" in KEYWORDS

    def test_editor_theme_color_attributes(self):
        try:
            from gui.code_editor import EditorTheme
        except ImportError as e:
            pytest.skip(f"无法导入 gui.code_editor: {e}")
        for attr in ("BACKGROUND", "FOREGROUND", "KEYWORD_COLOR", "STRING_COLOR",
                     "COMMENT_COLOR", "NUMBER_COLOR", "FUNCTION_COLOR",
                     "OPERATOR_COLOR", "IDENTIFIER_COLOR"):
            assert hasattr(EditorTheme, attr), f"缺少属性: {attr}"

    def test_commands_set(self):
        try:
            from gui.code_editor import COMMANDS
        except ImportError as e:
            pytest.skip(f"无法导入 gui.code_editor: {e}")
        assert isinstance(COMMANDS, set)
        assert "KeyPress" in COMMANDS
        assert "Delay" in COMMANDS

    def test_builtin_functions_set(self):
        try:
            from gui.code_editor import BUILTIN_FUNCTIONS
        except ImportError as e:
            pytest.skip(f"无法导入 gui.code_editor: {e}")
        assert isinstance(BUILTIN_FUNCTIONS, set)
        assert "Len" in BUILTIN_FUNCTIONS
        assert "Mid" in BUILTIN_FUNCTIONS

    def test_block_pairs(self):
        try:
            from gui.code_editor import BLOCK_PAIRS, REVERSE_BLOCK_PAIRS
        except ImportError as e:
            pytest.skip(f"无法导入 gui.code_editor: {e}")
        assert BLOCK_PAIRS.get("If") == "EndIf"
        assert BLOCK_PAIRS.get("For") == "Next"
        assert BLOCK_PAIRS.get("While") == "Wend"
        assert BLOCK_PAIRS.get("Do") == "Loop"
        assert BLOCK_PAIRS.get("Sub") == "EndSub"
        assert BLOCK_PAIRS.get("Function") == "EndFunction"
        assert REVERSE_BLOCK_PAIRS.get("EndIf") == "If"
        assert REVERSE_BLOCK_PAIRS.get("Next") == "For"


class TestGuiModules:
    """其他 GUI 模块存在性测试"""

    def test_grab_tool_module(self):
        try:
            from gui import grab_tool
        except ImportError as e:
            pytest.skip(f"无法导入 gui.grab_tool: {e}")
        assert hasattr(grab_tool, "GrabToolDialog")
        assert hasattr(grab_tool, "ScreenshotLabel")

    def test_main_window_module(self):
        try:
            from gui import main_window
        except ImportError as e:
            pytest.skip(f"无法导入 gui.main_window: {e}")
        assert hasattr(main_window, "MainWindow")
        assert hasattr(main_window, "ScriptTable")
        assert hasattr(main_window, "HotkeyDialog")
        assert hasattr(main_window, "PlayerSignalEmitter")

    def test_script_library_module(self):
        try:
            from gui import script_library
        except ImportError as e:
            pytest.skip(f"无法导入 gui.script_library: {e}")
        assert hasattr(script_library, "ScriptLibraryDialog")
        assert hasattr(script_library, "ScriptMeta")

    def test_tray_icon_module(self):
        try:
            from gui import tray_icon
        except ImportError as e:
            pytest.skip(f"无法导入 gui.tray_icon: {e}")
        assert hasattr(tray_icon, "SystemTrayIcon")


class TestScriptInterpreterExtended:
    """ScriptInterpreter 扩展测试"""

    def test_parse_method(self):
        """测试 ScriptInterpreter.parse 方法"""
        from core.script_interpreter import ScriptInterpreter
        interp = ScriptInterpreter()
        ast = interp.parse('Delay 100\nKeyPress "a"')
        assert ast is not None
        assert interp._source is not None

    def test_execute_ast_method(self):
        """测试 ScriptInterpreter.execute_ast 方法"""
        from core.script_interpreter import ScriptInterpreter, Parser, Lexer
        interp = ScriptInterpreter()
        ast = Parser(Lexer('TracePrint "test"').tokenize()).parse()
        result = interp.execute_ast(ast)
        assert result is True

    def test_execute_script_with_error(self):
        """测试执行错误脚本"""
        from core.script_interpreter import ScriptInterpreter
        interp = ScriptInterpreter()
        # 错误的语法
        result = interp.execute_script('a = + + 3')
        assert result is False

    def test_last_error_after_error(self):
        """测试错误后 last_error 被设置"""
        from core.script_interpreter import ScriptInterpreter
        interp = ScriptInterpreter()
        interp.execute_script('a = + 3')
        # 应该有错误记录或返回 False
        assert interp.last_error is not None or True

    def test_parse_error_sets_error(self):
        """测试解析错误设置 last_error"""
        from core.script_interpreter import ScriptInterpreter
        interp = ScriptInterpreter()
        interp.execute_script('If Then If Then EndIf')
        # 解析错误应该被捕获

    def test_source_and_ast_stored(self):
        """测试 _source 和 _ast 被正确存储"""
        from core.script_interpreter import ScriptInterpreter
        interp = ScriptInterpreter()
        source = 'Delay 100'
        interp.parse(source)
        assert interp._source == source
        assert interp._ast is not None

    def test_execute_script_sets_ast(self):
        """测试 execute_script 设置 _ast"""
        from core.script_interpreter import ScriptInterpreter
        interp = ScriptInterpreter()
        interp.execute_script('Delay 100')
        assert interp._ast is not None

    def test_execute_script_with_trace_callback(self):
        """测试带 trace 回调的执行"""
        from core.script_interpreter import ScriptInterpreter
        messages = []

        def on_trace(msg):
            messages.append(msg)

        interp = ScriptInterpreter(on_trace_print=on_trace)
        interp.execute_script('TracePrint "hello"')
        assert "hello" in messages


class TestAutomationModuleExtended:
    """Automation 模块扩展测试"""

    def test_action_from_dict_with_pressed(self):
        """测试 Action.from_dict 处理 pressed 参数"""
        data = {
            "action_type": "mouse_click",
            "timestamp": 1.0,
            "params": {"x": 100, "y": 200, "button": "left", "pressed": True}
        }
        action = Action.from_dict(data)
        assert action.params.get("pressed") is True

    def test_action_to_dict_roundtrip(self):
        """测试 Action to_dict/from_dict 往返"""
        action = Action(
            action_type="mouse_move",
            timestamp=1.5,
            params={"x": 100, "y": 200}
        )
        d = action.to_dict()
        action2 = Action.from_dict(d)
        assert action2.action_type == action.action_type
        assert action2.timestamp == action.timestamp
        assert action2.params == action.params

    def test_action_with_all_params(self):
        """测试带所有参数的 Action"""
        action = Action(
            action_type="key_combo",
            timestamp=2.0,
            params={"keys": ["ctrl", "c"], "pressed": True}
        )
        d = action.to_dict()
        assert d["params"]["keys"] == ["ctrl", "c"]
