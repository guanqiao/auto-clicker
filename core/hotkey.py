"""
全局热键模块
支持全局快捷键监听
"""
import threading
from typing import Callable, Dict, Optional

try:
    import keyboard
    KEYBOARD_AVAILABLE = True
except ImportError:
    KEYBOARD_AVAILABLE = False


class GlobalHotkeyManager:
    """全局热键管理器"""
    
    def __init__(self):
        self._hotkeys: Dict[str, Callable] = {}
        self._is_listening = False
        self._listener_thread: Optional[threading.Thread] = None
        self._lock = threading.Lock()
    
    def register_hotkey(self, key: str, callback: Callable):
        """
        注册全局热键
        
        Args:
            key: 热键字符串，如 'f7', 'ctrl+f8' 等
            callback: 按下热键时的回调函数
        """
        if not KEYBOARD_AVAILABLE:
            print("警告: keyboard 模块未安装，全局热键功能不可用")
            return
        
        with self._lock:
            # 如果已存在相同热键，先移除
            if key in self._hotkeys:
                self._unregister_key(key)
            
            self._hotkeys[key] = callback
            
            # 如果正在监听，直接注册
            if self._is_listening:
                keyboard.add_hotkey(key, callback)
    
    def unregister_hotkey(self, key: str):
        """注销全局热键"""
        if not KEYBOARD_AVAILABLE:
            return
        
        with self._lock:
            if key in self._hotkeys:
                self._unregister_key(key)
                del self._hotkeys[key]
    
    def _unregister_key(self, key: str):
        """内部注销热键"""
        try:
            keyboard.remove_hotkey(key)
        except Exception:
            pass
    
    def start_listening(self):
        """开始监听热键"""
        if not KEYBOARD_AVAILABLE:
            print("警告: keyboard 模块未安装，无法启动热键监听")
            return
        
        with self._lock:
            if self._is_listening:
                return
            
            try:
                for key, callback in self._hotkeys.items():
                    try:
                        keyboard.add_hotkey(key, callback)
                    except Exception as e:
                        print(f"注册热键 {key} 失败: {e}")
                
                self._is_listening = True
            except Exception as e:
                print(f"启动热键监听失败: {e}")
                # 清理已注册的热键
                for key in list(self._hotkeys.keys()):
                    self._unregister_key(key)
    
    def stop_listening(self):
        """停止监听热键"""
        if not KEYBOARD_AVAILABLE:
            return
        
        with self._lock:
            if not self._is_listening:
                return
            
            # 注销所有热键
            for key in list(self._hotkeys.keys()):
                self._unregister_key(key)
            
            self._is_listening = False
    
    def clear(self):
        """清除所有热键"""
        self.stop_listening()
        with self._lock:
            self._hotkeys.clear()
    
    def is_listening(self) -> bool:
        """是否正在监听"""
        return self._is_listening


# 单例实例
_hotkey_manager: Optional[GlobalHotkeyManager] = None


def get_hotkey_manager() -> GlobalHotkeyManager:
    """获取全局热键管理器实例"""
    global _hotkey_manager
    if _hotkey_manager is None:
        _hotkey_manager = GlobalHotkeyManager()
    return _hotkey_manager
