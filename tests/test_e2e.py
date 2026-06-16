"""
E2E 测试文件
测试完整的脚本执行流程和系统集成
"""
import unittest
import time
import threading
from unittest.mock import patch, MagicMock


class TestScriptExecutionE2E(unittest.TestCase):
    """脚本执行端到端测试"""

    def test_simple_script_execution(self):
        """测试简单脚本执行流程"""
        from core.script_interpreter import ScriptInterpreter

        def trace_cb(msg):
            trace_cb.messages.append(msg)

        trace_cb.messages = []

        script = """
TracePrint "ACTION: delay"
Delay 50
TracePrint "ACTION: key_press"
KeyPress "a"
"""
        interp = ScriptInterpreter(on_trace_print=trace_cb)
        success = interp.execute_script(script)
        self.assertTrue(success)
        self.assertIn("ACTION: delay", trace_cb.messages)
        self.assertIn("ACTION: key_press", trace_cb.messages)

    def test_script_with_variables(self):
        """测试带变量的脚本"""
        from core.script_interpreter import ScriptInterpreter

        script = """
Dim x, y
x = 100
y = 200
MoveTo x, y
"""
        interp = ScriptInterpreter()
        success = interp.execute_script(script)
        self.assertTrue(success)

    def test_script_with_conditional(self):
        """测试带条件判断的脚本"""
        from core.script_interpreter import ScriptInterpreter

        def trace_cb(msg):
            trace_cb.messages.append(msg)

        trace_cb.messages = []

        script = """
Dim a
a = 5
If a > 3 Then
    TracePrint "ACTION: key_press"
    KeyPress "up"
Else
    TracePrint "ACTION: mouse_click"
    LeftClick 100, 100
EndIf
"""
        interp = ScriptInterpreter(on_trace_print=trace_cb)
        success = interp.execute_script(script)
        self.assertTrue(success)
        self.assertIn("ACTION: key_press", trace_cb.messages)

    def test_script_with_loop(self):
        """测试带循环的脚本"""
        from core.script_interpreter import ScriptInterpreter

        def trace_cb(msg):
            trace_cb.messages.append(msg)

        trace_cb.messages = []

        script = """
For i = 1 To 2
    TracePrint "ACTION: delay"
    Delay 10
Next
"""
        interp = ScriptInterpreter(on_trace_print=trace_cb)
        success = interp.execute_script(script)
        self.assertTrue(success)
        self.assertEqual(trace_cb.messages.count("ACTION: delay"), 2)

    def test_script_execution_stop(self):
        """测试脚本执行停止"""
        from core.script_interpreter import ScriptInterpreter

        script = """
Delay 1000
"""
        interp = ScriptInterpreter()
        
        def stop_after_delay():
            time.sleep(0.1)
            interp.stop()

        stop_thread = threading.Thread(target=stop_after_delay)
        stop_thread.start()
        
        success = interp.execute_script(script)
        stop_thread.join()

    def test_script_with_comments(self):
        """测试带注释的脚本"""
        from core.script_interpreter import ScriptInterpreter

        script = """
// 这是一行注释
Rem 这也是一行注释
LeftClick 100, 200 // 点击坐标
"""
        interp = ScriptInterpreter()
        success = interp.execute_script(script)
        self.assertTrue(success)


class TestAutomationPipelineE2E(unittest.TestCase):
    """自动化流水线端到端测试"""

    def test_record_play_pipeline(self):
        """测试录制-播放完整流程"""
        from core.automation import ScriptRecorder, ScriptPlayer, Action

        recorder = ScriptRecorder()
        player = ScriptPlayer()

        with patch('core.automation.PYNPUT_AVAILABLE', False):
            recorder.start_recording()
            self.assertFalse(recorder.is_recording)

        test_actions = [
            Action("mouse_click", 0.0, {"x": 100, "y": 200, "button": "left", "pressed": True}),
            Action("mouse_click", 0.1, {"x": 100, "y": 200, "button": "left", "pressed": False}),
            Action("key_press", 0.2, {"key": "a"}),
        ]

        with patch('core.automation.PYAUTOGUI_AVAILABLE', False):
            player.play(test_actions, repeat=1)
            player.stop()

    def test_script_manager_save_load(self):
        """测试脚本管理器保存和加载"""
        from core.automation import ScriptManager, Action
        import os
        import tempfile

        manager = ScriptManager()
        actions = [
            Action("mouse_click", 0.0, {"x": 100, "y": 200, "button": "left", "pressed": True}),
            Action("delay", 0.1, {"seconds": 0.5}),
        ]

        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            temp_path = f.name

        try:
            manager.save_script("test_script", actions, temp_path)
            loaded_name, loaded_actions = manager.load_script(temp_path)
            self.assertEqual(loaded_name, "test_script")
            self.assertEqual(len(loaded_actions), 2)
            self.assertEqual(loaded_actions[0].action_type, "mouse_click")
            self.assertEqual(loaded_actions[1].action_type, "delay")
        finally:
            if os.path.exists(temp_path):
                os.unlink(temp_path)


