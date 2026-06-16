"""
自动化引擎核心模块
负责键盘鼠标模拟、脚本执行、录制等功能
"""
import time
import threading
import json
from typing import List, Dict, Callable, Optional
from enum import Enum, auto
from dataclasses import dataclass, asdict

try:
    import pyautogui
    PYAUTOGUI_AVAILABLE = True
except ImportError:
    PYAUTOGUI_AVAILABLE = False

try:
    from pynput import mouse, keyboard
    from pynput.mouse import Button as MouseButton
    from pynput.keyboard import Key, KeyCode
    PYNPUT_AVAILABLE = True
except ImportError:
    PYNPUT_AVAILABLE = False
    MouseButton = None
    Key = None
    KeyCode = None


class ActionType(Enum):
    """操作类型枚举"""
    MOUSE_CLICK = "mouse_click"
    MOUSE_MOVE = "mouse_move"
    MOUSE_SCROLL = "mouse_scroll"
    KEY_PRESS = "key_press"
    KEY_DOWN = "key_down"
    KEY_UP = "key_up"
    DELAY = "delay"
    SCREENSHOT = "screenshot"
    FIND_IMAGE = "find_image"


@dataclass
class Action:
    """动作数据类"""
    action_type: str
    timestamp: float
    params: Dict
    
    def to_dict(self) -> Dict:
        return {
            "action_type": self.action_type,
            "timestamp": self.timestamp,
            "params": self.params
        }
    
    @classmethod
    def from_dict(cls, data: Dict) -> "Action":
        return cls(
            action_type=data["action_type"],
            timestamp=data["timestamp"],
            params=data["params"]
        )


class ScriptRecorder:
    """脚本录制器"""
    
    def __init__(self):
        self.actions: List[Action] = []
        self.is_recording = False
        self.start_time = 0
        self._mouse_listener = None
        self._keyboard_listener = None
        self._lock = threading.Lock()
        
    def start_recording(self):
        """开始录制"""
        if not PYNPUT_AVAILABLE:
            print("警告: pynput 模块未安装，录制功能不可用")
            return
        
        if self.is_recording:
            return
        
        self.actions = []
        self.is_recording = True
        self.start_time = time.time()
        
        # 启动鼠标监听
        self._mouse_listener = mouse.Listener(
            on_move=self._on_mouse_move,
            on_click=self._on_mouse_click,
            on_scroll=self._on_mouse_scroll
        )
        self._mouse_listener.start()
        
        # 启动键盘监听
        self._keyboard_listener = keyboard.Listener(
            on_press=self._on_key_press,
            on_release=self._on_key_release
        )
        self._keyboard_listener.start()
    
    def stop_recording(self) -> List[Action]:
        """停止录制并返回录制的动作列表"""
        if not self.is_recording:
            return self.actions
        
        self.is_recording = False
        
        if self._mouse_listener:
            self._mouse_listener.stop()
            self._mouse_listener = None
        
        if self._keyboard_listener:
            self._keyboard_listener.stop()
            self._keyboard_listener = None
        
        return self.actions
    
    def _add_action(self, action_type: ActionType, params: Dict):
        """添加动作"""
        with self._lock:
            action = Action(
                action_type=action_type.value,
                timestamp=time.time() - self.start_time,
                params=params
            )
            self.actions.append(action)
    
    def _on_mouse_move(self, x, y):
        """鼠标移动回调"""
        if not self.is_recording:
            return
        # 限制移动事件的频率，避免过多数据
        if self.actions and self.actions[-1].action_type == ActionType.MOUSE_MOVE.value:
            if time.time() - self.start_time - self.actions[-1].timestamp < 0.05:
                return
        self._add_action(ActionType.MOUSE_MOVE, {"x": x, "y": y})
    
    def _on_mouse_click(self, x, y, button, pressed):
        """鼠标点击回调"""
        if not self.is_recording:
            return
        button_name = "left" if button == MouseButton.left else "right" if button == MouseButton.right else "middle"
        self._add_action(ActionType.MOUSE_CLICK, {
            "x": x, 
            "y": y, 
            "button": button_name, 
            "pressed": pressed
        })
    
    def _on_mouse_scroll(self, x, y, dx, dy):
        """鼠标滚动回调"""
        if not self.is_recording:
            return
        self._add_action(ActionType.MOUSE_SCROLL, {"x": x, "y": y, "dx": dx, "dy": dy})
    
    def _on_key_press(self, key):
        """按键按下回调"""
        if not self.is_recording:
            return
        key_str = self._key_to_string(key)
        self._add_action(ActionType.KEY_DOWN, {"key": key_str})
    
    def _on_key_release(self, key):
        """按键释放回调"""
        if not self.is_recording:
            return
        key_str = self._key_to_string(key)
        self._add_action(ActionType.KEY_UP, {"key": key_str})
    
    @staticmethod
    def _key_to_string(key) -> str:
        """将按键转换为字符串"""
        if isinstance(key, KeyCode):
            if key.char:
                return key.char
            vk_map = {
                8: 'backspace', 9: 'tab', 13: 'enter', 16: 'shift', 17: 'ctrl',
                18: 'alt', 20: 'capslock', 27: 'esc', 32: 'space', 37: 'left',
                38: 'up', 39: 'right', 40: 'down', 46: 'delete', 144: 'numlock',
                145: 'scrolllock', 192: '`', 219: '[', 220: '\\', 221: ']',
                222: "'", 112: 'f1', 113: 'f2', 114: 'f3', 115: 'f4', 116: 'f5',
                117: 'f6', 118: 'f7', 119: 'f8', 120: 'f9', 121: 'f10', 122: 'f11',
                123: 'f12'
            }
            return vk_map.get(key.vk, str(key.vk))
        return str(key).replace("Key.", "")


