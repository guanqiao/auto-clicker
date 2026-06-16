# -*- coding: utf-8 -*-
"""
定时任务模块
支持脚本定时执行
"""

import json
import os
import threading
import warnings
from dataclasses import dataclass, field, asdict
from datetime import datetime, timedelta
from typing import Callable, Dict, List, Optional


@dataclass
class ScheduledTask:
    """定时任务数据类

    Attributes
    ----------
    name : str
        任务名称（唯一标识）
    script_path : str
        脚本文件路径
    enabled : bool
        是否启用
    trigger_type : str
        触发类型，可选值: ``"once"`` | ``"daily"`` | ``"weekly"`` | ``"monthly"`` | ``"interval"``
    trigger_time : str
        触发时间，格式 ``"HH:MM"``
    trigger_day : int
        周几 (0=周一 ... 6=周日) 或月几 (1-31)，-1 表示不指定
    interval_seconds : int
        间隔秒数，仅 ``interval`` 模式有效
    last_run : Optional[datetime]
        上次执行时间
    next_run : Optional[datetime]
        下次执行时间
    on_trigger : Optional[Callable]
        触发回调函数（不可序列化）
    """

    name: str = ""
    script_path: str = ""
    enabled: bool = True
    trigger_type: str = "once"
    trigger_time: str = "08:00"
    trigger_day: int = -1
    interval_seconds: int = 60
    last_run: Optional[datetime] = None
    next_run: Optional[datetime] = None
    on_trigger: Optional[Callable] = field(default=None, repr=False, compare=False)

    # ------------------------------------------------------------------
    # 序列化辅助：dataclass 默认无法序列化 datetime / Callable
    # ------------------------------------------------------------------

    def to_dict(self) -> dict:
        """转换为可 JSON 序列化的字典"""
        d = asdict(self)
        # 移除不可序列化的 on_trigger
        d.pop("on_trigger", None)
        # datetime -> str
        d["last_run"] = self.last_run.isoformat() if self.last_run else None
        d["next_run"] = self.next_run.isoformat() if self.next_run else None
        return d

    @classmethod
    def from_dict(cls, data: dict) -> "ScheduledTask":
        """从字典恢复 ScheduledTask 实例"""
        data = data.copy()
        # str -> datetime
        if data.get("last_run") and isinstance(data["last_run"], str):
            data["last_run"] = datetime.fromisoformat(data["last_run"])
        else:
            data["last_run"] = None
        if data.get("next_run") and isinstance(data["next_run"], str):
            data["next_run"] = datetime.fromisoformat(data["next_run"])
        else:
            data["next_run"] = None
        data["on_trigger"] = None
        return cls(**data)


