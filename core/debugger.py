# -*- coding: utf-8 -*-
"""
调试器模块
提供脚本调试功能，支持断点设置、单步执行、变量监视等

核心功能：
- 断点管理（设置/清除/禁用）
- 单步执行（逐行/逐过程/逐函数）
- 变量监视和查看
- 调用栈查看
- 调试会话管理
"""

import threading
import time
from typing import Dict, List, Optional, Any, Callable, Set
from dataclasses import dataclass, field


@dataclass
class Breakpoint:
    """断点定义"""
    file_path: str
    line_number: int
    enabled: bool = True
    condition: Optional[str] = None
    hit_count: int = 0
    hit_condition: Optional[int] = None


@dataclass
class DebugState:
    """调试状态"""
    is_debugging: bool = False
    is_paused: bool = False
    current_line: int = 0
    current_file: str = ""
    variables: Dict[str, Any] = field(default_factory=dict)
    call_stack: List[Dict[str, Any]] = field(default_factory=list)


@dataclass
class DebugEvent:
    """调试事件"""
    type: str
    line: int = 0
    file: str = ""
    message: str = ""
    data: Dict[str, Any] = field(default_factory=dict)


class Debugger:
    """
    脚本调试器
    提供完整的调试功能
    """

    def __init__(self):
        self._breakpoints: List[Breakpoint] = []
        self._state = DebugState()
        self._lock = threading.RLock()
        self._pause_event = threading.Event()
        self._resume_event = threading.Event()
        self._stop_event = threading.Event()
        self._watch_variables: Dict[str, Callable[[], Any]] = {}
        self._event_listeners: List[Callable[[DebugEvent], None]] = []

    def add_breakpoint(self, file_path: str, line_number: int,
                       condition: str = None, hit_condition: int = None) -> Breakpoint:
        """
        添加断点

        Args:
            file_path: 文件路径
            line_number: 行号
            condition: 条件表达式（可选）
            hit_condition: 命中次数条件（可选）

        Returns:
            断点对象
        """
        with self._lock:
            bp = Breakpoint(
                file_path=file_path,
                line_number=line_number,
                condition=condition,
                hit_condition=hit_condition
            )
            self._breakpoints.append(bp)
            self._notify_event("breakpoint_added", line=line_number, file=file_path)
            return bp

    def remove_breakpoint(self, file_path: str, line_number: int) -> bool:
        """
        移除断点

        Args:
            file_path: 文件路径
            line_number: 行号

        Returns:
            是否成功
        """
        with self._lock:
            for bp in list(self._breakpoints):
                if bp.file_path == file_path and bp.line_number == line_number:
                    self._breakpoints.remove(bp)
                    self._notify_event("breakpoint_removed", line=line_number, file=file_path)
                    return True
            return False

    def toggle_breakpoint(self, file_path: str, line_number: int) -> bool:
        """
        切换断点启用/禁用状态

        Args:
            file_path: 文件路径
            line_number: 行号

        Returns:
            是否成功
        """
        with self._lock:
            for bp in self._breakpoints:
                if bp.file_path == file_path and bp.line_number == line_number:
                    bp.enabled = not bp.enabled
                    self._notify_event(
                        "breakpoint_toggled",
                        line=line_number,
                        file=file_path,
                        enabled=bp.enabled
                    )
                    return True
            return False

    def get_breakpoints(self, file_path: str = None) -> List[Breakpoint]:
        """
        获取断点列表

        Args:
            file_path: 文件路径（可选，为None时返回所有）

        Returns:
            断点列表
        """
        with self._lock:
            if file_path:
                return [bp for bp in self._breakpoints if bp.file_path == file_path]
            return list(self._breakpoints)

    def has_breakpoint(self, file_path: str, line_number: int) -> bool:
        """
        检查是否有断点

        Args:
            file_path: 文件路径
            line_number: 行号

        Returns:
            是否存在断点
        """
        with self._lock:
            for bp in self._breakpoints:
                if bp.file_path == file_path and bp.line_number == line_number:
                    return bp.enabled
            return False

    def should_pause(self, file_path: str, line_number: int,
                     variables: Dict[str, Any] = None) -> bool:
        """
        检查是否应该暂停执行

        Args:
            file_path: 文件路径
            line_number: 行号
            variables: 当前变量（用于条件判断）

        Returns:
            是否应该暂停
        """
        with self._lock:
            for bp in self._breakpoints:
                if bp.file_path == file_path and bp.line_number == line_number:
                    if not bp.enabled:
                        continue

                    bp.hit_count += 1

                    if bp.hit_condition and bp.hit_count < bp.hit_condition:
                        continue

                    if bp.condition and variables:
                        try:
                            if not eval(bp.condition, {}, variables):
                                continue
                        except Exception:
                            continue

                    self._notify_event(
                        "breakpoint_hit",
                        line=line_number,
                        file=file_path,
                        hit_count=bp.hit_count
                    )
                    return True

        return False

    def start_debugging(self):
        """开始调试会话"""
        with self._lock:
            self._state.is_debugging = True
            self._state.is_paused = False
            self._state.current_line = 0
            self._state.current_file = ""

        self._stop_event.clear()
        self._pause_event.clear()
        self._resume_event.set()
        self._notify_event("debugging_started")

    def stop_debugging(self):
        """停止调试会话"""
        with self._lock:
            self._state.is_debugging = False
            self._state.is_paused = False

        self._stop_event.set()
        self._resume_event.set()
        self._notify_event("debugging_stopped")

    def pause(self):
        """暂停执行"""
        with self._lock:
            self._state.is_paused = True

        self._pause_event.set()
        self._resume_event.clear()
        self._notify_event("execution_paused", line=self._state.current_line,
                          file=self._state.current_file)

    def resume(self):
        """继续执行"""
        with self._lock:
            self._state.is_paused = False

        self._pause_event.clear()
        self._resume_event.set()
        self._notify_event("execution_resumed")

    def step_over(self):
        """单步跳过（执行下一行，不进入函数）"""
        self._resume_event.set()
        self._notify_event("step_over")

    def step_into(self):
        """单步进入（进入函数调用）"""
        self._resume_event.set()
        self._notify_event("step_into")

    def step_out(self):
        """单步跳出（从当前函数返回）"""
        self._resume_event.set()
        self._notify_event("step_out")

    def wait_for_resume(self, timeout: float = None) -> bool:
        """
        等待继续执行信号

        Args:
            timeout: 超时时间（秒）

        Returns:
            是否成功收到信号
        """
        if self._stop_event.is_set():
            return False

        if timeout is None:
            self._resume_event.wait()
        else:
            return self._resume_event.wait(timeout=timeout)

        return not self._stop_event.is_set()

    def check_pause(self) -> bool:
        """检查是否需要暂停"""
        return self._pause_event.is_set()

    def check_stop(self) -> bool:
        """检查是否需要停止"""
        return self._stop_event.is_set()

    def update_state(self, line: int, file: str = "",
                     variables: Dict[str, Any] = None,
                     call_stack: List[Dict[str, Any]] = None):
        """
        更新调试状态

        Args:
            line: 当前行号
            file: 当前文件
            variables: 当前变量
            call_stack: 调用栈
        """
        with self._lock:
            self._state.current_line = line
            self._state.current_file = file
            if variables:
                self._state.variables.update(variables)
            if call_stack:
                self._state.call_stack = call_stack

        self._notify_event("state_updated", line=line, file=file)

    def get_state(self) -> DebugState:
        """获取当前调试状态"""
        with self._lock:
            return DebugState(
                is_debugging=self._state.is_debugging,
                is_paused=self._state.is_paused,
                current_line=self._state.current_line,
                current_file=self._state.current_file,
                variables=dict(self._state.variables),
                call_stack=list(self._state.call_stack)
            )

    def add_watch(self, name: str, getter: Callable[[], Any]):
        """
        添加监视变量

        Args:
            name: 变量名称
            getter: 获取变量值的函数
        """
        with self._lock:
            self._watch_variables[name] = getter

    def remove_watch(self, name: str):
        """
        移除监视变量

        Args:
            name: 变量名称
        """
        with self._lock:
            self._watch_variables.pop(name, None)

    def get_watches(self) -> Dict[str, Any]:
        """获取所有监视变量及其值"""
        result = {}
        with self._lock:
            for name, getter in self._watch_variables.items():
                try:
                    result[name] = getter()
                except Exception:
                    result[name] = "<error>"
        return result

    def clear_watches(self):
        """清除所有监视变量"""
        with self._lock:
            self._watch_variables.clear()

    def add_event_listener(self, listener: Callable[[DebugEvent], None]):
        """
        添加事件监听器

        Args:
            listener: 监听器函数
        """
        with self._lock:
            self._event_listeners.append(listener)

    def remove_event_listener(self, listener: Callable[[DebugEvent], None]):
        """
        移除事件监听器

        Args:
            listener: 监听器函数
        """
        with self._lock:
            self._event_listeners = [
                l for l in self._event_listeners if l != listener
            ]

    def _notify_event(self, event_type: str, **kwargs):
        """通知所有事件监听器"""
        data = {}
        line = kwargs.pop('line', 0)
        file = kwargs.pop('file', '')
        message = kwargs.pop('message', '')
        data.update(kwargs)
        event = DebugEvent(type=event_type, line=line, file=file, message=message, data=data)
        with self._lock:
            listeners = list(self._event_listeners)

        for listener in listeners:
            try:
                listener(event)
            except Exception:
                pass

    def clear_all_breakpoints(self):
        """清除所有断点"""
        with self._lock:
            self._breakpoints.clear()
        self._notify_event("all_breakpoints_cleared")


