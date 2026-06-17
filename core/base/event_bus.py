# -*- coding: utf-8 -*-
"""
事件驱动架构模块
提供发布-订阅模式的事件总线，支持模块间松耦合通信

核心功能：
- 事件发布/订阅机制
- 支持异步事件处理
- 支持事件过滤和优先级
- 支持事件队列和流量控制
"""

import threading
import time
from typing import Dict, List, Callable, Optional, Any, Union, Tuple
from dataclasses import dataclass, field
from enum import Enum


class EventPriority(Enum):
    """事件优先级"""
    LOW = 0
    NORMAL = 1
    HIGH = 2
    CRITICAL = 3


@dataclass
class Event:
    """事件定义"""
    name: str
    data: Dict[str, Any] = field(default_factory=dict)
    priority: EventPriority = EventPriority.NORMAL
    timestamp: float = field(default_factory=lambda: time.time())
    source: str = ""


@dataclass
class Subscription:
    """订阅定义"""
    callback: Callable[[Event], None]
    priority: EventPriority
    filter: Optional[Callable[[Event], bool]] = None
    once: bool = False
    async_mode: bool = False


class EventBus:
    """
    事件总线
    提供发布-订阅模式的事件通信机制
    """

    def __init__(self, max_queue_size: int = 1000, async_workers: int = 4):
        """
        初始化事件总线

        Args:
            max_queue_size: 事件队列最大容量
            async_workers: 异步处理线程数
        """
        self._subscriptions: Dict[str, List[Subscription]] = {}
        self._async_queue: List[Tuple[Event, Subscription]] = []
        self._lock = threading.RLock()
        self._queue_lock = threading.Lock()
        self._max_queue_size = max_queue_size
        self._async_workers = async_workers
        self._worker_threads: List[threading.Thread] = []
        self._running = False

    def start(self):
        """启动事件总线"""
        with self._lock:
            if self._running:
                return

            self._running = True
            for i in range(self._async_workers):
                thread = threading.Thread(
                    target=self._worker_loop,
                    name=f"EventBus-Worker-{i}",
                    daemon=True
                )
                thread.start()
                self._worker_threads.append(thread)

    def stop(self):
        """停止事件总线"""
        with self._lock:
            self._running = False

        for thread in self._worker_threads:
            if thread.is_alive():
                thread.join(timeout=1)

    def subscribe(self, event_name: str, callback: Callable[[Event], None],
                  priority: EventPriority = EventPriority.NORMAL,
                  filter: Optional[Callable[[Event], bool]] = None,
                  once: bool = False, async_mode: bool = False):
        """
        订阅事件

        Args:
            event_name: 事件名称（支持通配符 *）
            callback: 回调函数
            priority: 优先级
            filter: 过滤函数（返回True时才触发）
            once: 是否只触发一次
            async_mode: 是否异步处理
        """
        with self._lock:
            if event_name not in self._subscriptions:
                self._subscriptions[event_name] = []

            subscription = Subscription(
                callback=callback,
                priority=priority,
                filter=filter,
                once=once,
                async_mode=async_mode
            )

            self._subscriptions[event_name].append(subscription)
            self._subscriptions[event_name].sort(
                key=lambda s: s.priority.value,
                reverse=True
            )

    def unsubscribe(self, event_name: str, callback: Callable[[Event], None] = None):
        """
        取消订阅

        Args:
            event_name: 事件名称
            callback: 回调函数（如果为None则取消所有订阅）
        """
        with self._lock:
            if event_name not in self._subscriptions:
                return

            if callback:
                self._subscriptions[event_name] = [
                    s for s in self._subscriptions[event_name]
                    if s.callback != callback
                ]
            else:
                self._subscriptions[event_name] = []

    def publish(self, event_name: str, data: Dict[str, Any] = None,
                priority: EventPriority = EventPriority.NORMAL,
                source: str = ""):
        """
        发布事件

        Args:
            event_name: 事件名称
            data: 事件数据
            priority: 优先级
            source: 事件来源
        """
        event = Event(
            name=event_name,
            data=data or {},
            priority=priority,
            source=source
        )

        with self._lock:
            matched_subscriptions = []

            for sub_name, subscriptions in self._subscriptions.items():
                if self._match_pattern(sub_name, event_name):
                    matched_subscriptions.extend(subscriptions)

            matched_subscriptions.sort(
                key=lambda s: s.priority.value,
                reverse=True
            )

            for subscription in matched_subscriptions:
                if subscription.filter and not subscription.filter(event):
                    continue

                if subscription.once:
                    self._subscriptions[sub_name] = [
                        s for s in self._subscriptions.get(sub_name, [])
                        if s.callback != subscription.callback
                    ]

                if subscription.async_mode:
                    self._enqueue_async(event, subscription)
                else:
                    try:
                        subscription.callback(event)
                    except Exception as e:
                        pass

    def publish_async(self, event_name: str, data: Dict[str, Any] = None,
                      priority: EventPriority = EventPriority.NORMAL,
                      source: str = ""):
        """
        异步发布事件

        Args:
            event_name: 事件名称
            data: 事件数据
            priority: 优先级
            source: 事件来源
        """
        event = Event(
            name=event_name,
            data=data or {},
            priority=priority,
            source=source
        )

        with self._lock:
            matched_subscriptions = []

            for sub_name, subscriptions in self._subscriptions.items():
                if self._match_pattern(sub_name, event_name):
                    matched_subscriptions.extend(subscriptions)

            matched_subscriptions.sort(
                key=lambda s: s.priority.value,
                reverse=True
            )

            for subscription in matched_subscriptions:
                if subscription.filter and not subscription.filter(event):
                    continue

                if subscription.once:
                    self._subscriptions[sub_name] = [
                        s for s in self._subscriptions.get(sub_name, [])
                        if s.callback != subscription.callback
                    ]

                self._enqueue_async(event, subscription)

    def _match_pattern(self, pattern: str, event_name: str) -> bool:
        """
        匹配事件名称模式（支持通配符 *）

        Args:
            pattern: 模式（如 "automation.*"）
            event_name: 事件名称

        Returns:
            是否匹配
        """
        if pattern == "*":
            return True

        if "*" not in pattern:
            return pattern == event_name

        parts = pattern.split("*")
        if parts[0] and not event_name.startswith(parts[0]):
            return False
        if parts[-1] and not event_name.endswith(parts[-1]):
            return False

        return True

    def _enqueue_async(self, event: Event, subscription: Subscription):
        """将事件加入异步队列"""
        with self._queue_lock:
            if len(self._async_queue) >= self._max_queue_size:
                self._async_queue.pop(0)

            self._async_queue.append((event, subscription))

    def _worker_loop(self):
        """异步工作线程循环"""
        while self._running:
            with self._queue_lock:
                if self._async_queue:
                    event, subscription = self._async_queue.pop(0)
                else:
                    event, subscription = None, None

            if event and subscription:
                try:
                    subscription.callback(event)
                except Exception:
                    pass

            time.sleep(0.001)

    def get_subscriptions(self, event_name: str = None) -> Dict[str, List[Subscription]]:
        """
        获取订阅信息

        Args:
            event_name: 事件名称（可选，为None时返回所有）

        Returns:
            订阅信息
        """
        with self._lock:
            if event_name:
                return {event_name: self._subscriptions.get(event_name, [])}
            return dict(self._subscriptions)

    def get_queue_size(self) -> int:
        """获取异步队列大小"""
        with self._queue_lock:
            return len(self._async_queue)

    def clear_queue(self):
        """清空异步队列"""
        with self._queue_lock:
            self._async_queue.clear()


