"""
单元测试文件
覆盖核心模块的功能测试
"""
import unittest
import time
import threading
import sys
from unittest.mock import Mock, patch, MagicMock


class TestAutomationModule(unittest.TestCase):
    """自动化模块测试"""

    def test_action_to_dict(self):
        from core.automation import Action
        action = Action(
            action_type="mouse_click",
            timestamp=1.0,
            params={"x": 100, "y": 200, "button": "left"}
        )
        result = action.to_dict()
        self.assertEqual(result["action_type"], "mouse_click")
        self.assertEqual(result["timestamp"], 1.0)
        self.assertEqual(result["params"], {"x": 100, "y": 200, "button": "left"})

    def test_action_from_dict(self):
        from core.automation import Action
        data = {
            "action_type": "key_press",
            "timestamp": 2.5,
            "params": {"key": "a"}
        }
        action = Action.from_dict(data)
        self.assertEqual(action.action_type, "key_press")
        self.assertEqual(action.timestamp, 2.5)
        self.assertEqual(action.params, {"key": "a"})

    @patch('core.automation.PYNPUT_AVAILABLE', False)
    def test_recorder_no_pynput(self):
        from core.automation import ScriptRecorder
        recorder = ScriptRecorder()
        recorder.start_recording()
        self.assertFalse(recorder.is_recording)

    @patch('core.automation.PYAUTOGUI_AVAILABLE', False)
    def test_player_no_pyautogui(self):
        from core.automation import ScriptPlayer, Action
        player = ScriptPlayer()
        actions = [Action("mouse_click", 0.0, {"x": 100, "y": 200, "button": "left", "pressed": True})]
        player.play(actions)
        player.stop()


class TestScriptInterpreterModule(unittest.TestCase):
    """脚本解释器模块测试"""

    def test_lexer_basic(self):
        from core.script_interpreter import Lexer, TokenType
        source = 'LeftClick 100, 200\nDelay 500\nKeyPress "a"'
        lexer = Lexer(source)
        tokens = lexer.tokenize()
        token_types = [t.type for t in tokens]
        self.assertIn(TokenType.KEYWORD, token_types)
        self.assertIn(TokenType.NUMBER, token_types)
        self.assertIn(TokenType.STRING, token_types)
        self.assertIn(TokenType.NEWLINE, token_types)

    def test_lexer_comments(self):
        from core.script_interpreter import Lexer, TokenType
        source = '// 这是注释\nLeftClick 100, 200\nRem 另一个注释'
        lexer = Lexer(source)
        tokens = lexer.tokenize()
        # 注释应该被跳过
        self.assertTrue(all(t.type != TokenType.COMMENT for t in tokens))

    def test_parser_basic_commands(self):
        from core.script_interpreter import Lexer, Parser, ASTNodeType
        source = 'LeftClick 100, 200\nDelay 500'
        lexer = Lexer(source)
        tokens = lexer.tokenize()
        parser = Parser(tokens)
        ast = parser.parse()
        self.assertEqual(ast.type, ASTNodeType.PROGRAM)
        self.assertEqual(len(ast.children), 2)

    def test_parser_if_statement(self):
        from core.script_interpreter import Lexer, Parser, ASTNodeType
        source = 'If 5 > 3 Then\n    KeyPress "a"\nEndIf'
        lexer = Lexer(source)
        tokens = lexer.tokenize()
        parser = Parser(tokens)
        ast = parser.parse()
        self.assertEqual(len(ast.children), 1)
        self.assertEqual(ast.children[0].type, ASTNodeType.IF)

    def test_parser_for_loop(self):
        from core.script_interpreter import Lexer, Parser, ASTNodeType
        source = 'For i = 1 To 3\n    Delay 100\nNext'
        lexer = Lexer(source)
        tokens = lexer.tokenize()
        parser = Parser(tokens)
        ast = parser.parse()
        self.assertEqual(len(ast.children), 1)
        self.assertEqual(ast.children[0].type, ASTNodeType.FOR)

    def test_parser_expression(self):
        from core.script_interpreter import Lexer, Parser, ASTNodeType
        source = 'a = 1 + 2 * 3'
        lexer = Lexer(source)
        tokens = lexer.tokenize()
        parser = Parser(tokens)
        ast = parser.parse()
        self.assertEqual(len(ast.children), 1)
        self.assertEqual(ast.children[0].type, ASTNodeType.ASSIGN)

    def test_environment_variable(self):
        from core.script_interpreter import Environment
        env = Environment()
        env.set("test_var", 42)
        self.assertEqual(env.get("test_var"), 42)
        self.assertEqual(env.get("nonexistent"), 0)

    def test_environment_scope(self):
        from core.script_interpreter import Environment
        parent = Environment()
        parent.set("global_var", 100)
        child = Environment(parent)
        child.set("local_var", 200)
        self.assertEqual(child.get("global_var"), 100)
        self.assertEqual(child.get("local_var"), 200)


class TestHotkeyModule(unittest.TestCase):
    """热键模块测试"""

    @patch('core.hotkey.KEYBOARD_AVAILABLE', False)
    def test_hotkey_no_keyboard_module(self):
        from core.hotkey import GlobalHotkeyManager
        manager = GlobalHotkeyManager()
        manager.register_hotkey('f7', lambda: None)
        manager.start_listening()
        self.assertFalse(manager.is_listening())

    def test_hotkey_manager_singleton(self):
        from core.hotkey import get_hotkey_manager, GlobalHotkeyManager
        m1 = get_hotkey_manager()
        m2 = get_hotkey_manager()
        self.assertIs(m1, m2)


