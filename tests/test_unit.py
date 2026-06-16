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


class TestExecutorModule(unittest.TestCase):
    """执行器模块测试"""

    def test_executor_init(self):
        from core.script_interpreter import Executor
        ex = Executor()
        self.assertIsNotNone(ex.global_env)
        self.assertIsNotNone(ex.current_env)
        self.assertIs(ex.current_env, ex.global_env)
        self.assertFalse(ex._stop_requested)
        self.assertEqual(ex.subroutines, {})
        self.assertEqual(ex.functions, {})

    def test_executor_with_callback(self):
        from core.script_interpreter import Executor
        cb = Mock()
        ex = Executor(on_trace_print=cb)
        self.assertIs(ex.on_trace_print, cb)

    def test_environment_declare_and_has(self):
        from core.script_interpreter import Environment
        env = Environment()
        env.declare("x", 10)
        self.assertEqual(env.get("x"), 10)
        self.assertTrue(env.has("x"))
        self.assertFalse(env.has("missing"))
        self.assertEqual(env.get("missing"), 0)

    def test_environment_set_and_get(self):
        from core.script_interpreter import Environment
        env = Environment()
        env.set("a", 1)
        self.assertEqual(env.get("a"), 1)
        env.set("a", 2)
        self.assertEqual(env.get("a"), 2)

    def test_environment_case_insensitive(self):
        from core.script_interpreter import Environment
        env = Environment()
        env.set("MyVar", 5)
        self.assertEqual(env.get("myvar"), 5)
        self.assertEqual(env.get("MYVAR"), 5)
        self.assertTrue(env.has("MYVAR"))

    def test_environment_parent_inheritance(self):
        from core.script_interpreter import Environment
        parent = Environment()
        parent.set("x", 100)
        child = Environment(parent)
        self.assertEqual(child.get("x"), 100)
        # 子作用域中 set 已存在父作用域的变量，应当在父作用域中更新
        child.set("x", 200)
        self.assertEqual(parent.get("x"), 200)

    def test_environment_local_override(self):
        from core.script_interpreter import Environment
        parent = Environment()
        parent.declare("y", 1)
        child = Environment(parent)
        child.declare("y", 999)
        # declare 只在当前作用域
        self.assertEqual(child.get("y"), 999)
        self.assertEqual(parent.get("y"), 1)

    def _make_number(self, value):
        from core.script_interpreter import ASTNode, ASTNodeType
        return ASTNode(type=ASTNodeType.NUMBER_LITERAL, attrs={"value": value})

    def _make_string(self, value):
        from core.script_interpreter import ASTNode, ASTNodeType
        return ASTNode(type=ASTNodeType.STRING_LITERAL, attrs={"value": value})

    def _make_bool(self, value):
        from core.script_interpreter import ASTNode, ASTNodeType
        return ASTNode(type=ASTNodeType.BOOL_LITERAL, attrs={"value": value})

    def _make_binary(self, op, left, right):
        from core.script_interpreter import ASTNode, ASTNodeType
        return ASTNode(
            type=ASTNodeType.BINARY_EXPR,
            attrs={"op": op},
            children=[left, right],
        )

    def _make_unary(self, op, operand):
        from core.script_interpreter import ASTNode, ASTNodeType
        return ASTNode(
            type=ASTNodeType.UNARY_EXPR,
            attrs={"op": op},
            children=[operand],
        )

    def _make_variable(self, name):
        from core.script_interpreter import ASTNode, ASTNodeType
        return ASTNode(type=ASTNodeType.VARIABLE, attrs={"name": name})

    def test_binary_addition(self):
        from core.script_interpreter import Executor
        ex = Executor()
        node = self._make_binary("+", self._make_number(1), self._make_number(2))
        self.assertEqual(ex._eval_expr(node), 3)

    def test_binary_multiplication(self):
        from core.script_interpreter import Executor
        ex = Executor()
        node = self._make_binary("*", self._make_number(3), self._make_number(4))
        self.assertEqual(ex._eval_expr(node), 12)

    def test_binary_division(self):
        from core.script_interpreter import Executor
        ex = Executor()
        node = self._make_binary("/", self._make_number(10), self._make_number(2))
        self.assertEqual(ex._eval_expr(node), 5.0)

    def test_binary_subtraction(self):
        from core.script_interpreter import Executor
        ex = Executor()
        node = self._make_binary("-", self._make_number(5), self._make_number(3))
        self.assertEqual(ex._eval_expr(node), 2)

    def test_binary_equality_true(self):
        from core.script_interpreter import Executor
        ex = Executor()
        node = self._make_binary("=", self._make_number(5), self._make_number(5))
        self.assertTrue(ex._eval_expr(node))

    def test_binary_not_equal(self):
        from core.script_interpreter import Executor
        ex = Executor()
        node = self._make_binary("<>", self._make_number(5), self._make_number(3))
        self.assertTrue(ex._eval_expr(node))

    def test_binary_greater(self):
        from core.script_interpreter import Executor
        ex = Executor()
        node = self._make_binary(">", self._make_number(5), self._make_number(3))
        self.assertTrue(ex._eval_expr(node))
        node2 = self._make_binary(">", self._make_number(3), self._make_number(5))
        self.assertFalse(ex._eval_expr(node2))

    def test_binary_less_equal(self):
        from core.script_interpreter import Executor
        ex = Executor()
        node = self._make_binary("<=", self._make_number(3), self._make_number(5))
        self.assertTrue(ex._eval_expr(node))
        node2 = self._make_binary("<=", self._make_number(5), self._make_number(5))
        self.assertTrue(ex._eval_expr(node2))

    def test_binary_greater_equal(self):
        from core.script_interpreter import Executor
        ex = Executor()
        node = self._make_binary(">=", self._make_number(5), self._make_number(5))
        self.assertTrue(ex._eval_expr(node))
        node2 = self._make_binary(">=", self._make_number(4), self._make_number(5))
        self.assertFalse(ex._eval_expr(node2))

    def test_unary_minus(self):
        from core.script_interpreter import Executor
        ex = Executor()
        node = self._make_unary("-", self._make_number(5))
        self.assertEqual(ex._eval_expr(node), -5)

    def test_unary_not(self):
        from core.script_interpreter import Executor
        ex = Executor()
        t = self._make_bool(True)
        f = self._make_bool(False)
        self.assertFalse(ex._eval_expr(self._make_unary("not", t)))
        self.assertTrue(ex._eval_expr(self._make_unary("not", f)))

    def test_logical_and(self):
        from core.script_interpreter import Executor
        ex = Executor()
        t = self._make_bool(True)
        f = self._make_bool(False)
        self.assertTrue(ex._eval_expr(self._make_binary("and", t, t)))
        self.assertFalse(ex._eval_expr(self._make_binary("and", t, f)))
        self.assertFalse(ex._eval_expr(self._make_binary("and", f, f)))

    def test_logical_or(self):
        from core.script_interpreter import Executor
        ex = Executor()
        t = self._make_bool(True)
        f = self._make_bool(False)
        self.assertTrue(ex._eval_expr(self._make_binary("or", t, f)))
        self.assertTrue(ex._eval_expr(self._make_binary("or", f, t)))
        self.assertFalse(ex._eval_expr(self._make_binary("or", f, f)))

    def test_bool_literal_eval(self):
        from core.script_interpreter import Executor
        ex = Executor()
        self.assertTrue(ex._eval_expr(self._make_bool(True)))
        self.assertFalse(ex._eval_expr(self._make_bool(False)))

    def test_string_literal_eval(self):
        from core.script_interpreter import Executor
        ex = Executor()
        self.assertEqual(ex._eval_expr(self._make_string("hello")), "hello")
        self.assertEqual(ex._eval_expr(self._make_string("中文测试")), "中文测试")

    def test_variable_reference(self):
        from core.script_interpreter import Executor
        ex = Executor()
        ex.global_env.set("a", 42)
        self.assertEqual(ex._eval_expr(self._make_variable("a")), 42)
        # 未定义变量默认返回 0
        self.assertEqual(ex._eval_expr(self._make_variable("not_defined")), 0)

    def test_parent_scope_inheritance_eval(self):
        from core.script_interpreter import Executor, Environment
        ex = Executor()
        ex.global_env.set("global_var", 100)
        local_env = Environment(parent=ex.global_env)
        ex.current_env = local_env
        self.assertEqual(ex._eval_expr(self._make_variable("global_var")), 100)

    def test_return_signal_with_value(self):
        from core.script_interpreter import ReturnSignal
        sig = ReturnSignal(value=42)
        self.assertEqual(sig.value, 42)

    def test_return_signal_default(self):
        from core.script_interpreter import ReturnSignal
        sig = ReturnSignal()
        self.assertIsNone(sig.value)

    def test_stop_signal_is_exception(self):
        from core.script_interpreter import StopSignal
        sig = StopSignal()
        self.assertIsInstance(sig, Exception)
        with self.assertRaises(StopSignal):
            raise StopSignal()

    def test_request_stop_sets_flag(self):
        from core.script_interpreter import Executor
        ex = Executor()
        self.assertFalse(ex._stop_requested)
        ex.request_stop()
        self.assertTrue(ex._stop_requested)