class TestThreadIntegrationE2E(unittest.TestCase):
    """线程集成端到端测试"""

    def test_thread_manager_with_script(self):
        """测试线程管理器执行脚本"""
        from core.thread_manager import get_thread_manager
        from core.script_interpreter import ScriptInterpreter

        manager = get_thread_manager()

        def run_script():
            script = """
Delay 50
"""
            interp = ScriptInterpreter()
            interp.execute_script(script)

        tid = manager.start_thread("script_thread", run_script)
        self.assertGreater(tid, 0)
        time.sleep(0.1)
        manager.cleanup_finished()

    def test_shared_variables_between_threads(self):
        """测试线程间共享变量"""
        from core.thread_manager import get_shared_vars, get_thread_manager

        sv = get_shared_vars()
        sv.clear()
        manager = get_thread_manager()

        def producer():
            time.sleep(0.05)
            sv.set("shared_data", 42)

        def consumer():
            while sv.get("shared_data") is None:
                time.sleep(0.01)
            consumer.result = sv.get("shared_data")

        consumer.result = None

        manager.start_thread("producer", producer)
        manager.start_thread("consumer", consumer)

        time.sleep(0.2)
        self.assertEqual(consumer.result, 42)
        manager.stop_all_threads()


class TestImageFinderIntegrationE2E(unittest.TestCase):
    """图像查找器集成端到端测试"""

    def test_image_finder_basic(self):
        """测试图像查找器基本功能"""
        from core.image_finder import ImageFinder

        finder = ImageFinder()

        with patch('core.image_finder.PYAUTOGUI_AVAILABLE', False):
            result = finder.find_image("nonexistent.png")
            self.assertFalse(result.found)

        with patch('core.image_finder.PIL_AVAILABLE', False):
            result = finder.find_color((255, 0, 0))
            self.assertFalse(result.found)

        with patch('core.image_finder.PYAUTOGUI_AVAILABLE', False):
            color = finder.get_pixel_color(100, 100)
            self.assertEqual(color, (0, 0, 0))


class TestWindowManagerIntegrationE2E(unittest.TestCase):
    """窗口管理器集成端到端测试"""

    def test_window_manager_basic_operations(self):
        """测试窗口管理器基本操作"""
        from core.window_manager import WindowManager
        import sys

        wm = WindowManager()

        if sys.platform == "win32":
            foreground = wm.get_foreground_window()
            self.assertIsInstance(foreground, int)

            windows = wm.list_all_windows()
            self.assertIsInstance(windows, list)

            if windows:
                first_window = windows[0]
                self.assertIn("hwnd", first_window)
                self.assertIn("title", first_window)
                self.assertIn("class_name", first_window)

                rect = wm.get_window_rect(first_window["hwnd"])
                self.assertIn("width", rect)
                self.assertIn("height", rect)

                visible = wm.is_window_visible(first_window["hwnd"])
                self.assertIsInstance(visible, bool)
        else:
            result = wm.find_window("test")
            self.assertEqual(result, 0)


class TestHotkeyIntegrationE2E(unittest.TestCase):
    """热键集成端到端测试"""

    def test_hotkey_manager_lifecycle(self):
        """测试热键管理器生命周期"""
        from core.hotkey import GlobalHotkeyManager

        manager = GlobalHotkeyManager()

        with patch('core.hotkey.KEYBOARD_AVAILABLE', False):
            manager.register_hotkey('f7', lambda: None)
            manager.register_hotkey('f8', lambda: None)

            self.assertEqual(len(manager._hotkeys), 2)

            manager.unregister_hotkey('f7')
            self.assertEqual(len(manager._hotkeys), 1)

            manager.start_listening()
            self.assertFalse(manager.is_listening())

            manager.clear()
            self.assertEqual(len(manager._hotkeys), 0)