_debugger: Optional[Debugger] = None


def get_debugger() -> Debugger:
    """获取调试器单例"""
    global _debugger
    if _debugger is None:
        _debugger = Debugger()
    return _debugger


class DebuggerDecorator:
    """
    调试器装饰器
    用于包装函数以支持调试功能
    """

    def __init__(self, debugger: Debugger = None):
        self._debugger = debugger or get_debugger()

    def __call__(self, func):
        def wrapper(*args, **kwargs):
            if not self._debugger.get_state().is_debugging:
                return func(*args, **kwargs)

            frame = sys._getframe()
            file_path = frame.f_code.co_filename
            line_number = frame.f_lineno

            self._debugger.update_state(line_number, file_path)

            if self._debugger.should_pause(file_path, line_number):
                self._debugger.pause()
                if not self._debugger.wait_for_resume():
                    raise StopIteration("调试已停止")

            if self._debugger.check_pause():
                self._debugger.wait_for_resume()

            result = func(*args, **kwargs)

            if self._debugger.check_stop():
                raise StopIteration("调试已停止")

            return result

        return wrapper


if __name__ == "__main__":
    import argparse
    import sys

    parser = argparse.ArgumentParser(description="调试器测试工具")
    parser.add_argument("--add-breakpoint", nargs=2, metavar=("FILE", "LINE"),
                        help="添加断点")
    parser.add_argument("--remove-breakpoint", nargs=2, metavar=("FILE", "LINE"),
                        help="移除断点")
    parser.add_argument("--list-breakpoints", action="store_true", help="列出所有断点")
    parser.add_argument("--test-debug", action="store_true", help="测试调试流程")
    args = parser.parse_args()

    debugger = get_debugger()

    if args.add_breakpoint:
        file_path, line = args.add_breakpoint
        bp = debugger.add_breakpoint(file_path, int(line))
        print(f"已添加断点: {file_path}:{line}")

    elif args.remove_breakpoint:
        file_path, line = args.remove_breakpoint
        success = debugger.remove_breakpoint(file_path, int(line))
        print(f"移除断点 {'成功' if success else '失败'}: {file_path}:{line}")

    elif args.list_breakpoints:
        bps = debugger.get_breakpoints()
        if bps:
            for bp in bps:
                status = "启用" if bp.enabled else "禁用"
                print(f"{bp.file_path}:{bp.line_number} - {status}")
        else:
            print("没有断点")

    elif args.test_debug:
        def on_event(event: DebugEvent):
            print(f"调试事件: {event.type} - {event.message}")
            if event.line:
                print(f"  行号: {event.line}")
            if event.file:
                print(f"  文件: {event.file}")

        debugger.add_event_listener(on_event)

        debugger.add_breakpoint(__file__, 500)

        debugger.start_debugging()

        for i in range(10):
            if debugger.check_stop():
                break

            debugger.update_state(i, __file__, {"i": i})

            if debugger.should_pause(__file__, i):
                debugger.pause()
                print(f"在第 {i} 行暂停")
                debugger.resume()

            time.sleep(0.1)

        debugger.stop_debugging()
        print("调试测试完成")