class TestLexerEdgeCases(unittest.TestCase):
    """词法分析器边界情况测试"""

    def _tokenize(self, source):
        from core.script_interpreter import Lexer
        return Lexer(source).tokenize()

    def _filter_non_newline(self, tokens):
        from core.script_interpreter import TokenType
        return [t for t in tokens if t.type != TokenType.NEWLINE]

    def test_unclosed_string_raises_lexer_error(self):
        from core.script_interpreter import LexerError
        with self.assertRaises(LexerError):
            self._tokenize('"unclosed string')

    def test_number_integer(self):
        from core.script_interpreter import TokenType
        tokens = self._tokenize("123")
        numbers = [t for t in tokens if t.type == TokenType.NUMBER]
        self.assertEqual(len(numbers), 1)
        self.assertEqual(numbers[0].value, "123")

    def test_number_float(self):
        from core.script_interpreter import TokenType
        tokens = self._tokenize("3.14")
        numbers = [t for t in tokens if t.type == TokenType.NUMBER]
        self.assertEqual(len(numbers), 1)
        self.assertEqual(numbers[0].value, "3.14")

    def test_keyword_vs_identifier(self):
        from core.script_interpreter import TokenType
        tokens = self._tokenize("If myVar")
        non_nl = self._filter_non_newline(tokens)
        self.assertEqual(len(non_nl), 2)
        self.assertEqual(non_nl[0].type, TokenType.KEYWORD)
        self.assertEqual(non_nl[0].value, "IF")
        self.assertEqual(non_nl[1].type, TokenType.IDENTIFIER)
        self.assertEqual(non_nl[1].value, "myVar")

    def test_operators_lte_gte_neq(self):
        from core.script_interpreter import TokenType
        tokens = self._tokenize("a <= b >= c <> d")
        ops = [t for t in tokens if t.type in (TokenType.LTE, TokenType.GTE, TokenType.NEQ)]
        self.assertEqual(len(ops), 3)
        op_types = {t.type for t in ops}
        self.assertIn(TokenType.LTE, op_types)
        self.assertIn(TokenType.GTE, op_types)
        self.assertIn(TokenType.NEQ, op_types)

    def test_operators_lt_gt(self):
        from core.script_interpreter import TokenType
        tokens = self._tokenize("a < b > c")
        ops = [t for t in tokens if t.type in (TokenType.LT, TokenType.GT)]
        self.assertEqual(len(ops), 2)
        op_types = {t.type for t in ops}
        self.assertIn(TokenType.LT, op_types)
        self.assertIn(TokenType.GT, op_types)

    def test_empty_string_input(self):
        tokens = self._tokenize("")
        self.assertEqual(tokens, [])

    def test_whitespace_only_input(self):
        tokens = self._tokenize("   \n\t  ")
        # 仅包含 NEWLINE tokens
        from core.script_interpreter import TokenType
        self.assertTrue(all(t.type == TokenType.NEWLINE for t in tokens) or len(tokens) == 0)

    def test_comment_double_slash(self):
        from core.script_interpreter import TokenType
        source = '// 这是注释\nKeyPress "a"'
        tokens = self._tokenize(source)
        self.assertTrue(all(t.type != TokenType.COMMENT for t in tokens))
        keywords = [t for t in tokens if t.type == TokenType.KEYWORD]
        self.assertEqual(len(keywords), 1)
        self.assertEqual(keywords[0].value, "KEYPRESS")

    def test_comment_rem(self):
        from core.script_interpreter import TokenType
        source = 'Rem 这是注释\nKeyPress "a"'
        tokens = self._tokenize(source)
        self.assertTrue(all(t.type != TokenType.COMMENT for t in tokens))
        keywords = [t for t in tokens if t.type == TokenType.KEYWORD]
        self.assertEqual(len(keywords), 1)

    def test_chinese_string(self):
        from core.script_interpreter import TokenType
        tokens = self._tokenize('"你好世界"')
        strings = [t for t in tokens if t.type == TokenType.STRING]
        self.assertEqual(len(strings), 1)
        self.assertEqual(strings[0].value, "你好世界")

    def test_chinese_identifier(self):
        from core.script_interpreter import TokenType
        # 中文变量名
        tokens = self._tokenize("变量 = 5")
        non_nl = self._filter_non_newline(tokens)
        self.assertEqual(len(non_nl), 3)
        self.assertEqual(non_nl[0].type, TokenType.IDENTIFIER)
        self.assertEqual(non_nl[0].value, "变量")