class ScriptPlayer:
    """脚本播放器"""
    
    def __init__(self):
        self.is_playing = False
        self.is_paused = False
        self._thread = None
        self._stop_event = threading.Event()
        self._pause_event = threading.Event()
        self._pause_event.set()  # 默认不暂停
        self.on_action_start: Optional[Callable] = None
        self.on_action_end: Optional[Callable] = None
        self.on_script_end: Optional[Callable] = None
        
    def play(self, actions: List[Action], repeat: int = 1, speed: float = 1.0):
        """播放脚本"""
        if self.is_playing:
            return
        
        self.is_playing = True
        self.is_paused = False
        self._stop_event.clear()
        self._pause_event.set()
        
        self._thread = threading.Thread(
            target=self._play_loop,
            args=(actions, repeat, speed)
        )
        self._thread.start()
    
    def _play_loop(self, actions: List[Action], repeat: int, speed: float):
        """播放循环"""
        try:
            for _ in range(repeat):
                if self._stop_event.is_set():
                    break
                
                last_timestamp = 0
                for i, action in enumerate(actions):
                    if self._stop_event.is_set():
                        break
                    
                    # 等待暂停恢复
                    self._pause_event.wait()
                    
                    # 计算延迟
                    delay = (action.timestamp - last_timestamp) / speed
                    if delay > 0:
                        time.sleep(delay)
                    last_timestamp = action.timestamp
                    
                    # 执行动作
                    if self.on_action_start:
                        self.on_action_start(i, action)
                    
                    self._execute_action(action)
                    
                    if self.on_action_end:
                        self.on_action_end(i, action)
        finally:
            self.is_playing = False
            if self.on_script_end:
                self.on_script_end()
    
    def _execute_action(self, action: Action):
        """执行单个动作"""
        if not PYAUTOGUI_AVAILABLE:
            return
        
        try:
            action_type = action.action_type
            params = action.params
            
            if action_type == ActionType.MOUSE_CLICK.value:
                self._handle_mouse_click(params)
            elif action_type == ActionType.MOUSE_MOVE.value:
                self._handle_mouse_move(params)
            elif action_type == ActionType.MOUSE_SCROLL.value:
                self._handle_mouse_scroll(params)
            elif action_type == ActionType.KEY_DOWN.value:
                self._handle_key_down(params)
            elif action_type == ActionType.KEY_UP.value:
                self._handle_key_up(params)
            elif action_type == ActionType.DELAY.value:
                time.sleep(params.get("seconds", 0))
        except Exception as e:
            print(f"执行动作失败: {e}")
    
    def _handle_mouse_click(self, params: Dict):
        """处理鼠标点击"""
        x, y = params["x"], params["y"]
        button = params["button"]
        pressed = params["pressed"]
        
        if pressed:
            pyautogui.mouseDown(x, y, button=button)
        else:
            pyautogui.mouseUp(x, y, button=button)
    
    def _handle_mouse_move(self, params: Dict):
        """处理鼠标移动"""
        pyautogui.moveTo(params["x"], params["y"])
    
    def _handle_mouse_scroll(self, params: Dict):
        """处理鼠标滚动"""
        pyautogui.scroll(params["dy"], params["x"], params["y"])
    
    def _handle_key_down(self, params: Dict):
        """处理按键按下"""
        key = params["key"]
        try:
            pyautogui.keyDown(key)
        except Exception as e:
            print(f"按键按下失败 ({key}): {e}")
    
    def _handle_key_up(self, params: Dict):
        """处理按键释放"""
        key = params["key"]
        try:
            pyautogui.keyUp(key)
        except Exception as e:
            print(f"按键释放失败 ({key}): {e}")
    
    def pause(self):
        """暂停播放"""
        if self.is_playing and not self.is_paused:
            self.is_paused = True
            self._pause_event.clear()
    
    def resume(self):
        """恢复播放"""
        if self.is_playing and self.is_paused:
            self.is_paused = False
            self._pause_event.set()
    
    def stop(self):
        """停止播放"""
        if self.is_playing:
            self._stop_event.set()
            self._pause_event.set()
            if self._thread and self._thread.is_alive():
                self._thread.join(timeout=2)
            self.is_playing = False
            self.is_paused = False


class ScriptManager:
    """脚本管理器"""
    
    def __init__(self):
        self.scripts: Dict[str, List[Action]] = {}
        self.recorder = ScriptRecorder()
        self.player = ScriptPlayer()
    
    def save_script(self, name: str, actions: List[Action], filepath: str):
        """保存脚本到文件"""
        data = {
            "name": name,
            "actions": [action.to_dict() for action in actions]
        }
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    
    def load_script(self, filepath: str):
        """从文件加载脚本"""
        with open(filepath, "r", encoding="utf-8") as f:
            data = json.load(f)
        
        name = data.get("name", "未命名脚本")
        actions = [Action.from_dict(a) for a in data.get("actions", [])]
        return name, actions