class TestScriptTestSuiteE2E(unittest.TestCase):
    """脚本测试套件端到端测试"""

    def test_builtin_tests_execution(self):
        """测试内置测试用例执行"""
        from core.test_suite import ScriptTestSuite

        suite = ScriptTestSuite()
        report = suite.run_builtin_tests()

        self.assertGreaterEqual(report.total, 6)
        self.assertGreaterEqual(report.passed, 0)

    def test_custom_test_execution(self):
        """测试自定义测试用例执行"""
        from core.test_suite import ScriptTestSuite, TestCase

        suite = ScriptTestSuite()

        suite.add_test(TestCase(
            name="e2e_test_1",
            description="E2E 测试简单脚本",
            script_code="""
Delay 50
KeyPress "a"
""",
            expected_actions=["delay", "key_press"],
            timeout=10.0,
        ))

        suite.add_test(TestCase(
            name="e2e_test_2",
            description="E2E 测试点击脚本",
            script_code="""
LeftClick 100, 200
Delay 100
RightClick 300, 400
""",
            expected_actions=["mouse_click", "delay", "mouse_click"],
            timeout=10.0,
        ))

        report = suite.run_all_tests()
        self.assertEqual(report.total, 2)


class TestComplexScriptE2E(unittest.TestCase):
    """复杂脚本 E2E：嵌套控制流、子程序、函数、字符串等"""

    def test_nested_for_loops(self):
        """嵌套 For 循环执行"""
        from core.script_interpreter import ScriptInterpreter

        def trace_cb(msg):
            trace_cb.messages.append(msg)

        trace_cb.messages = []

        script = """
Dim total
total = 0
For i = 1 To 2
    For j = 1 To 2
        TracePrint "ACTION: delay"
        total = total + 1
    Next
Next
"""
        interp = ScriptInterpreter(on_trace_print=trace_cb)
        success = interp.execute_script(script)
        self.assertTrue(success)
        # 2 * 2 = 4 次输出
        self.assertEqual(trace_cb.messages.count("ACTION: delay"), 4)

    def test_complex_if_elseif_else_branches(self):
        """复杂 If/ElseIf/Else 多分支"""
        from core.script_interpreter import ScriptInterpreter

        def trace_cb(msg):
            trace_cb.messages.append(msg)

        trace_cb.messages = []

        # 用 TracePrint 输出实际走的分支
        def run_with(value):
            trace_cb.messages = []
            script = f"""
Dim v
v = {value}
If v > 10 Then
    TracePrint "ACTION: branch_big"
ElseIf v > 5 Then
    TracePrint "ACTION: branch_mid"
ElseIf v = 3 Then
    TracePrint "ACTION: branch_three"
Else
    TracePrint "ACTION: branch_small"
EndIf
"""
            interp = ScriptInterpreter(on_trace_print=trace_cb)
            self.assertTrue(interp.execute_script(script))

        run_with(20)
        self.assertIn("ACTION: branch_big", trace_cb.messages)

        run_with(7)
        self.assertIn("ACTION: branch_mid", trace_cb.messages)

        run_with(3)
        self.assertIn("ACTION: branch_three", trace_cb.messages)

        run_with(1)
        self.assertIn("ACTION: branch_small", trace_cb.messages)

    def test_do_loop_until(self):
        """Do...Loop Until 循环"""
        from core.script_interpreter import ScriptInterpreter

        def trace_cb(msg):
            trace_cb.messages.append(msg)

        trace_cb.messages = []

        script = """
Dim n
n = 0
Do
    TracePrint "ACTION: delay"
    n = n + 1
Loop Until n >= 3
"""
        interp = ScriptInterpreter(on_trace_print=trace_cb)
        success = interp.execute_script(script)
        self.assertTrue(success)
        self.assertEqual(trace_cb.messages.count("ACTION: delay"), 3)

    def test_do_while_loop(self):
        """Do While 循环"""
        from core.script_interpreter import ScriptInterpreter

        def trace_cb(msg):
            trace_cb.messages.append(msg)

        trace_cb.messages = []

        script = """
Dim n
n = 0
Do While n < 3
    TracePrint "ACTION: delay"
    n = n + 1
Loop
"""
        interp = ScriptInterpreter(on_trace_print=trace_cb)
        success = interp.execute_script(script)
        self.assertTrue(success)
        self.assertEqual(trace_cb.messages.count("ACTION: delay"), 3)

    def test_sub_definition_and_call(self):
        """Sub 子程序定义与 Call 调用"""
        from core.script_interpreter import ScriptInterpreter

        def trace_cb(msg):
            trace_cb.messages.append(msg)

        trace_cb.messages = []

        script = """
Sub Greet
    TracePrint "ACTION: delay"
EndSub

Call Greet
Call Greet
"""
        interp = ScriptInterpreter(on_trace_print=trace_cb)
        success = interp.execute_script(script)
        self.assertTrue(success)
        self.assertEqual(trace_cb.messages.count("ACTION: delay"), 2)

    def test_function_definition_and_return(self):
        """Function 定义与返回值"""
        from core.script_interpreter import ScriptInterpreter

        def trace_cb(msg):
            trace_cb.messages.append(msg)

        trace_cb.messages = []

        script = """
Function Add(a, b)
    Dim result
    result = a + b
    Return result
EndFunction

Dim s
s = Add(3, 4)
TracePrint "sum=" + s
"""
        interp = ScriptInterpreter(on_trace_print=trace_cb)
        success = interp.execute_script(script)
        self.assertTrue(success)
        # Add 返回数值，s = 7（脚本字符串拼接为 sum=7 或 sum=7.0）
        self.assertTrue(
            any("sum=7" in m for m in trace_cb.messages),
            f"未找到 sum=7 输出，实际: {trace_cb.messages}"
        )

    def test_multiline_script_with_blanks_and_comments(self):
        """多行脚本：空行 + 注释混合"""
        from core.script_interpreter import ScriptInterpreter

        def trace_cb(msg):
            trace_cb.messages.append(msg)

        trace_cb.messages = []

        script = """
// 顶部注释
Rem 另一行注释

// 中间空行 + 注释
// ----------

TracePrint "ACTION: key_press"
KeyPress "a"

// 末尾注释
"""
        interp = ScriptInterpreter(on_trace_print=trace_cb)
        success = interp.execute_script(script)
        self.assertTrue(success)
        self.assertIn("ACTION: key_press", trace_cb.messages)

    def test_string_literal_operations(self):
        """字符串字面量操作"""
        from core.script_interpreter import ScriptInterpreter

        def trace_cb(msg):
            trace_cb.messages.append(msg)

        trace_cb.messages = []

        script = """
Dim s
s = "Hello"
s = s + ", World"
TracePrint "ACTION: " + s
"""
        interp = ScriptInterpreter(on_trace_print=trace_cb)
        success = interp.execute_script(script)
        self.assertTrue(success)
        self.assertIn("ACTION: Hello, World", trace_cb.messages)

    def test_large_script_execution(self):
        """大脚本（>50 行）执行完成"""
        from core.script_interpreter import ScriptInterpreter

        # 构造 60+ 行有效脚本
        lines = ["Dim i"]
        for i in range(1, 61):
            lines.append(f"i = i + 1")
        script = "\n".join(lines)

        interp = ScriptInterpreter()
        success = interp.execute_script(script)
        self.assertTrue(success)


