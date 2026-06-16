"""
多线程管理模块
支持多脚本并行执行、线程间通信
"""

import threading
import time
from typing import Any, Callable, Dict, List, Optional, Tuple


class ScriptThread:
    """
    脚本线程封装类。
    包装 Python threading.Thread，提供统一的启动/停止/状态查询接口。
    """

    def __init__(
        self,
        thread_id: int,
        name: str,
        target: Callable,
        args: Tuple[Any, ...] = (),
        kwargs: Optional[Dict[str, Any]] = None,
    ):
        self.thread_id: int = thread_id
        self.name: str = name
        self.target: Callable = target
        self.args: Tuple[Any, ...] = args
        self.kwargs: Dict[str, Any] = kwargs if kwargs is not None else {}
        self.is_running: bool = False

        self._stop_event = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._lock = threading.Lock()

    def _wrapper(self) -> None:
        """线程目标包装器，管理运行状态并捕获异常。"""
        with self._lock:
            self.is_running = True
        try:
            self.target(*self.args, **self.kwargs)
        except Exception as exc:
            print(f"[ScriptThread-{self.thread_id}] 执行异常: {exc}")
        finally:
            with self._lock:
                self.is_running = False

    def start(self) -> bool:
        """启动线程。"""
        with self._lock:
            if self.is_running or (self._thread is not None and self._thread.is_alive()):
                print(f"[ScriptThread-{self.thread_id}] 线程已在运行")
                return False
            self._stop_event.clear()
            self._thread = threading.Thread(
                target=self._wrapper,
                name=self.name,
                daemon=True,
            )
            self._thread.start()
            return True

    def stop(self) -> bool:
        """
        请求停止线程（通过设置停止事件）。
        目标函数需要自行检查 stop_event 以实现协作式终止。
        """
        with self._lock:
            if not self.is_running or self._thread is None:
                return False
            self._stop_event.set()
            return True

    def join(self, timeout: Optional[float] = None) -> bool:
        """等待线程结束。"""
        with self._lock:
            t = self._thread
        if t is None:
            return False
        t.join(timeout=timeout)
        return not t.is_alive()

    @property
    def stop_event(self) -> threading.Event:
        """获取停止事件，供目标函数检查是否需要终止。"""
        return self._stop_event

    def is_alive(self) -> bool:
        """判断线程是否仍在运行。"""
        with self._lock:
            t = self._thread
        return t.is_alive() if t is not None else False

    def to_dict(self) -> Dict[str, Any]:
        """返回线程信息的字典表示。"""
        return {
            "thread_id": self.thread_id,
            "name": self.name,
            "is_running": self.is_running,
            "is_alive": self.is_alive(),
            "daemon": True,
        }