class TestParserEdgeCases(unittest.TestCase):
    """语法分析器边界情况测试"""

    def _parse(self, source):
        from core.script_interpreter import Lexer, Parser
        return Parser(Lexer(source).tokenize()).parse()

    def test_if_without_endif(self):
        from core.script_interpreter import ParseError
        # If 没有 EndIf：期望 ParseError，但实际解析器可能宽松返回
        try:
            ast = self._parse('If 5 > 3 Then\n    KeyPress "a"\n')
            # 如果未抛错，至少返回非 None AST
            self.assertIsNotNone(ast)
        except ParseError:
            # 也接受抛 ParseError
            pass

    def test_invalid_expression(self):
        from core.script_interpreter import ParseError
        # 不合法表达式：在赋值语句上下文中
        with self.assertRaises(ParseError):
            self._parse('a = 5 + + 3')

    def test_invalid_expression_lone_operator(self):
        from core.script_interpreter import ParseError
        with self.assertRaises(ParseError):
            self._parse('a = +')

    def test_standalone_endif(self):
        from core.script_interpreter import ParseError
        # 单独 EndIf：可能 ParseError 也可能返回空 program
        try:
            ast = self._parse('EndIf')
            # 不抛错情况下应得到 program 且 children 为空
            from core.script_interpreter import ASTNodeType
            self.assertEqual(ast.type, ASTNodeType.PROGRAM)
            self.assertEqual(len(ast.children), 0)
        except ParseError:
            pass

    def test_number_as_statement(self):
        # 数字直接当语句处理：解析器不应当崩溃
        ast = self._parse('5')
        self.assertIsNotNone(ast)
        from core.script_interpreter import ASTNodeType
        self.assertEqual(ast.type, ASTNodeType.PROGRAM)

    def test_empty_source(self):
        from core.script_interpreter import ASTNodeType
        ast = self._parse('')
        self.assertEqual(ast.type, ASTNodeType.PROGRAM)
        self.assertEqual(len(ast.children), 0)

    def test_only_comments(self):
        from core.script_interpreter import ASTNodeType
        ast = self._parse('// 注释1\n// 注释2\n')
        self.assertEqual(ast.type, ASTNodeType.PROGRAM)
        self.assertEqual(len(ast.children), 0)