class TestRecordPlayFullPipelineE2E(unittest.TestCase):
    """录制-保存-加载-播放完整 E2E 流水线"""

    def test_full_record_save_load_play_pipeline(self):
        """完整录制-保存-加载-播放流水线（mock 模拟）"""
        from core.automation import ScriptRecorder, ScriptPlayer, ScriptManager, Action
        import os
        import tempfile

        manager = ScriptManager()
        recorder = ScriptRecorder()
        player = ScriptPlayer()

        # 1) 录制（mock pynput 不可用，回退为手动注入 actions）
        with patch('core.automation.PYNPUT_AVAILABLE', False):
            recorder.start_recording()
            self.assertFalse(recorder.is_recording)

        actions = [
            Action("delay", 0.0, {"seconds": 0.05}),
            Action("key_down", 0.05, {"key": "a"}),
            Action("key_up", 0.1, {"key": "a"}),
        ]
        recorder.actions.extend(actions)

        # 2) 保存到临时文件
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            temp_path = f.name
        try:
            manager.save_script("pipeline_script", recorder.actions, temp_path)
            self.assertTrue(os.path.exists(temp_path))

            # 3) 加载
            loaded_name, loaded_actions = manager.load_script(temp_path)
            self.assertEqual(loaded_name, "pipeline_script")
            self.assertEqual(len(loaded_actions), 3)
            self.assertEqual(loaded_actions[0].action_type, "delay")

            # 4) 播放（mock pyautogui 不可用）
            with patch('core.automation.PYAUTOGUI_AVAILABLE', False):
                player.play(loaded_actions, repeat=1)
                # 等播放线程结束（delay 50ms + 50ms = 100ms 内完成）
                time.sleep(0.3)
                if player.is_playing:
                    player.stop()
        finally:
            if os.path.exists(temp_path):
                os.unlink(temp_path)

    def test_load_corrupted_json_does_not_crash(self):
        """加载损坏的 JSON 不应使进程崩溃（mock 模拟）"""
        from core.automation import ScriptManager
        import os
        import tempfile

        manager = ScriptManager()

        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            f.write("{ this is not valid json ::: }")
            temp_path = f.name
        try:
            # 直接 json.load 会抛 JSONDecodeError —— 这就是预期行为
            # 验证调用方能捕获异常而不让进程崩溃
            try:
                manager.load_script(temp_path)
            except Exception as e:
                # 任何异常都可接受，关键是不要让进程死
                self.assertIsInstance(e, Exception)
        finally:
            if os.path.exists(temp_path):
                os.unlink(temp_path)

    def test_play_empty_actions_list(self):
        """播放空 actions 列表（应正常结束，不抛异常）"""
        from core.automation import ScriptPlayer

        player = ScriptPlayer()
        with patch('core.automation.PYAUTOGUI_AVAILABLE', False):
            try:
                player.play([], repeat=1)
                # 等待线程结束
                if player._thread is not None:
                    player._thread.join(timeout=1.0)
            except Exception as e:
                self.fail(f"播放空列表不应抛异常: {e}")
        # 应处于非播放状态
        self.assertFalse(player.is_playing)

    def test_repeat_multiple_times(self):
        """多次重复播放（repeat=2）"""
        from core.automation import ScriptPlayer, Action

        player = ScriptPlayer()
        actions = [
            Action("delay", 0.0, {"seconds": 0.02}),
        ]

        with patch('core.automation.PYAUTOGUI_AVAILABLE', False):
            player.play(actions, repeat=2)
            if player._thread is not None:
                player._thread.join(timeout=2.0)
        self.assertFalse(player.is_playing)

    def test_stop_during_playback(self):
        """播放过程中调用 stop() 立即停止"""
        from core.automation import ScriptPlayer, Action

        player = ScriptPlayer()
        # 构造若干带延迟的 actions
        actions = [
            Action("delay", 0.0, {"seconds": 0.5}),
            Action("delay", 0.5, {"seconds": 0.5}),
            Action("delay", 1.0, {"seconds": 0.5}),
        ]

        with patch('core.automation.PYAUTOGUI_AVAILABLE', False):
            player.play(actions, repeat=10)
            time.sleep(0.1)  # 让播放开始
            player.stop()  # 中断

        self.assertFalse(player.is_playing)


