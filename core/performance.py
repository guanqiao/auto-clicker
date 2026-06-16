"""
性能分析模块
监控脚本执行性能，优化内存使用
"""

import time
import threading
import gc
import os
from typing import List, Dict, Optional, Any
from dataclasses import dataclass, field
from collections import deque

# ---------------------------------------------------------------------------
# 依赖模块 —— 优雅降级
# ---------------------------------------------------------------------------
try:
    import psutil
    PSUTIL_AVAILABLE = True
except ImportError:
    PSUTIL_AVAILABLE = False

try:
    from .automation import Action
    ACTION_CLASS_AVAILABLE = True
except ImportError:
    ACTION_CLASS_AVAILABLE = False
    Action = None  # type: ignore[assignment,misc]


@dataclass
class ActionProfile:
    """单个动作的性能记录"""
    action_type: str
    duration: float
    timestamp: float


@dataclass
class ExecutionRecord:
    """单次执行记录"""
    script_name: str
    duration: float
    success: bool
    timestamp: float
    action_count: int = 0


class PerformanceProfiler:
    """
    性能分析器
    监控脚本执行性能，收集执行统计数据
    """

    def __init__(self):
        self._profiling = False
        self._start_time: float = 0.0
        self._action_profiles: List[ActionProfile] = []
        self._action_count: int = 0
        self._lock = threading.Lock()

        # 执行历史记录（限制最大条目数）
        self._execution_history: deque = deque(maxlen=10000)

        # 实时统计
        self._current_action_index: int = 0
        self._total_actions: int = 0
        self._current_script_name: str = ""
        self._current_start_time: float = 0.0

    # ------------------------------------------------------------------
    # 性能监控
    # ------------------------------------------------------------------

    def start_profiling(self):
        """开始性能监控"""
        with self._lock:
            self._profiling = True
            self._start_time = time.time()
            self._action_profiles = []
            self._action_count = 0
            self._current_action_index = 0
            self._current_start_time = time.time()

    def stop_profiling(self) -> Dict[str, Any]:
        """
        停止性能监控并返回性能报告

        Returns:
            dict: 性能报告，包含 total_time, action_count, avg_action_time,
                  slowest_actions, memory_peak_mb, cpu_usage_percent
        """
        with self._lock:
            self._profiling = False
            total_time = time.time() - self._start_time

            # 计算平均动作时间
            avg_action_time = (
                sum(p.duration for p in self._action_profiles) / len(self._action_profiles)
                if self._action_profiles else 0.0
            )

            # 找出最慢的动作（前10个）
            sorted_profiles = sorted(
                self._action_profiles, key=lambda p: p.duration, reverse=True
            )[:10]
            slowest_actions = [
                {
                    "action_type": p.action_type,
                    "duration_ms": round(p.duration * 1000, 2),
                    "timestamp": p.timestamp,
                }
                for p in sorted_profiles
            ]

            # 内存峰值
            memory_peak_mb = self._get_memory_usage_mb()

            # CPU 使用率
            cpu_usage_percent = self._get_cpu_usage()

            return {
                "total_time": round(total_time, 3),
                "action_count": self._action_count,
                "avg_action_time": round(avg_action_time, 6),
                "slowest_actions": slowest_actions,
                "memory_peak_mb": round(memory_peak_mb, 2),
                "cpu_usage_percent": round(cpu_usage_percent, 2),
            }

    def profile_action(self, action_type: str, duration: float):
        """
        记录单个动作的执行时间

        Args:
            action_type: 动作类型
            duration: 执行耗时（秒）
        """
        with self._lock:
            if not self._profiling:
                return
            self._action_profiles.append(
                ActionProfile(
                    action_type=action_type,
                    duration=duration,
                    timestamp=time.time(),
                )
            )
            self._action_count += 1
            self._current_action_index += 1

    # ------------------------------------------------------------------
    # 内存优化
    # ------------------------------------------------------------------

    @staticmethod
    def get_memory_usage() -> Dict[str, Any]:
        """
        获取当前内存使用情况

        Returns:
            dict: 内存使用信息
        """
        result = {
            "rss_mb": 0.0,
            "vms_mb": 0.0,
            "percent": 0.0,
            "available_mb": 0.0,
        }

        if PSUTIL_AVAILABLE:
            try:
                process = psutil.Process(os.getpid())
                mem_info = process.memory_info()
                result["rss_mb"] = round(mem_info.rss / (1024 * 1024), 2)
                result["vms_mb"] = round(mem_info.vms / (1024 * 1024), 2)
                result["percent"] = round(process.memory_percent(), 2)

                system_mem = psutil.virtual_memory()
                result["available_mb"] = round(system_mem.available / (1024 * 1024), 2)
            except Exception:
                pass
        else:
            # 降级方案：尝试读取 /proc/self/status
            try:
                with open("/proc/self/status", "r") as f:
                    for line in f:
                        if line.startswith("VmRSS:"):
                            parts = line.split()
                            if len(parts) >= 2:
                                result["rss_mb"] = round(int(parts[1]) / 1024, 2)
                        elif line.startswith("VmSize:"):
                            parts = line.split()
                            if len(parts) >= 2:
                                result["vms_mb"] = round(int(parts[1]) / 1024, 2)
            except Exception:
                pass

        return result

    def suggest_optimizations(self, actions: List[Any]) -> List[str]:
        """
        分析动作列表，给出优化建议

        Args:
            actions: Action 对象列表

        Returns:
            List[str]: 优化建议列表
        """
        suggestions: List[str] = []
        if not actions:
            return suggestions

        # 统计各类型动作数量
        action_counts: Dict[str, int] = {}
        for action in actions:
            action_type = getattr(action, "action_type", str(action))
            action_counts[action_type] = action_counts.get(action_type, 0) + 1

        total = len(actions)

        # 检测连续鼠标移动
        mouse_move_count = action_counts.get("mouse_move", 0)
        if mouse_move_count >= 50:
            suggestions.append(
                f"检测到连续 {mouse_move_count} 次鼠标移动，建议合并为直线移动或贝塞尔曲线"
            )

        # 检测大脚本
        if total >= 1000:
            suggestions.append(
                f"脚本包含 {total} 步骤，建议拆分为子程序（Sub/Function）以提高可维护性"
            )
        elif total >= 500:
            suggestions.append(
                f"脚本包含 {total} 步骤，体积较大，建议检查是否有重复模式可提取为子程序"
            )

        # 检测大量延时操作
        delay_count = action_counts.get("delay", 0)
        if delay_count >= 20:
            suggestions.append(
                f"检测到 {delay_count} 处延时操作，建议在等待特定条件时使用 WaitFor 替代固定延时"
            )

        # 检测重复按键
        key_press_count = action_counts.get("key_press", 0)
        if key_press_count >= 50:
            suggestions.append(
                f"检测到 {key_press_count} 次按键操作，若有连续重复按键建议合并为 KeyPress 'key', count"
            )

        # 检测截图频率
        screenshot_count = action_counts.get("screenshot", 0)
        if screenshot_count >= 10:
            suggestions.append(
                f"检测到 {screenshot_count} 次截图操作，频繁截图会占用大量内存，建议复用截图结果"
            )

        # 内存相关建议
        mem_usage = self.get_memory_usage()
        if mem_usage.get("percent", 0) > 80:
            suggestions.append(
                f"当前内存使用率 {mem_usage['percent']}%，建议调用 cleanup_screenshots() 释放截图缓存"
            )

        return suggestions

    # ------------------------------------------------------------------
    # 执行统计
    # ------------------------------------------------------------------

    def record_execution(self, script_name: str, duration: float, success: bool, action_count: int = 0):
        """
        记录一次脚本执行

        Args:
            script_name: 脚本名称
            duration: 执行耗时（秒）
            success: 是否执行成功
            action_count: 执行的动作数量
        """
        with self._lock:
            record = ExecutionRecord(
                script_name=script_name,
                duration=duration,
                success=success,
                timestamp=time.time(),
                action_count=action_count,
            )
            self._execution_history.append(record)

    def get_execution_history(self) -> List[Dict[str, Any]]:
        """
        获取执行历史记录

        Returns:
            List[dict]: 执行历史列表
        """
        with self._lock:
            return [
                {
                    "script_name": r.script_name,
                    "duration": round(r.duration, 3),
                    "success": r.success,
                    "timestamp": r.timestamp,
                    "action_count": r.action_count,
                }
                for r in self._execution_history
            ]

    def get_average_execution_time(self, script_name: str) -> float:
        """
        获取指定脚本的平均执行时间

        Args:
            script_name: 脚本名称

        Returns:
            float: 平均执行时间（秒），无记录返回 0.0
        """
        with self._lock:
            records = [
                r.duration for r in self._execution_history
                if r.script_name == script_name
            ]
            if not records:
                return 0.0
            return sum(records) / len(records)

    # ------------------------------------------------------------------
    # 实时性能面板数据
    # ------------------------------------------------------------------

    def set_total_actions(self, total: int):
        """设置当前脚本的总动作数，用于计算进度"""
        with self._lock:
            self._total_actions = total

    def set_current_script(self, name: str):
        """设置当前执行的脚本名称"""
        with self._lock:
            self._current_script_name = name
            self._current_start_time = time.time()
            self._current_action_index = 0

    def get_realtime_stats(self) -> Dict[str, Any]:
        """
        获取实时性能统计数据

        Returns:
            dict: 包含 fps, progress, eta, current_action, memory_mb
        """
        with self._lock:
            elapsed = time.time() - self._current_start_time if self._current_start_time else 0
            fps = 0.0
            if elapsed > 0 and self._current_action_index > 0:
                fps = round(self._current_action_index / elapsed, 2)

            progress = 0.0
            if self._total_actions > 0:
                progress = round(
                    (self._current_action_index / self._total_actions) * 100, 1
                )

            eta = 0.0
            if fps > 0 and self._total_actions > self._current_action_index:
                remaining = self._total_actions - self._current_action_index
                eta = round(remaining / fps, 1)

            mem = self.get_memory_usage()

            return {
                "fps": fps,
                "progress": progress,
                "eta": eta,
                "current_action": self._current_action_index,
                "total_actions": self._total_actions,
                "script_name": self._current_script_name,
                "elapsed": round(elapsed, 1),
                "memory_rss_mb": mem.get("rss_mb", 0.0),
            }

    # ------------------------------------------------------------------
    # 内部辅助方法
    # ------------------------------------------------------------------

    @staticmethod
    def _get_memory_usage_mb() -> float:
        """获取当前进程内存使用（MB）"""
        if PSUTIL_AVAILABLE:
            try:
                process = psutil.Process(os.getpid())
                return process.memory_info().rss / (1024 * 1024)
            except Exception:
                return 0.0
        else:
            try:
                with open("/proc/self/status", "r") as f:
                    for line in f:
                        if line.startswith("VmRSS:"):
                            parts = line.split()
                            if len(parts) >= 2:
                                return int(parts[1]) / 1024
            except Exception:
                pass
        return 0.0

    @staticmethod
    def _get_cpu_usage() -> float:
        """获取当前进程 CPU 使用率（%）"""
        if PSUTIL_AVAILABLE:
            try:
                process = psutil.Process(os.getpid())
                return process.cpu_percent(interval=0.1)
            except Exception:
                return 0.0
        return 0.0