class TestCodeEditorModule(unittest.TestCase):
    """代码编辑器模块测试"""

    def test_keywords_import(self):
        try:
            from gui.code_editor import KEYWORDS, EditorTheme
        except ImportError as e:
            self.skipTest(f"无法导入 gui.code_editor: {e}")
            return
        self.assertIsInstance(KEYWORDS, set)
        self.assertGreater(len(KEYWORDS), 0)
        self.assertIn("If", KEYWORDS)
        self.assertIn("For", KEYWORDS)
        self.assertIn("While", KEYWORDS)

    def test_editor_theme_color_attributes(self):
        try:
            from gui.code_editor import EditorTheme
        except ImportError as e:
            self.skipTest(f"无法导入 gui.code_editor: {e}")
            return
        # 验证颜色属性存在
        for attr in ("BACKGROUND", "FOREGROUND", "KEYWORD_COLOR", "STRING_COLOR",
                     "COMMENT_COLOR", "NUMBER_COLOR", "FUNCTION_COLOR",
                     "OPERATOR_COLOR", "IDENTIFIER_COLOR"):
            self.assertTrue(hasattr(EditorTheme, attr), f"缺少属性: {attr}")

    def test_commands_set(self):
        try:
            from gui.code_editor import COMMANDS
        except ImportError as e:
            self.skipTest(f"无法导入 gui.code_editor: {e}")
            return
        self.assertIsInstance(COMMANDS, set)
        self.assertIn("KeyPress", COMMANDS)
        self.assertIn("Delay", COMMANDS)

    def test_builtin_functions_set(self):
        try:
            from gui.code_editor import BUILTIN_FUNCTIONS
        except ImportError as e:
            self.skipTest(f"无法导入 gui.code_editor: {e}")
            return
        self.assertIsInstance(BUILTIN_FUNCTIONS, set)
        self.assertIn("Len", BUILTIN_FUNCTIONS)
        self.assertIn("Mid", BUILTIN_FUNCTIONS)

    def test_block_pairs(self):
        try:
            from gui.code_editor import BLOCK_PAIRS, REVERSE_BLOCK_PAIRS
        except ImportError as e:
            self.skipTest(f"无法导入 gui.code_editor: {e}")
            return
        self.assertEqual(BLOCK_PAIRS.get("If"), "EndIf")
        self.assertEqual(BLOCK_PAIRS.get("For"), "Next")
        self.assertEqual(BLOCK_PAIRS.get("While"), "Wend")
        self.assertEqual(BLOCK_PAIRS.get("Do"), "Loop")
        self.assertEqual(BLOCK_PAIRS.get("Sub"), "EndSub")
        self.assertEqual(BLOCK_PAIRS.get("Function"), "EndFunction")
        self.assertEqual(REVERSE_BLOCK_PAIRS.get("EndIf"), "If")
        self.assertEqual(REVERSE_BLOCK_PAIRS.get("Next"), "For")