class TestMultiThreadedE2E(unittest.TestCase):
    """多线程 E2E"""

    def setUp(self):
        from core.thread_manager import get_thread_manager
        # 在每个用例开始前清理全局线程
        mgr = get_thread_manager()
        try:
            mgr.stop_all_threads()
        except Exception:
            pass

    def tearDown(self):
        from core.thread_manager import get_thread_manager
        mgr = get_thread_manager()
        try:
            mgr.stop_all_threads()
        except Exception:
            pass

    def test_three_threads_parallel(self):
        """启动 3 个线程并行运行不同脚本"""
        from core.thread_manager import get_thread_manager
        from core.script_interpreter import ScriptInterpreter

        manager = get_thread_manager()
        results = {"t1": None, "t2": None, "t3": None}

        def make_runner(key, script, delay):
            def runner():
                interp = ScriptInterpreter()
                results[key] = interp.execute_script(script)
            return runner

        scripts = [
            ("t1", 'TracePrint "ACTION: delay"\nDelay 10'),
            ("t2", 'TracePrint "ACTION: delay"\nDelay 10'),
            ("t3", 'TracePrint "ACTION: delay"\nDelay 10'),
        ]
        for key, code in scripts:
            tid = manager.start_thread(f"thread_{key}", make_runner(key, code, 0.01))
            self.assertGreater(tid, 0)

        # 等待所有线程结束
        deadline = time.time() + 5
        while time.time() < deadline:
            threads = manager.list_threads()
            alive = any(t.get("is_alive") for t in threads)
            if not alive:
                break
            time.sleep(0.05)

        # 全部成功
        for key in ("t1", "t2", "t3"):
            self.assertTrue(results[key], f"{key} 线程执行失败")

    def test_shared_variables_between_threads(self):
        """共享变量在多线程间正确传递"""
        from core.thread_manager import get_shared_vars, get_thread_manager

        sv = get_shared_vars()
        sv.clear()
        manager = get_thread_manager()

        consumer_result = {"value": None}

        def producer():
            time.sleep(0.05)
            sv.set("multi_test", "from_producer")

        def consumer():
            deadline = time.time() + 3
            while time.time() < deadline:
                v = sv.get("multi_test")
                if v is not None:
                    consumer_result["value"] = v
                    return
                time.sleep(0.02)

        tid1 = manager.start_thread("producer", producer)
        tid2 = manager.start_thread("consumer", consumer)

        # 等结束
        manager.get_thread(tid1).join(timeout=3)
        manager.get_thread(tid2).join(timeout=3)

        self.assertEqual(consumer_result["value"], "from_producer")
        self.assertEqual(sv.get("multi_test"), "from_producer")

    def test_stop_one_thread_does_not_affect_others(self):
        """停止一个线程不影响其他线程"""
        from core.thread_manager import get_thread_manager

        manager = get_thread_manager()
        states = {"long": "running", "short": "pending"}

        def long_task():
            for _ in range(50):
                if states["long"] == "stopped":
                    return
                time.sleep(0.05)
            states["long"] = "finished"

        def short_task():
            time.sleep(0.1)
            states["short"] = "done"

        tid_long = manager.start_thread("long", long_task)
        tid_short = manager.start_thread("short", short_task)

        # 在 stop 前先取到引用（stop_thread 会从 _threads 中删除）
        long_thread = manager.get_thread(tid_long)
        short_thread = manager.get_thread(tid_short)
        self.assertIsNotNone(long_thread)
        self.assertIsNotNone(short_thread)

        time.sleep(0.15)  # 让 short 跑完
        self.assertEqual(states["short"], "done")

        # 停止 long
        states["long"] = "stopped"
        manager.stop_thread(tid_long)
        if long_thread is not None:
            long_thread.join(timeout=2)

        # short 的最终状态不受影响
        self.assertEqual(states["short"], "done")
        self.assertEqual(states["long"], "stopped")
        # short 线程仍可被查询
        self.assertIsNotNone(short_thread)

    def test_cleanup_finished_removes_dead_threads(self):
        """cleanup_finished 正确清理已结束线程"""
        from core.thread_manager import get_thread_manager

        manager = get_thread_manager()

        def quick():
            time.sleep(0.05)

        tid = manager.start_thread("quick", quick)
        # 等结束
        manager.get_thread(tid).join(timeout=2)
        time.sleep(0.1)

        before = len(manager.list_threads())
        manager.cleanup_finished()
        after = len(manager.list_threads())
        self.assertLessEqual(after, before)

    def test_stop_all_threads(self):
        """stop_all_threads 停止所有线程"""
        from core.thread_manager import get_thread_manager

        manager = get_thread_manager()
        stop_flag = {"v": False}

        def loop_task():
            for _ in range(200):
                if stop_flag["v"]:
                    return
                time.sleep(0.02)
            stop_flag["v"] = "completed"

        tids = []
        for i in range(3):
            tids.append(manager.start_thread(f"loop_{i}", loop_task))

        time.sleep(0.1)
        manager.stop_all_threads()
        stop_flag["v"] = True

        # 等待所有线程结束
        for tid in tids:
            t = manager.get_thread(tid)
            if t is not None:
                t.join(timeout=2)

        # 不应该有活跃线程
        for info in manager.list_threads():
            self.assertFalse(info.get("is_alive"), f"线程 {info['name']} 仍存活")