class ThreadManager:
    """
    线程管理器（单例）。
    统一管理所有 ScriptThread 实例，提供创建、停止、查询等功能。
    """

    _instance: Optional["ThreadManager"] = None
    _instance_lock = threading.Lock()

    def __new__(cls) -> "ThreadManager":
        if cls._instance is None:
            with cls._instance_lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self):
        # 避免重复初始化
        if hasattr(self, "_initialized") and self._initialized:
            return
        self._initialized = True

        self._threads: Dict[int, ScriptThread] = {}
        self._lock = threading.Lock()
        self._next_id: int = 1

    def start_thread(
        self,
        name: str,
        target: Callable,
        args: Tuple[Any, ...] = (),
        kwargs: Optional[Dict[str, Any]] = None,
    ) -> int:
        """
        创建并启动新线程，返回线程 ID。
        """
        with self._lock:
            thread_id = self._next_id
            self._next_id += 1

        st = ScriptThread(
            thread_id=thread_id,
            name=name,
            target=target,
            args=args,
            kwargs=kwargs,
        )
        with self._lock:
            self._threads[thread_id] = st

        if not st.start():
            with self._lock:
                self._threads.pop(thread_id, None)
            raise RuntimeError(f"线程 {name} (ID={thread_id}) 启动失败")

        return thread_id

    def stop_thread(self, thread_id: int) -> bool:
        """
        停止指定线程（发送停止信号）。
        如果线程仍在运行，等待最多 2 秒后强制清理。
        """
        with self._lock:
            st = self._threads.get(thread_id)
        if st is None:
            print(f"[ThreadManager] 线程 ID={thread_id} 不存在")
            return False

        ok = st.stop()
        if ok:
            # 等待线程自然结束
            st.join(timeout=2.0)

        with self._lock:
            if st in self._threads.values():
                self._threads.pop(thread_id, None)
        return ok

    def stop_all_threads(self) -> None:
        """停止所有管理的线程。"""
        with self._lock:
            ids = list(self._threads.keys())

        for tid in ids:
            self.stop_thread(tid)

        with self._lock:
            self._threads.clear()

    def get_thread(self, thread_id: int) -> Optional[ScriptThread]:
        """获取指定线程对象。"""
        with self._lock:
            return self._threads.get(thread_id)

    def list_threads(self) -> List[Dict[str, Any]]:
        """返回所有线程信息列表。"""
        with self._lock:
            return [st.to_dict() for st in self._threads.values()]

    def is_thread_running(self, thread_id: int) -> bool:
        """判断指定线程是否正在运行。"""
        with self._lock:
            st = self._threads.get(thread_id)
        return st.is_running if st is not None else False

    def cleanup_finished(self) -> None:
        """清理已结束的非运行线程记录。"""
        with self._lock:
            finished = [
                tid for tid, st in self._threads.items() if not st.is_alive() and not st.is_running
            ]
            for tid in finished:
                self._threads.pop(tid, None)


class SharedVariable:
    """
    线程间共享变量类。
    提供线程安全的键值存储，用于脚本间的数据交换。
    """

    _instance: Optional["SharedVariable"] = None
    _instance_lock = threading.Lock()

    def __new__(cls) -> "SharedVariable":
        if cls._instance is None:
            with cls._instance_lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self):
        if hasattr(self, "_initialized") and self._initialized:
            return
        self._initialized = True

        self._vars: Dict[str, Any] = {}
        self._lock = threading.Lock()

    def set(self, name: str, value: Any) -> None:
        """设置变量值。"""
        with self._lock:
            self._vars[name] = value

    def get(self, name: str, default: Any = None) -> Any:
        """获取变量值，不存在返回 default。"""
        with self._lock:
            return self._vars.get(name, default)

    def delete(self, name: str) -> bool:
        """删除变量，成功返回 True。"""
        with self._lock:
            if name in self._vars:
                del self._vars[name]
                return True
            return False

    def clear(self) -> None:
        """清空所有变量。"""
        with self._lock:
            self._vars.clear()

    def list_vars(self) -> List[str]:
        """返回所有变量名列表。"""
        with self._lock:
            return list(self._vars.keys())

    def to_dict(self) -> Dict[str, Any]:
        """返回变量的快照字典。"""
        with self._lock:
            return dict(self._vars)


# ------------------------------------------------------------------
# 全局实例获取函数
# ------------------------------------------------------------------
_thread_manager_instance: Optional[ThreadManager] = None
_shared_vars_instance: Optional[SharedVariable] = None
_init_lock = threading.Lock()


def get_thread_manager() -> ThreadManager:
    """获取 ThreadManager 全局单例。"""
    global _thread_manager_instance
    if _thread_manager_instance is None:
        with _init_lock:
            if _thread_manager_instance is None:
                _thread_manager_instance = ThreadManager()
    return _thread_manager_instance


def get_shared_vars() -> SharedVariable:
    """获取 SharedVariable 全局单例。"""
    global _shared_vars_instance
    if _shared_vars_instance is None:
        with _init_lock:
            if _shared_vars_instance is None:
                _shared_vars_instance = SharedVariable()
    return _shared_vars_instance
