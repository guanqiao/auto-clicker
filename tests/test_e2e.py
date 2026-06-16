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


if __name__ == "__main__":
    unittest.main()