class MemoryOptimizer:
    """
    内存优化器
    提供截图清理、动作历史限制、脚本压缩等功能
    """

    def __init__(self):
        self._screenshot_cache: List[str] = []
        self._lock = threading.Lock()

    # ------------------------------------------------------------------
    # 截图缓存管理
    # ------------------------------------------------------------------

    def register_screenshot(self, path: str):
        """注册截图路径到缓存列表"""
        with self._lock:
            if path not in self._screenshot_cache:
                self._screenshot_cache.append(path)

    def cleanup_screenshots(self) -> int:
        """
        清理截图缓存文件

        Returns:
            int: 清理的文件数量
        """
        with self._lock:
            removed = 0
            for path in list(self._screenshot_cache):
                try:
                    if os.path.isfile(path):
                        os.remove(path)
                        removed += 1
                except Exception:
                    pass
            self._screenshot_cache.clear()
            # 触发垃圾回收
            gc.collect()
            return removed

    # ------------------------------------------------------------------
    # 动作历史限制
    # ------------------------------------------------------------------

    @staticmethod
    def limit_action_history(actions: List[Any], max_actions: int = 10000) -> List[Any]:
        """
        限制动作历史列表的最大长度，保留最新的动作

        Args:
            actions: 动作列表
            max_actions: 最大保留数量

        Returns:
            List: 截断后的动作列表
        """
        if len(actions) <= max_actions:
            return actions
        return actions[-max_actions:]

    # ------------------------------------------------------------------
    # 脚本压缩
    # ------------------------------------------------------------------

    @staticmethod
    def compact_script(actions: List[Any]) -> List[Any]:
        """
        压缩脚本，移除冗余操作

        优化策略：
        1. 移除冗余的鼠标移动（连续移动到同一位置或极近距离）
        2. 合并连续的延时
        3. 压缩重复的按键序列

        Args:
            actions: Action 对象列表

        Returns:
            List: 压缩后的 Action 列表
        """
        if not actions or Action is None:
            return list(actions) if actions else []

        compacted: List[Any] = []
        i = 0
        n = len(actions)

        while i < n:
            action = actions[i]
            action_type = getattr(action, "action_type", "")
            params = getattr(action, "params", {})

            # 策略1: 合并连续鼠标移动（距离小于5像素视为冗余）
            if action_type == "mouse_move":
                x, y = params.get("x", 0), params.get("y", 0)
                # 跳过所有后续距离极近的鼠标移动，只保留最后一个
                last_x, last_y = x, y
                j = i + 1
                while j < n:
                    next_action = actions[j]
                    if getattr(next_action, "action_type", "") == "mouse_move":
                        nx = getattr(next_action, "params", {}).get("x", 0)
                        ny = getattr(next_action, "params", {}).get("y", 0)
                        if abs(nx - last_x) <= 5 and abs(ny - last_y) <= 5:
                            last_x, last_y = nx, ny
                            j += 1
                            continue
                    break
                if j > i + 1:
                    # 用最后一个位置创建新的移动动作
                    compacted.append(
                        Action(
                            action_type="mouse_move",
                            timestamp=getattr(action, "timestamp", 0.0),
                            params={"x": last_x, "y": last_y},
                        )
                    )
                    i = j
                    continue

            # 策略2: 合并连续延时
            if action_type == "delay":
                total_delay = params.get("seconds", 0)
                j = i + 1
                while j < n:
                    next_action = actions[j]
                    if getattr(next_action, "action_type", "") == "delay":
                        total_delay += getattr(next_action, "params", {}).get("seconds", 0)
                        j += 1
                    else:
                        break
                if j > i + 1:
                    compacted.append(
                        Action(
                            action_type="delay",
                            timestamp=getattr(action, "timestamp", 0.0),
                            params={"seconds": total_delay},
                        )
                    )
                    i = j
                    continue

            # 策略3: 压缩重复按键序列
            if action_type in ("key_press", "key_down", "key_up"):
                key = params.get("key", "")
                count = 1
                j = i + 1
                while j < n:
                    next_action = actions[j]
                    if (
                        getattr(next_action, "action_type", "") == action_type
                        and getattr(next_action, "params", {}).get("key", "") == key
                    ):
                        count += 1
                        j += 1
                    else:
                        break
                if j > i + 1 and action_type == "key_press" and count >= 3:
                    # 将连续相同按键合并为带 count 的 key_press
                    compacted.append(
                        Action(
                            action_type="key_press",
                            timestamp=getattr(action, "timestamp", 0.0),
                            params={"key": key, "count": count},
                        )
                    )
                    i = j
                    continue

            compacted.append(action)
            i += 1

        return compacted