from core.utils.singleton import get_singleton_factory

# 使用单例工厂创建获取函数
get_event_bus = get_singleton_factory(EventBus)

# 为单例函数添加启动逻辑
_original_get_event_bus = get_event_bus


def get_event_bus_with_start() -> EventBus:
    """获取事件总线单例并自动启动"""
    bus = _original_get_event_bus()
    if not bus._running:
        bus.start()
    return bus

get_event_bus = get_event_bus_with_start


class EventNames:
    """预定义事件名称常量"""
    AUTOMATION_STARTED = "automation.started"
    AUTOMATION_STOPPED = "automation.stopped"
    AUTOMATION_PAUSED = "automation.paused"
    AUTOMATION_RESUMED = "automation.resumed"
    AUTOMATION_ACTION_EXECUTED = "automation.action_executed"
    AUTOMATION_ERROR = "automation.error"

    RECORDING_STARTED = "recording.started"
    RECORDING_STOPPED = "recording.stopped"
    RECORDING_ACTION_RECORDED = "recording.action_recorded"

    HOTKEY_PRESSED = "hotkey.pressed"
    HOTKEY_REGISTERED = "hotkey.registered"
    HOTKEY_UNREGISTERED = "hotkey.unregistered"

    WINDOW_ACTIVATED = "window.activated"
    WINDOW_DEACTIVATED = "window.deactivated"
    WINDOW_CLOSED = "window.closed"

    IMAGE_FOUND = "image.found"
    IMAGE_NOT_FOUND = "image.not_found"
    COLOR_FOUND = "color.found"

    OCR_COMPLETED = "ocr.completed"
    AI_DETECTION_COMPLETED = "ai.detection_completed"

    PLUGIN_LOADED = "plugin.loaded"
    PLUGIN_UNLOADED = "plugin.unloaded"
    PLUGIN_ERROR = "plugin.error"

    CONFIG_CHANGED = "config.changed"

    SCRIPT_LOADED = "script.loaded"
    SCRIPT_SAVED = "script.saved"
    SCRIPT_RUNNING = "script.running"
    SCRIPT_COMPLETED = "script.completed"
    SCRIPT_ERROR = "script.error"

    APP_STARTED = "app.started"
    APP_CLOSING = "app.closing"


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="事件总线测试工具")
    parser.add_argument("--publish", help="发布事件")
    parser.add_argument("--subscribe", action="store_true", help="订阅测试事件")
    parser.add_argument("--async-test", action="store_true", help="测试异步事件")
    args = parser.parse_args()

    bus = get_event_bus()

    if args.subscribe:
        def on_test(event: Event):
            print(f"收到事件: {event.name}, 数据: {event.data}, 来源: {event.source}")

        def on_automation(event: Event):
            print(f"自动化事件: {event.name}, 数据: {event.data}")

        bus.subscribe("test.event", on_test)
        bus.subscribe("automation.*", on_automation)

        print("已订阅事件，按 Ctrl+C 退出")
        try:
            import time
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            print("退出订阅")

    elif args.publish:
        event_name = args.publish
        bus.publish(event_name, {"key": "value", "number": 42}, source="test")
        print(f"已发布事件: {event_name}")

    elif args.async_test:
        def on_async_event(event: Event):
            print(f"异步事件处理: {event.name}, 线程: {threading.current_thread().name}")
            time.sleep(0.1)

        bus.subscribe("async.test", on_async_event, async_mode=True)

        for i in range(10):
            bus.publish("async.test", {"index": i}, source="test")
            print(f"已发布异步事件 {i}")

        time.sleep(1)
        print("异步测试完成")