class TestThreadManagerModule(unittest.TestCase):
    """线程管理器模块测试"""

    def test_script_thread_start_stop(self):
        from core.thread_manager import ScriptThread

        def target_func():
            time.sleep(0.1)

        thread = ScriptThread(1, "test", target_func)
        result = thread.start()
        self.assertTrue(result)
        self.assertTrue(thread.is_alive())
        thread.stop()
        thread.join(timeout=1)
        self.assertFalse(thread.is_alive())

    def test_script_thread_duplicate_start(self):
        from core.thread_manager import ScriptThread

        def target_func():
            time.sleep(0.1)

        thread = ScriptThread(1, "test", target_func)
        thread.start()
        result = thread.start()
        self.assertFalse(result)
        thread.stop()
        thread.join(timeout=1)

    def test_thread_manager_singleton(self):
        from core.thread_manager import get_thread_manager, ThreadManager
        m1 = get_thread_manager()
        m2 = get_thread_manager()
        self.assertIs(m1, m2)

    def test_thread_manager_start_stop(self):
        from core.thread_manager import get_thread_manager

        def target_func():
            time.sleep(0.1)

        manager = get_thread_manager()
        tid = manager.start_thread("test", target_func)
        self.assertGreater(tid, 0)
        self.assertTrue(manager.is_thread_running(tid))
        time.sleep(0.2)
        manager.cleanup_finished()

    def test_shared_variable(self):
        from core.thread_manager import get_shared_vars
        sv = get_shared_vars()
        sv.set("test", 42)
        self.assertEqual(sv.get("test"), 42)
        self.assertEqual(sv.get("nonexistent", "default"), "default")
        sv.delete("test")
        self.assertIsNone(sv.get("test"))
        sv.clear()
        self.assertEqual(len(sv.list_vars()), 0)


class TestWindowManagerModule(unittest.TestCase):
    """窗口管理器模块测试"""

    def test_window_manager_basic(self):
        from core.window_manager import WindowManager
        wm = WindowManager()
        if sys.platform == "win32":
            foreground = wm.get_foreground_window()
            self.assertIsInstance(foreground, int)
            title = wm.get_window_title(foreground)
            self.assertIsInstance(title, str)
        else:
            result = wm.find_window("test")
            self.assertEqual(result, 0)

    def test_find_windows_by_title(self):
        from core.window_manager import WindowManager
        wm = WindowManager()
        if sys.platform == "win32":
            windows = wm.list_all_windows()
            self.assertIsInstance(windows, list)
        else:
            result = wm.find_windows_by_title("test")
            self.assertEqual(result, [])


class TestImageFinderModule(unittest.TestCase):
    """图像查找器模块测试"""

    @patch('core.image_finder.PYAUTOGUI_AVAILABLE', False)
    def test_find_image_no_pyautogui(self):
        from core.image_finder import ImageFinder
        finder = ImageFinder()
        result = finder.find_image("test.png")
        self.assertFalse(result.found)

    @patch('core.image_finder.PIL_AVAILABLE', False)
    def test_find_color_no_pil(self):
        from core.image_finder import ImageFinder
        finder = ImageFinder()
        result = finder.find_color((255, 0, 0))
        self.assertFalse(result.found)

    def test_get_pixel_color_no_pyautogui(self):
        from core.image_finder import ImageFinder
        finder = ImageFinder()
        with patch('core.image_finder.PYAUTOGUI_AVAILABLE', False):
            result = finder.get_pixel_color(100, 100)
            self.assertEqual(result, (0, 0, 0))

    def test_image_finder_singleton(self):
        from core.image_finder import get_image_finder, ImageFinder
        f1 = get_image_finder()
        f2 = get_image_finder()
        self.assertIs(f1, f2)


class TestTestSuiteModule(unittest.TestCase):
    """测试套件模块测试"""

    def test_test_case_creation(self):
        from core.test_suite import TestCase, TestStatus, TestResult, TestReport
        test = TestCase(
            name="test1",
            script_code="Delay 100",
            expected_actions=["delay"],
            timeout=5.0
        )
        self.assertEqual(test.name, "test1")
        self.assertEqual(test.expected_actions, ["delay"])

    def test_test_result_creation(self):
        from core.test_suite import TestResult, TestStatus
        result = TestResult(
            name="test1",
            status=TestStatus.PASSED,
            duration=1.0,
            message="OK"
        )
        self.assertEqual(result.status, TestStatus.PASSED)

    def test_test_report_summary(self):
        from core.test_suite import TestReport, TestResult, TestStatus
        results = [
            TestResult(name="t1", status=TestStatus.PASSED, duration=0.5),
            TestResult(name="t2", status=TestStatus.FAILED, duration=0.3),
        ]
        report = TestReport(total=2, passed=1, failed=1, skipped=0, duration=0.8, results=results)
        summary = report.summary()
        self.assertIn("测试报告摘要", summary)
        self.assertIn("t1", summary)
        self.assertIn("t2", summary)

    def test_extract_actions_from_code(self):
        from core.test_suite import ScriptTestSuite
        code = """
// 注释
LeftClick 100, 200
Delay 100
KeyPress "a"
"""
        actions = ScriptTestSuite._extract_actions_from_code(code)
        self.assertEqual(actions, ["mouse_click", "delay", "key_press"])

    def test_script_test_suite_basic(self):
        from core.test_suite import ScriptTestSuite, TestCase
        suite = ScriptTestSuite()
        suite.add_test(TestCase(
            name="test",
            script_code="Delay 100",
            expected_actions=["delay"]
        ))
        self.assertEqual(len(suite.list_tests()), 1)
        suite.remove_test("test")
        self.assertEqual(len(suite.list_tests()), 0)

    def test_empty_test_suite(self):
        from core.test_suite import ScriptTestSuite
        suite = ScriptTestSuite()
        report = suite.run_all_tests()
        self.assertEqual(report.total, 0)


if __name__ == "__main__":
    unittest.main()