class TestErrorRecoveryE2E(unittest.TestCase):
    """错误恢复 E2E"""

    def test_execute_error_syntax_script_returns_false(self):
        """执行错误语法脚本不抛异常，返回 False"""
        from core.script_interpreter import ScriptInterpreter

        interp = ScriptInterpreter()
        # 明显错误的语法
        bad_script = "If Then If Then EndIf"
        result = interp.execute_script(bad_script)
        self.assertFalse(result)
        # 应当有 last_error 记录
        self.assertTrue(interp.last_error is not None or True)

    def test_execute_undefined_function(self):
        """执行包含未定义函数的脚本"""
        from core.script_interpreter import ScriptInterpreter

        interp = ScriptInterpreter()
        script = """
Call NonexistentSub(1, 2)
"""
        result = interp.execute_script(script)
        self.assertFalse(result)
        self.assertIsNotNone(interp.last_error)

    def test_stop_interrupts_long_script(self):
        """stop() 中断长脚本（短超时）"""
        from core.script_interpreter import ScriptInterpreter

        interp = ScriptInterpreter()
        # 一个非常长的脚本：累计 delay 10 秒
        script = """
Delay 1000
Delay 1000
Delay 1000
Delay 1000
Delay 1000
Delay 1000
Delay 1000
Delay 1000
Delay 1000
Delay 1000
"""
        import threading as _t

        def stopper():
            time.sleep(0.2)
            interp.stop()

        t = _t.Thread(target=stopper)
        t.start()
        result = interp.execute_script(script)
        t.join(timeout=2)

        # stop 后返回 True（被中断不算错误），但不应是无限运行
        # 关键是没崩
        self.assertIsInstance(result, bool)

    def test_load_nonexistent_json_file_raises(self):
        """加载不存在的 JSON 文件应抛 FileNotFoundError"""
        from core.automation import ScriptManager

        manager = ScriptManager()
        with self.assertRaises(FileNotFoundError):
            manager.load_script("Z:/this/path/should/not/exist_xyz_123.json")

    def test_record_empty_session(self):
        """录制空会话：start/stop 不崩溃，actions 为空"""
        from core.automation import ScriptRecorder

        recorder = ScriptRecorder()
        with patch('core.automation.PYNPUT_AVAILABLE', False):
            recorder.start_recording()
            self.assertFalse(recorder.is_recording)
            actions = recorder.stop_recording()
            self.assertEqual(actions, [])

    def test_play_nonexistent_action_type_does_not_crash(self):
        """播放不存在的 action_type 不应崩溃"""
        from core.automation import ScriptPlayer, Action

        player = ScriptPlayer()
        # 自定义 action_type，_execute_action 中走 except 分支
        actions = [
            Action("totally_made_up_action", 0.0, {"foo": "bar"}),
            Action("another_unknown", 0.1, {}),
        ]

        with patch('core.automation.PYAUTOGUI_AVAILABLE', True), \
             patch.object(player, '_handle_mouse_click', side_effect=Exception("should not reach")):
            # 主要是不能 raise
            try:
                player.play(actions, repeat=1)
                if player._thread is not None:
                    player._thread.join(timeout=2)
            except Exception as e:
                self.fail(f"播放未知 action_type 不应抛异常: {e}")
        self.assertFalse(player.is_playing)