class TaskScheduler:
    """定时任务调度器

    使用 ``threading.Timer`` 实现每秒检查一次的循环，
    检查是否有任务到期并执行回调。
    """

    CHECK_INTERVAL: float = 1.0  # 检查间隔（秒）

    def __init__(self) -> None:
        self.tasks: Dict[str, ScheduledTask] = {}
        self._timer: Optional[threading.Timer] = None
        self._running: bool = False
        self._lock: threading.Lock = threading.Lock()

    # ------------------------------------------------------------------
    # 任务管理
    # ------------------------------------------------------------------

    def add_task(self, task: ScheduledTask) -> str:
        """添加一个定时任务

        Parameters
        ----------
        task : ScheduledTask
            要添加的任务

        Returns
        -------
        str
            任务名称

        Raises
        ------
        ValueError
            同名任务已存在
        """
        try:
            with self._lock:
                if task.name in self.tasks:
                    raise ValueError(f"任务 '{task.name}' 已存在")
                # 计算下次执行时间
                task.next_run = self.calculate_next_run(task)
                self.tasks[task.name] = task
            return task.name
        except Exception as e:
            warnings.warn(f"add_task 异常: {e}", RuntimeWarning)
            raise

    def remove_task(self, name: str) -> bool:
        """移除指定任务

        Parameters
        ----------
        name : str
            任务名称

        Returns
        -------
        bool
            是否成功移除
        """
        try:
            with self._lock:
                if name in self.tasks:
                    del self.tasks[name]
                    return True
                return False
        except Exception as e:
            warnings.warn(f"remove_task 异常: {e}", RuntimeWarning)
            return False

    def enable_task(self, name: str) -> bool:
        """启用指定任务

        Parameters
        ----------
        name : str
            任务名称

        Returns
        -------
        bool
            是否成功
        """
        try:
            with self._lock:
                task = self.tasks.get(name)
                if task is None:
                    return False
                task.enabled = True
                task.next_run = self.calculate_next_run(task)
                return True
        except Exception as e:
            warnings.warn(f"enable_task 异常: {e}", RuntimeWarning)
            return False

    def disable_task(self, name: str) -> bool:
        """禁用指定任务

        Parameters
        ----------
        name : str
            任务名称

        Returns
        -------
        bool
            是否成功
        """
        try:
            with self._lock:
                task = self.tasks.get(name)
                if task is None:
                    return False
                task.enabled = False
                return True
        except Exception as e:
            warnings.warn(f"disable_task 异常: {e}", RuntimeWarning)
            return False

    def update_task(self, name: str, **kwargs) -> bool:
        """更新指定任务的属性

        Parameters
        ----------
        name : str
            任务名称
        **kwargs
            要更新的字段，例如 ``trigger_time="09:30"``

        Returns
        -------
        bool
            是否成功
        """
        try:
            with self._lock:
                task = self.tasks.get(name)
                if task is None:
                    return False
                for key, value in kwargs.items():
                    if hasattr(task, key) and key != "on_trigger":
                        setattr(task, key, value)
                # 重新计算下次执行时间
                task.next_run = self.calculate_next_run(task)
                return True
        except Exception as e:
            warnings.warn(f"update_task 异常: {e}", RuntimeWarning)
            return False

    def get_tasks(self) -> List[ScheduledTask]:
        """获取所有任务列表

        Returns
        -------
        List[ScheduledTask]
        """
        try:
            with self._lock:
                return list(self.tasks.values())
        except Exception as e:
            warnings.warn(f"get_tasks 异常: {e}", RuntimeWarning)
            return []

    # ------------------------------------------------------------------
    # 定时计算
    # ------------------------------------------------------------------

    def calculate_next_run(self, task: ScheduledTask) -> Optional[datetime]:
        """根据 trigger_type 计算下次执行时间

        Parameters
        ----------
        task : ScheduledTask

        Returns
        -------
        Optional[datetime]
            下次执行时间，计算失败返回 None
        """
        try:
            now = datetime.now()

            if task.trigger_type == "once":
                return self._calc_once(task, now)
            elif task.trigger_type == "daily":
                return self._calc_daily(task, now)
            elif task.trigger_type == "weekly":
                return self._calc_weekly(task, now)
            elif task.trigger_type == "monthly":
                return self._calc_monthly(task, now)
            elif task.trigger_type == "interval":
                return self._calc_interval(task, now)
            else:
                warnings.warn(
                    f"未知的 trigger_type: {task.trigger_type}", RuntimeWarning
                )
                return None
        except Exception as e:
            warnings.warn(f"calculate_next_run 异常: {e}", RuntimeWarning)
            return None

    @staticmethod
    def _parse_time(time_str: str) -> tuple:
        """将 'HH:MM' 解析为 (hour, minute)"""
        parts = time_str.strip().split(":")
        if len(parts) != 2:
            raise ValueError(f"时间格式错误: {time_str}，应为 'HH:MM'")
        return int(parts[0]), int(parts[1])

    def _make_target(self, base_date: datetime, time_str: str) -> datetime:
        """基于 base_date 的日期部分 + time_str 构造目标 datetime"""
        hour, minute = self._parse_time(time_str)
        return base_date.replace(hour=hour, minute=minute, second=0, microsecond=0)

    def _calc_once(self, task: ScheduledTask, now: datetime) -> Optional[datetime]:
        """once: 在指定时间执行一次"""
        target = self._make_target(now, task.trigger_time)
        if target > now:
            return target
        # 如果今天的时间已过，则安排在明天（仍然算一次）
        return target + timedelta(days=1)

    def _calc_daily(self, task: ScheduledTask, now: datetime) -> Optional[datetime]:
        """daily: 每天在指定时间执行"""
        target = self._make_target(now, task.trigger_time)
        if target > now:
            return target
        return target + timedelta(days=1)

    def _calc_weekly(self, task: ScheduledTask, now: datetime) -> Optional[datetime]:
        """weekly: 每周指定天在指定时间执行

        trigger_day: 0=周一 ... 6=周日
        """
        if task.trigger_day < 0 or task.trigger_day > 6:
            warnings.warn(
                f"weekly 模式下 trigger_day 应在 0-6 之间，当前值: {task.trigger_day}",
                RuntimeWarning,
            )
            return None

        target = self._make_target(now, task.trigger_time)
        # Python: Monday=0 ... Sunday=6
        current_weekday = now.weekday()
        days_ahead = task.trigger_day - current_weekday
        if days_ahead < 0:
            days_ahead += 7
        if days_ahead == 0 and target <= now:
            days_ahead = 7
        return target + timedelta(days=days_ahead)

    def _calc_monthly(self, task: ScheduledTask, now: datetime) -> Optional[datetime]:
        """monthly: 每月指定日在指定时间执行

        trigger_day: 1-31
        """
        if task.trigger_day < 1 or task.trigger_day > 31:
            warnings.warn(
                f"monthly 模式下 trigger_day 应在 1-31 之间，当前值: {task.trigger_day}",
                RuntimeWarning,
            )
            return None

        target = self._make_target(now, task.trigger_time)
        # 如果当前日期小于目标日，则本月执行
        if now.day < task.trigger_day:
            try:
                return target.replace(day=task.trigger_day)
            except ValueError:
                # 处理如 2 月 30 日不存在的情况，推迟到下月
                pass
        elif now.day == task.trigger_day and target > now:
            return target

        # 否则安排下月
        next_month = now.month + 1
        next_year = now.year
        if next_month > 12:
            next_month = 1
            next_year += 1
        try:
            return target.replace(year=next_year, month=next_month, day=task.trigger_day)
        except ValueError:
            # 如 2 月 30 日不存在，取该月最后一天
            import calendar

            last_day = calendar.monthrange(next_year, next_month)[1]
            return target.replace(
                year=next_year, month=next_month, day=last_day
            )

    def _calc_interval(self, task: ScheduledTask, now: datetime) -> Optional[datetime]:
        """interval: 每隔指定秒数执行"""
        if task.interval_seconds <= 0:
            warnings.warn(
                f"interval_seconds 应大于 0，当前值: {task.interval_seconds}",
                RuntimeWarning,
            )
            return None
        if task.last_run is not None:
            next_time = task.last_run + timedelta(seconds=task.interval_seconds)
            if next_time > now:
                return next_time
            # 如果已经过了很久，从 now 开始计算
            return now + timedelta(seconds=task.interval_seconds)
        return now + timedelta(seconds=task.interval_seconds)

    # ------------------------------------------------------------------
    # 检查与执行
    # ------------------------------------------------------------------

    def check_and_execute(self) -> None:
        """检查是否有任务到期，到期则执行 on_trigger 回调

        此方法由内部定时器每秒调用一次。
        """
        try:
            now = datetime.now()
            triggered: List[str] = []

            with self._lock:
                for name, task in self.tasks.items():
                    if not task.enabled:
                        continue
                    if task.next_run is None:
                        continue
                    if now >= task.next_run:
                        triggered.append(name)

            for name in triggered:
                with self._lock:
                    task = self.tasks.get(name)
                    if task is None or not task.enabled:
                        continue
                    if task.next_run is None or now < task.next_run:
                        continue

                    callback = task.on_trigger
                    task.last_run = now

                    # once 类型执行后自动禁用
                    if task.trigger_type == "once":
                        task.enabled = False

                    # 计算下次执行时间
                    task.next_run = self.calculate_next_run(task)

                # 在锁外执行回调，避免回调中死锁
                if callback is not None:
                    try:
                        callback(task)
                    except Exception as e:
                        warnings.warn(
                            f"任务 '{name}' 的 on_trigger 回调异常: {e}",
                            RuntimeWarning,
                        )

        except Exception as e:
            warnings.warn(f"check_and_execute 异常: {e}", RuntimeWarning)

    # ------------------------------------------------------------------
    # 启动 / 停止
    # ------------------------------------------------------------------

    def _schedule_next_check(self) -> None:
        """安排下一次检查"""
        if not self._running:
            return
        self._timer = threading.Timer(self.CHECK_INTERVAL, self._tick)
        self._timer.daemon = True
        self._timer.start()

    def _tick(self) -> None:
        """定时器回调"""
        try:
            self.check_and_execute()
        finally:
            self._schedule_next_check()

    def start(self) -> None:
        """启动调度器，开始定时检查"""
        try:
            if self._running:
                return
            self._running = True
            # 初始化所有任务的 next_run
            with self._lock:
                for task in self.tasks.values():
                    if task.enabled and task.next_run is None:
                        task.next_run = self.calculate_next_run(task)
            self._schedule_next_check()
        except Exception as e:
            self._running = False
            warnings.warn(f"start 异常: {e}", RuntimeWarning)

    def stop(self) -> None:
        """停止调度器"""
        try:
            self._running = False
            if self._timer is not None:
                self._timer.cancel()
                self._timer = None
        except Exception as e:
            warnings.warn(f"stop 异常: {e}", RuntimeWarning)

    # ------------------------------------------------------------------
    # 持久化
    # ------------------------------------------------------------------

    def save_tasks(self, filepath: str) -> bool:
        """将任务配置保存到 JSON 文件

        Parameters
        ----------
        filepath : str
            保存路径

        Returns
        -------
        bool
            是否成功
        """
        try:
            with self._lock:
                data = [task.to_dict() for task in self.tasks.values()]
            os.makedirs(os.path.dirname(filepath) or ".", exist_ok=True)
            with open(filepath, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            return True
        except Exception as e:
            warnings.warn(f"save_tasks 异常: {e}", RuntimeWarning)
            return False

    def load_tasks(self, filepath: str) -> bool:
        """从 JSON 文件加载任务配置

        注意: 加载后 on_trigger 回调为 None，需要重新设置。

        Parameters
        ----------
        filepath : str
            文件路径

        Returns
        -------
        bool
            是否成功
        """
        try:
            if not os.path.isfile(filepath):
                warnings.warn(
                    f"任务配置文件不存在: {filepath}", RuntimeWarning
                )
                return False

            with open(filepath, "r", encoding="utf-8") as f:
                data = json.load(f)

            with self._lock:
                self.tasks.clear()
                for item in data:
                    task = ScheduledTask.from_dict(item)
                    task.next_run = self.calculate_next_run(task)
                    self.tasks[task.name] = task
            return True
        except Exception as e:
            warnings.warn(f"load_tasks 异常: {e}", RuntimeWarning)
            return False