# ===========================================================================
# 便捷函数
# ===========================================================================

def create_profiler() -> PerformanceProfiler:
    """创建性能分析器实例"""
    return PerformanceProfiler()


def create_memory_optimizer() -> MemoryOptimizer:
    """创建内存优化器实例"""
    return MemoryOptimizer()


# ===========================================================================
# 模块自测
# ===========================================================================

if __name__ == "__main__":
    print("=== PerformanceProfiler 测试 ===")
    profiler = PerformanceProfiler()

    # 模拟性能监控
    profiler.start_profiling()
    time.sleep(0.1)
    profiler.profile_action("mouse_move", 0.01)
    time.sleep(0.05)
    profiler.profile_action("mouse_click", 0.02)
    time.sleep(0.1)
    profiler.profile_action("key_press", 0.005)
    time.sleep(0.05)
    profiler.profile_action("delay", 0.1)
    report = profiler.stop_profiling()

    print("性能报告:")
    for key, value in report.items():
        print(f"  {key}: {value}")

    # 执行统计
    print("\n=== 执行统计测试 ===")
    profiler.record_execution("test_script", 1.23, True, 10)
    profiler.record_execution("test_script", 1.45, True, 10)
    profiler.record_execution("test_script", 0.98, False, 8)
    print(f"执行历史: {len(profiler.get_execution_history())} 条")
    print(f"test_script 平均执行时间: {profiler.get_average_execution_time('test_script'):.3f} 秒")

    # 实时统计
    print("\n=== 实时统计测试 ===")
    profiler.set_current_script("demo_script")
    profiler.set_total_actions(100)
    for _ in range(10):
        profiler.profile_action("mouse_move", 0.01)
        time.sleep(0.02)
    stats = profiler.get_realtime_stats()
    print("实时统计:")
    for key, value in stats.items():
        print(f"  {key}: {value}")

    # 内存优化器
    print("\n=== MemoryOptimizer 测试 ===")
    optimizer = MemoryOptimizer()

    # 模拟动作列表
    if Action is not None:
        test_actions = [
            Action(action_type="mouse_move", timestamp=0.0, params={"x": 100, "y": 200}),
            Action(action_type="mouse_move", timestamp=0.01, params={"x": 101, "y": 201}),
            Action(action_type="mouse_move", timestamp=0.02, params={"x": 102, "y": 202}),
            Action(action_type="mouse_click", timestamp=0.05, params={"x": 100, "y": 200, "button": "left", "pressed": True}),
            Action(action_type="delay", timestamp=0.1, params={"seconds": 0.1}),
            Action(action_type="delay", timestamp=0.2, params={"seconds": 0.2}),
            Action(action_type="delay", timestamp=0.3, params={"seconds": 0.3}),
            Action(action_type="key_press", timestamp=0.4, params={"key": "a"}),
            Action(action_type="key_press", timestamp=0.41, params={"key": "a"}),
            Action(action_type="key_press", timestamp=0.42, params={"key": "a"}),
            Action(action_type="key_press", timestamp=0.43, params={"key": "a"}),
            Action(action_type="key_press", timestamp=0.5, params={"key": "b"}),
        ]

        print(f"原始动作数: {len(test_actions)}")
        compacted = optimizer.compact_script(test_actions)
        print(f"压缩后动作数: {len(compacted)}")
        for a in compacted:
            print(f"  {a.action_type}: {a.params}")

        # 优化建议
        print("\n优化建议:")
        suggestions = profiler.suggest_optimizations(test_actions)
        for s in suggestions:
            print(f"  - {s}")
    else:
        print("Action 类不可用，跳过 compact_script 测试")

    # 内存使用
    print("\n=== 内存使用 ===")
    mem = PerformanceProfiler.get_memory_usage()
    print(f"内存使用: {mem}")

    print("\n所有测试完成")