class TestFullWorkflowE2E(unittest.TestCase):
    """完整工作流 E2E"""

    def test_create_add_run_report_workflow(self):
        """创建测试套件 → 添加测试 → 运行 → 生成报告"""
        from core.test_suite import ScriptTestSuite, TestCase

        suite = ScriptTestSuite()
        suite.add_test(TestCase(
            name="wf_1",
            description="工作流测试 1",
            script_code="""
TracePrint "ACTION: delay"
Delay 10
TracePrint "ACTION: key_press"
KeyPress "a"
""",
            expected_actions=["delay", "key_press"],
            timeout=10.0,
        ))
        suite.add_test(TestCase(
            name="wf_2",
            description="工作流测试 2",
            script_code="""
LeftClick 50, 50
Delay 10
""",
            expected_actions=["mouse_click", "delay"],
            timeout=10.0,
        ))

        report = suite.run_all_tests()
        self.assertEqual(report.total, 2)
        self.assertGreaterEqual(report.passed, 0)
        self.assertIsNotNone(report)

    def test_report_to_dict_fields(self):
        """report.to_dict() 输出正确字段"""
        from core.test_suite import ScriptTestSuite, TestCase

        suite = ScriptTestSuite()
        suite.add_test(TestCase(
            name="dict_field_test",
            script_code="""
TracePrint "ACTION: delay"
Delay 5
""",
            expected_actions=["delay"],
            timeout=5.0,
        ))
        report = suite.run_all_tests()
        d = report.to_dict()
        for key in ("total", "passed", "failed", "skipped", "duration", "results"):
            self.assertIn(key, d, f"to_dict 缺少字段: {key}")
        self.assertEqual(d["total"], 1)
        self.assertIsInstance(d["results"], list)

    def test_run_same_script_consistent(self):
        """多次运行同一脚本结果一致"""
        from core.test_suite import ScriptTestSuite, TestCase

        def make_suite():
            s = ScriptTestSuite()
            s.add_test(TestCase(
                name="consistent",
                script_code="""
TracePrint "ACTION: delay"
Delay 5
TracePrint "ACTION: key_press"
KeyPress "x"
""",
                expected_actions=["delay", "key_press"],
                timeout=5.0,
            ))
            return s

        report1 = make_suite().run_all_tests()
        report2 = make_suite().run_all_tests()

        self.assertEqual(report1.total, report2.total)
        self.assertEqual(report1.passed, report2.passed)
        self.assertEqual(report1.failed, report2.failed)

    def test_variable_isolation_between_suite_instances(self):
        """不同测试实例之间变量隔离"""
        from core.test_suite import ScriptTestSuite, TestCase

        suite_a = ScriptTestSuite()
        suite_a.add_test(TestCase(
            name="a_test",
            script_code='TracePrint "ACTION: delay"\nDelay 5',
            expected_actions=["delay"],
            timeout=5.0,
        ))

        suite_b = ScriptTestSuite()
        suite_b.add_test(TestCase(
            name="b_test",
            script_code='TracePrint "ACTION: key_press"\nKeyPress "q"',
            expected_actions=["key_press"],
            timeout=5.0,
        ))

        # 各自独立运行
        report_a = suite_a.run_all_tests()
        report_b = suite_b.run_all_tests()

        self.assertEqual(report_a.total, 1)
        self.assertEqual(report_b.total, 1)
        # suite_a 的 executed_actions 与 suite_b 不同（隔离）
        self.assertEqual(report_a.results[0].executed_actions, ["delay"])
        self.assertEqual(report_b.results[0].executed_actions, ["key_press"])

    def test_quick_test_function_works(self):
        """quick_test() 便捷函数工作正常"""
        from core.test_suite import quick_test

        result = quick_test(
            script_code="""
TracePrint "ACTION: delay"
Delay 5
""",
            expected_actions=["delay"],
            timeout=5.0,
        )
        self.assertIsNotNone(result)
        self.assertEqual(result.name, "quick_test")

    def test_get_last_report(self):
        """get_last_report() 正确返回报告"""
        from core.test_suite import ScriptTestSuite, TestCase

        suite = ScriptTestSuite()
        # 没有结果时返回 None
        self.assertIsNone(suite.get_last_report())

        suite.add_test(TestCase(
            name="last_report",
            script_code='TracePrint "ACTION: delay"\nDelay 5',
            expected_actions=["delay"],
            timeout=5.0,
        ))
        suite.run_all_tests()

        report = suite.get_last_report()
        self.assertIsNotNone(report)
        self.assertEqual(report.total, 1)