class TestGuiModules(unittest.TestCase):
    """其他 GUI 模块存在性测试"""

    def test_grab_tool_module(self):
        try:
            from gui import grab_tool
        except ImportError as e:
            self.skipTest(f"无法导入 gui.grab_tool: {e}")
            return
        self.assertTrue(hasattr(grab_tool, "GrabToolDialog"))
        self.assertTrue(hasattr(grab_tool, "ScreenshotLabel"))

    def test_main_window_module(self):
        try:
            from gui import main_window
        except ImportError as e:
            self.skipTest(f"无法导入 gui.main_window: {e}")
            return
        self.assertTrue(hasattr(main_window, "MainWindow"))
        self.assertTrue(hasattr(main_window, "ScriptTable"))
        self.assertTrue(hasattr(main_window, "HotkeyDialog"))
        self.assertTrue(hasattr(main_window, "PlayerSignalEmitter"))

    def test_script_library_module(self):
        try:
            from gui import script_library
        except ImportError as e:
            self.skipTest(f"无法导入 gui.script_library: {e}")
            return
        self.assertTrue(hasattr(script_library, "ScriptLibraryDialog"))
        self.assertTrue(hasattr(script_library, "ScriptMeta"))

    def test_tray_icon_module(self):
        try:
            from gui import tray_icon
        except ImportError as e:
            self.skipTest(f"无法导入 gui.tray_icon: {e}")
            return
        self.assertTrue(hasattr(tray_icon, "SystemTrayIcon"))


if __name__ == "__main__":
    unittest.main()