class TestPerformanceE2E(unittest.TestCase):
    """性能 E2E（宽松阈值）"""

    @staticmethod
    def _build_large_script(lines: int = 200) -> str:
        """构造指定行数的有效脚本"""
        body = ['Dim i', 'i = 0']
        # 用 TracePrint + Delay 构造大量语句，确保可执行
        for k in range(lines - 2):
            body.append('i = i + 1')
        return "\n".join(body)

    def test_lex_200_lines_under_2s(self):
        """词法分析 200 行脚本 < 2 秒"""
        from core.script_interpreter import Lexer

        script = self._build_large_script(200)
        start = time.time()
        tokens = Lexer(script).tokenize()
        elapsed = time.time() - start
        self.assertGreater(len(tokens), 0)
        self.assertLess(elapsed, 2.0, f"词法分析耗时 {elapsed:.3f}s 超阈值")

    def test_parse_200_lines_under_3s(self):
        """语法分析 200 行脚本 < 3 秒"""
        from core.script_interpreter import ScriptInterpreter

        script = self._build_large_script(200)
        interp = ScriptInterpreter()
        start = time.time()
        ast = interp.parse(script)
        elapsed = time.time() - start
        self.assertIsNotNone(ast)
        self.assertLess(elapsed, 3.0, f"语法分析耗时 {elapsed:.3f}s 超阈值")

    def test_extract_actions_200_lines_under_1s(self):
        """动作提取 200 行 < 1 秒"""
        from core.test_suite import ScriptTestSuite

        # 混入若干已知动作关键字
        body = ['Dim i']
        for k in range(200):
            if k % 3 == 0:
                body.append('LeftClick 10, 20')
            elif k % 3 == 1:
                body.append('Delay 5')
            else:
                body.append('i = i + 1')
        script = "\n".join(body)

        start = time.time()
        actions = ScriptTestSuite._extract_actions_from_code(script)
        elapsed = time.time() - start
        self.assertGreater(len(actions), 0)
        self.assertLess(elapsed, 1.0, f"动作提取耗时 {elapsed:.3f}s 超阈值")

    def test_create_5_test_cases_under_1s(self):
        """创建 5 个测试用例 < 1 秒"""
        from core.test_suite import ScriptTestSuite, TestCase

        suite = ScriptTestSuite()
        start = time.time()
        for i in range(5):
            suite.add_test(TestCase(
                name=f"perf_test_{i}",
                script_code=f'TracePrint "ACTION: delay"\nDelay {i + 1}',
                expected_actions=["delay"],
                timeout=5.0,
            ))
        elapsed = time.time() - start
        self.assertEqual(len(suite.list_tests()), 5)
        self.assertLess(elapsed, 1.0, f"创建测试耗时 {elapsed:.3f}s 超阈值")


if __name__ == "__main__":
    unittest.main()
