"""
智能录制模块
录制时自动识别 UI 元素，生成语义化脚本
"""

import time
import threading
from typing import List, Dict, Optional, Tuple, Any
from dataclasses import dataclass, field

# 导入基础录制类
try:
    from .automation import ScriptRecorder, Action, ActionType
except ImportError:
    from automation import ScriptRecorder, Action, ActionType

# 导入 AI 检测器
try:
    from .ai_detector import AiDetector, DEFAULT_UI_CLASSES
except ImportError:
    from ai_detector import AiDetector, DEFAULT_UI_CLASSES

# 尝试导入 pyautogui
try:
    import pyautogui
    PYAUTOGUI_AVAILABLE = True
except ImportError:
    PYAUTOGUI_AVAILABLE = False
    pyautogui = None

# 尝试导入 PIL
try:
    from PIL import ImageGrab
    PIL_AVAILABLE = True
except ImportError:
    PIL_AVAILABLE = False
    ImageGrab = None


@dataclass
class SemanticAction:
    """语义化动作数据类"""
    action_type: str       # 语义动作类型，如 "click_button", "input_text"
    original_action: Action  # 原始动作
    element_type: str = ""   # UI 元素类型
    element_label: str = ""  # UI 元素标签/文本
    params: Dict[str, Any] = field(default_factory=dict)
    timestamp: float = 0.0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "action_type": self.action_type,
            "element_type": self.element_type,
            "element_label": self.element_label,
            "params": self.params,
            "timestamp": self.timestamp,
            "original": self.original_action.to_dict(),
        }


class SmartRecorder(ScriptRecorder):
    """
    智能录制器
    继承 ScriptRecorder，在录制过程中使用 AI 识别 UI 元素，
    生成语义化、人类可读的脚本。
    """

    # 语义化动作类型映射
    SEMANTIC_CLICK_BUTTON = "click_button"
    SEMANTIC_CLICK_LINK = "click_link"
    SEMANTIC_CLICK_ICON = "click_icon"
    SEMANTIC_INPUT_TEXT = "input_text"
    SEMANTIC_SELECT_DROPDOWN = "select_dropdown"
    SEMANTIC_CHECK_CHECKBOX = "check_checkbox"
    SEMANTIC_SELECT_RADIO = "select_radio"
    SEMANTIC_SCROLL = "scroll"
    SEMANTIC_DELAY = "delay"
    SEMANTIC_MOUSE_MOVE = "mouse_move"

    def __init__(self, model_path: str = None, ai_confidence: float = 0.5,
                 detect_interval: float = 0.3, detect_region_size: int = 120):
        """
        初始化智能录制器

        Args:
            model_path: AI 模型路径，None 表示不启用 AI 检测
            ai_confidence: AI 检测置信度阈值
            detect_interval: AI 检测间隔（秒）
            detect_region_size: 检测区域大小（以鼠标为中心的正方形边长）
        """
        super().__init__()

        # AI 检测器
        self._ai_detector: Optional[AiDetector] = None
        self._ai_enabled = False
        self._detect_interval = detect_interval
        self._detect_region_size = detect_region_size

        # 检测线程
        self._detect_thread: Optional[threading.Thread] = None
        self._detect_stop_event = threading.Event()
        self._last_detected_elements: List[Dict[str, Any]] = []
        self._elements_lock = threading.Lock()

        # 语义化动作缓存
        self._semantic_actions: List[SemanticAction] = []
        self._semantic_lock = threading.Lock()

        # 键盘输入缓冲区（用于合并连续按键）
        self._key_buffer: List[str] = []
        self._key_buffer_start_time: float = 0.0
        self._key_buffer_timeout: float = 1.0  # 按键合并超时时间

        # 初始化 AI 检测器
        if model_path:
            self._init_ai_detector(model_path, ai_confidence)
        else:
            # 尝试无模型初始化（用于检查依赖）
            self._ai_detector = AiDetector()
            if self._ai_detector.is_available():
                self._ai_enabled = True

    def _init_ai_detector(self, model_path: str, confidence: float):
        """初始化 AI 检测器"""
        try:
            self._ai_detector = AiDetector(model_path=model_path, confidence=confidence)
            if self._ai_detector.is_available():
                self._ai_enabled = True
                print(f"[SmartRecorder] AI 检测器已启用: {model_path}")
            else:
                print("[SmartRecorder] AI 模型加载失败，将降级为普通录制")
        except Exception as e:
            print(f"[SmartRecorder] AI 检测器初始化失败: {e}")
            self._ai_detector = None
            self._ai_enabled = False

    def start_smart_recording(self):
        """
        启动智能录制
        同时启动 AI 元素检测线程和基础录制功能
        """
        # 启动基础录制
        super().start_recording()

        if not self.is_recording:
            print("[SmartRecorder] 基础录制启动失败")
            return

        # 清空语义化动作缓存
        self._semantic_actions = []
        self._key_buffer = []

        # 启动 AI 检测线程
        if self._ai_enabled and self._ai_detector is not None:
            self._detect_stop_event.clear()
            self._detect_thread = threading.Thread(
                target=self._ai_detect_loop,
                daemon=True
            )
            self._detect_thread.start()
            print("[SmartRecorder] AI 检测线程已启动")
        else:
            print("[SmartRecorder] AI 检测未启用，使用普通录制模式")

    def stop_smart_recording(self) -> List[SemanticAction]:
        """
        停止智能录制

        Returns:
            语义化动作列表
        """
        # 停止基础录制
        raw_actions = super().stop_recording()

        # 停止 AI 检测线程
        if self._detect_thread and self._detect_thread.is_alive():
            self._detect_stop_event.set()
            self._detect_thread.join(timeout=2.0)

        # 处理剩余的键盘输入缓冲区
        self._flush_key_buffer()

        # 如果 AI 未启用，直接从原始动作生成基础语义化动作
        if not self._ai_enabled or not self._semantic_actions:
            self._semantic_actions = self._generate_basic_semantic_actions(raw_actions)

        # 智能合并动作
        merged = self._smart_merge_actions(self._semantic_actions)

        print(f"[SmartRecorder] 录制完成，原始动作: {len(raw_actions)}, 语义化动作: {len(merged)}")
        return merged

    def _ai_detect_loop(self):
        """AI 元素检测循环（在独立线程中运行）"""
        while not self._detect_stop_event.is_set():
            try:
                if not PYAUTOGUI_AVAILABLE:
                    time.sleep(self._detect_interval)
                    continue

                # 获取当前鼠标位置
                x, y = pyautogui.position()

                # 定义检测区域（以鼠标为中心）
                half_size = self._detect_region_size // 2
                region = (
                    max(0, x - half_size),
                    max(0, y - half_size),
                    x + half_size,
                    y + half_size
                )

                # 执行检测
                elements = self._ai_detector.detect_screen(region=region)

                # 更新检测结果
                with self._elements_lock:
                    self._last_detected_elements = elements

            except Exception as e:
                print(f"[SmartRecorder] AI 检测循环异常: {e}")

            # 等待下一次检测
            self._detect_stop_event.wait(self._detect_interval)

    def _detect_element_at(self, x: int, y: int) -> Optional[Dict[str, Any]]:
        """
        识别鼠标位置附近的 UI 元素

        Args:
            x: 鼠标 X 坐标
            y: 鼠标 Y 坐标

        Returns:
            元素信息字典 {type, label, bounds, confidence}，未找到返回 None
        """
        if not self._ai_enabled:
            return None

        with self._elements_lock:
            elements = self._last_detected_elements.copy()

        if not elements:
            # 如果没有缓存的检测结果，尝试实时检测
            if self._ai_detector is not None and self._ai_detector.is_available():
                half_size = self._detect_region_size // 2
                region = (
                    max(0, x - half_size),
                    max(0, y - half_size),
                    x + half_size,
                    y + half_size
                )
                try:
                    elements = self._ai_detector.detect_screen(region=region)
                except Exception:
                    elements = []

        # 查找包含鼠标位置且置信度最高的元素
        best_element = None
        best_confidence = 0.0

        for elem in elements:
            x1, y1, x2, y2 = elem["bbox"]
            if x1 <= x <= x2 and y1 <= y <= y2:
                if elem["confidence"] > best_confidence:
                    best_confidence = elem["confidence"]
                    best_element = elem

        if best_element:
            return {
                "type": best_element["class"],
                "label": best_element["class"],
                "bounds": best_element["bbox"],
                "confidence": best_element["confidence"],
                "center": best_element["center"],
            }

        return None

    def _generate_semantic_action(self, action: Action,
                                  element: Optional[Dict[str, Any]] = None) -> SemanticAction:
        """
        将原始动作转换为语义化动作

        Args:
            action: 原始动作
            element: 检测到的 UI 元素信息

        Returns:
            语义化动作
        """
        action_type = action.action_type
        params = action.params
        timestamp = action.timestamp

        # 默认语义化动作
        semantic = SemanticAction(
            action_type=action_type,
            original_action=action,
            timestamp=timestamp,
            params=params.copy(),
        )

        if action_type == ActionType.MOUSE_CLICK.value:
            x = params.get("x", 0)
            y = params.get("y", 0)
            button = params.get("button", "left")
            pressed = params.get("pressed", True)

            if not pressed:
                # 只处理按下事件，释放事件忽略
                semantic.action_type = "mouse_release"
                return semantic

            if element:
                elem_type = element.get("type", "")
                elem_label = element.get("label", "")

                if elem_type == "button":
                    semantic.action_type = self.SEMANTIC_CLICK_BUTTON
                    semantic.element_type = "button"
                    semantic.element_label = elem_label
                    semantic.params = {"x": x, "y": y, "button": button, "label": elem_label}
                elif elem_type == "link":
                    semantic.action_type = self.SEMANTIC_CLICK_LINK
                    semantic.element_type = "link"
                    semantic.element_label = elem_label
                    semantic.params = {"x": x, "y": y, "button": button, "text": elem_label}
                elif elem_type == "icon":
                    semantic.action_type = self.SEMANTIC_CLICK_ICON
                    semantic.element_type = "icon"
                    semantic.element_label = elem_label
                    semantic.params = {"x": x, "y": y, "button": button, "name": elem_label}
                elif elem_type == "checkbox":
                    semantic.action_type = self.SEMANTIC_CHECK_CHECKBOX
                    semantic.element_type = "checkbox"
                    semantic.element_label = elem_label
                    semantic.params = {"x": x, "y": y, "label": elem_label}
                elif elem_type == "radio":
                    semantic.action_type = self.SEMANTIC_SELECT_RADIO
                    semantic.element_type = "radio"
                    semantic.element_label = elem_label
                    semantic.params = {"x": x, "y": y, "label": elem_label}
                elif elem_type == "dropdown":
                    semantic.action_type = self.SEMANTIC_SELECT_DROPDOWN
                    semantic.element_type = "dropdown"
                    semantic.element_label = elem_label
                    semantic.params = {"x": x, "y": y, "label": elem_label}
                else:
                    # 通用点击
                    semantic.action_type = self.SEMANTIC_CLICK_BUTTON
                    semantic.element_type = elem_type or "unknown"
                    semantic.element_label = elem_label
                    semantic.params = {"x": x, "y": y, "button": button, "label": elem_label}
            else:
                # 未识别到元素，使用坐标点击
                semantic.action_type = self.SEMANTIC_CLICK_BUTTON
                semantic.element_type = "unknown"
                semantic.element_label = f"({x}, {y})"
                semantic.params = {"x": x, "y": y, "button": button}

        elif action_type == ActionType.MOUSE_MOVE.value:
            x = params.get("x", 0)
            y = params.get("y", 0)
            semantic.action_type = self.SEMANTIC_MOUSE_MOVE
            semantic.params = {"x": x, "y": y}

        elif action_type == ActionType.MOUSE_SCROLL.value:
            dx = params.get("dx", 0)
            dy = params.get("dy", 0)
            semantic.action_type = self.SEMANTIC_SCROLL
            semantic.params = {"dx": dx, "dy": dy}

        elif action_type == ActionType.KEY_DOWN.value:
            key = params.get("key", "")
            semantic.action_type = "key_down"
            semantic.params = {"key": key}

        elif action_type == ActionType.KEY_UP.value:
            key = params.get("key", "")
            semantic.action_type = "key_up"
            semantic.params = {"key": key}

        elif action_type == ActionType.DELAY.value:
            seconds = params.get("seconds", 0)
            semantic.action_type = self.SEMANTIC_DELAY
            semantic.params = {"seconds": seconds}

        return semantic

    def _on_mouse_click(self, x, y, button, pressed):
        """重写鼠标点击回调，增加 AI 元素识别"""
        if not self.is_recording:
            return

        # 调用父类方法记录原始动作
        super()._on_mouse_click(x, y, button, pressed)

        # 获取最后一个原始动作
        if not self.actions:
            return

        raw_action = self.actions[-1]

        # 只处理按下事件
        if not pressed:
            return

        # 尝试识别元素
        element = None
        if self._ai_enabled:
            element = self._detect_element_at(x, y)

        # 生成语义化动作
        semantic = self._generate_semantic_action(raw_action, element)

        # 如果检测到输入框且之前有键盘输入，合并为 input_text
        if element and element.get("type") in ("textbox", "dropdown"):
            self._flush_key_buffer(element)
        else:
            # 普通点击，先刷新键盘缓冲区
            self._flush_key_buffer()
            with self._semantic_lock:
                self._semantic_actions.append(semantic)

    def _on_mouse_move(self, x, y):
        """重写鼠标移动回调"""
        if not self.is_recording:
            return

        # 调用父类方法
        super()._on_mouse_click = super()._on_mouse_click
        super()._on_mouse_move(x, y)

    def _on_key_press(self, key):
        """重写按键按下回调，合并连续输入"""
        if not self.is_recording:
            return

        # 调用父类方法记录原始动作
        super()._on_key_press(key)

        key_str = self._key_to_string(key)

        # 忽略控制键
        if key_str in ("ctrl", "alt", "shift", "lctrl", "rctrl", "lalt", "ralt",
                        "lshift", "rshift", "lwin", "rwin", "tab", "esc", "enter",
                        "return", "backspace", "delete", "home", "end", "up",
                        "down", "left", "right"):
            # 刷新之前的输入缓冲区
            self._flush_key_buffer()
            return

        # 添加到键盘缓冲区
        if not self._key_buffer:
            self._key_buffer_start_time = time.time()
        self._key_buffer.append(key_str)

    def _on_key_release(self, key):
        """重写按键释放回调"""
        if not self.is_recording:
            return

        super()._on_key_release(key)

        key_str = self._key_to_string(key)

        # 如果是回车键，刷新输入缓冲区
        if key_str in ("enter", "return"):
            self._flush_key_buffer()

    def _flush_key_buffer(self, target_element: Optional[Dict[str, Any]] = None):
        """
        刷新键盘输入缓冲区，生成 input_text 语义动作

        Args:
            target_element: 目标输入元素信息
        """
        if not self._key_buffer:
            return

        text = "".join(self._key_buffer)
        self._key_buffer = []

        if not text.strip():
            return

        # 创建语义化输入动作
        label = target_element.get("label", "") if target_element else ""
        elem_type = target_element.get("type", "") if target_element else ""

        semantic = SemanticAction(
            action_type=self.SEMANTIC_INPUT_TEXT,
            original_action=Action(
                action_type=ActionType.KEY_PRESS.value,
                timestamp=time.time() - self.start_time,
                params={"text": text}
            ),
            element_type=elem_type or "textbox",
            element_label=label or "输入框",
            params={"field_label": label or "输入框", "text": text},
            timestamp=time.time() - self.start_time,
        )

        with self._semantic_lock:
            self._semantic_actions.append(semantic)

    def _smart_merge_actions(self, actions: List[SemanticAction]) -> List[SemanticAction]:
        """
        智能合并动作

        合并规则:
            1. 连续鼠标移动只保留起点和终点
            2. 点击前的移动到点击动作中
            3. 多次键盘输入合并为 input_text

        Args:
            actions: 原始语义化动作列表

        Returns:
            合并后的动作列表
        """
        if not actions:
            return []

        merged: List[SemanticAction] = []
        move_buffer: List[SemanticAction] = []

        for action in actions:
            if action.action_type == self.SEMANTIC_MOUSE_MOVE:
                move_buffer.append(action)
            elif action.action_type in (
                self.SEMANTIC_CLICK_BUTTON,
                self.SEMANTIC_CLICK_LINK,
                self.SEMANTIC_CLICK_ICON,
                self.SEMANTIC_CHECK_CHECKBOX,
                self.SEMANTIC_SELECT_RADIO,
                self.SEMANTIC_SELECT_DROPDOWN,
            ):
                # 如果有前置移动，合并到点击中
                if move_buffer:
                    # 保留起点和终点
                    start = move_buffer[0]
                    end = move_buffer[-1]
                    action.params["move_from"] = {
                        "x": start.params.get("x", 0),
                        "y": start.params.get("y", 0)
                    }
                    action.params["move_to"] = {
                        "x": end.params.get("x", 0),
                        "y": end.params.get("y", 0)
                    }
                    move_buffer = []
                merged.append(action)
            elif action.action_type == self.SEMANTIC_INPUT_TEXT:
                # 合并连续的 input_text
                if merged and merged[-1].action_type == self.SEMANTIC_INPUT_TEXT:
                    prev = merged[-1]
                    if prev.element_label == action.element_label:
                        prev.params["text"] += action.params.get("text", "")
                        prev.params["merged"] = True
                        continue
                merged.append(action)
            else:
                # 其他动作，先刷新移动缓冲区
                if move_buffer:
                    # 保留起点和终点作为独立动作
                    if len(move_buffer) >= 2:
                        merged.append(move_buffer[0])
                        merged.append(move_buffer[-1])
                    else:
                        merged.extend(move_buffer)
                    move_buffer = []
                merged.append(action)

        # 处理剩余的移动缓冲
        if move_buffer:
            if len(move_buffer) >= 2:
                merged.append(move_buffer[0])
                merged.append(move_buffer[-1])
            else:
                merged.extend(move_buffer)

        return merged

    def _generate_basic_semantic_actions(self, raw_actions: List[Action]) -> List[SemanticAction]:
        """
        当 AI 不可用时，从原始动作生成基础语义化动作

        Args:
            raw_actions: 原始动作列表

        Returns:
            基础语义化动作列表
        """
        semantic_actions = []
        key_buffer = []

        for action in raw_actions:
            if action.action_type == ActionType.MOUSE_CLICK.value:
                # 刷新键盘缓冲
                if key_buffer:
                    text = "".join(key_buffer)
                    key_buffer = []
                    semantic_actions.append(SemanticAction(
                        action_type=self.SEMANTIC_INPUT_TEXT,
                        original_action=action,
                        element_type="textbox",
                        element_label="输入框",
                        params={"field_label": "输入框", "text": text},
                        timestamp=action.timestamp,
                    ))

                params = action.params
                x = params.get("x", 0)
                y = params.get("y", 0)
                button = params.get("button", "left")
                pressed = params.get("pressed", True)

                if pressed:
                    semantic_actions.append(SemanticAction(
                        action_type=self.SEMANTIC_CLICK_BUTTON,
                        original_action=action,
                        element_type="unknown",
                        element_label=f"({x}, {y})",
                        params={"x": x, "y": y, "button": button},
                        timestamp=action.timestamp,
                    ))

            elif action.action_type == ActionType.MOUSE_MOVE.value:
                semantic_actions.append(SemanticAction(
                    action_type=self.SEMANTIC_MOUSE_MOVE,
                    original_action=action,
                    params=action.params.copy(),
                    timestamp=action.timestamp,
                ))

            elif action.action_type == ActionType.MOUSE_SCROLL.value:
                semantic_actions.append(SemanticAction(
                    action_type=self.SEMANTIC_SCROLL,
                    original_action=action,
                    params=action.params.copy(),
                    timestamp=action.timestamp,
                ))

            elif action.action_type == ActionType.KEY_DOWN.value:
                key = params.get("key", "")
                if key in ("enter", "return") and key_buffer:
                    text = "".join(key_buffer)
                    key_buffer = []
                    semantic_actions.append(SemanticAction(
                        action_type=self.SEMANTIC_INPUT_TEXT,
                        original_action=action,
                        element_type="textbox",
                        element_label="输入框",
                        params={"field_label": "输入框", "text": text},
                        timestamp=action.timestamp,
                    ))
                elif key not in ("ctrl", "alt", "shift", "lctrl", "rctrl",
                                  "lalt", "ralt", "lshift", "rshift", "tab",
                                  "esc", "backspace", "delete", "home", "end",
                                  "up", "down", "left", "right"):
                    key_buffer.append(key)

            elif action.action_type == ActionType.DELAY.value:
                semantic_actions.append(SemanticAction(
                    action_type=self.SEMANTIC_DELAY,
                    original_action=action,
                    params=action.params.copy(),
                    timestamp=action.timestamp,
                ))

        # 刷新剩余的键盘缓冲
        if key_buffer:
            text = "".join(key_buffer)
            semantic_actions.append(SemanticAction(
                action_type=self.SEMANTIC_INPUT_TEXT,
                original_action=raw_actions[-1] if raw_actions else Action("", 0, {}),
                element_type="textbox",
                element_label="输入框",
                params={"field_label": "输入框", "text": text},
                timestamp=raw_actions[-1].timestamp if raw_actions else 0,
            ))

        return semantic_actions

    def generate_semantic_script(self, actions: List[SemanticAction]) -> str:
        """
        将语义化动作列表转换为人类可读的脚本代码

        Args:
            actions: 语义化动作列表

        Returns:
            脚本代码字符串
        """
        lines: List[str] = []
        lines.append("// 智能录制生成的语义化脚本")
        lines.append(f"// 生成时间: {time.strftime('%Y-%m-%d %H:%M:%S')}")
        lines.append(f"// 动作数量: {len(actions)}")
        lines.append("")

        for i, action in enumerate(actions):
            atype = action.action_type
            params = action.params
            label = action.element_label

            if atype == self.SEMANTIC_CLICK_BUTTON:
                btn_label = params.get("label", label) or "按钮"
                lines.append(f'ClickButton "{btn_label}"')

            elif atype == self.SEMANTIC_CLICK_LINK:
                link_text = params.get("text", label) or "链接"
                lines.append(f'ClickLink "{link_text}"')

            elif atype == self.SEMANTIC_CLICK_ICON:
                icon_name = params.get("name", label) or "图标"
                lines.append(f'ClickIcon "{icon_name}"')

            elif atype == self.SEMANTIC_INPUT_TEXT:
                field = params.get("field_label", "输入框")
                text = params.get("text", "")
                # 密码隐藏处理
                display_text = text if len(text) < 20 else text[:20] + "..."
                lines.append(f'InputText "{field}", "{display_text}"')

            elif atype == self.SEMANTIC_SELECT_DROPDOWN:
                field = params.get("label", label) or "下拉框"
                option = params.get("option", "")
                lines.append(f'SelectDropdown "{field}", "{option}"')

            elif atype == self.SEMANTIC_CHECK_CHECKBOX:
                cb_label = params.get("label", label) or "复选框"
                lines.append(f'CheckCheckbox "{cb_label}"')

            elif atype == self.SEMANTIC_SELECT_RADIO:
                radio_label = params.get("label", label) or "单选框"
                lines.append(f'SelectRadio "{radio_label}"')

            elif atype == self.SEMANTIC_SCROLL:
                dy = params.get("dy", 0)
                direction = "Down" if dy < 0 else "Up"
                lines.append(f'Scroll {direction}, {abs(dy)}')

            elif atype == self.SEMANTIC_DELAY:
                seconds = params.get("seconds", 0)
                lines.append(f'Delay {seconds}')

            elif atype == self.SEMANTIC_MOUSE_MOVE:
                x = params.get("x", 0)
                y = params.get("y", 0)
                lines.append(f'MoveTo {x}, {y}')

            else:
                # 未知动作，输出注释
                lines.append(f'// 未识别动作: {atype} -> {params}')

        return "\n".join(lines)

    def save_semantic_script(self, actions: List[SemanticAction], filepath: str):
        """
        保存语义化脚本到文件

        Args:
            actions: 语义化动作列表
            filepath: 保存路径
        """
        script = self.generate_semantic_script(actions)
        with open(filepath, "w", encoding="utf-8") as f:
            f.write(script)
        print(f"[SmartRecorder] 语义化脚本已保存: {filepath}")

    def get_last_detected_elements(self) -> List[Dict[str, Any]]:
        """
        获取最近一次检测到的元素列表

        Returns:
            元素列表
        """
        with self._elements_lock:
            return self._last_detected_elements.copy()

    def is_ai_enabled(self) -> bool:
        """
        检查 AI 检测是否已启用

        Returns:
            True 表示 AI 检测可用
        """
        return self._ai_enabled


# 全局单例实例
_smart_recorder_instance: Optional[SmartRecorder] = None


def get_smart_recorder(model_path: str = None, ai_confidence: float = 0.5) -> SmartRecorder:
    """获取 SmartRecorder 全局单例"""
    global _smart_recorder_instance
    if _smart_recorder_instance is None:
        _smart_recorder_instance = SmartRecorder(
            model_path=model_path,
            ai_confidence=ai_confidence
        )
    return _smart_recorder_instance


if __name__ == "__main__":
    # 简单的 CLI 测试入口
    import argparse

    parser = argparse.ArgumentParser(description="AutoClicker 智能录制器测试工具")
    parser.add_argument("--model", default=None, help="AI 模型路径")
    parser.add_argument("--duration", type=float, default=10.0, help="录制时长（秒）")
    parser.add_argument("--output", default="semantic_script.txt", help="输出脚本路径")
    parser.add_argument("--conf", type=float, default=0.5, help="AI 置信度阈值")
    args = parser.parse_args()

    recorder = SmartRecorder(model_path=args.model, ai_confidence=args.conf)
    print(f"AI 检测已启用: {recorder.is_ai_enabled()}")

    print(f"开始录制，持续 {args.duration} 秒...")
    print("请进行鼠标和键盘操作...")

    recorder.start_smart_recording()
    time.sleep(args.duration)
    actions = recorder.stop_smart_recording()

    print(f"\n录制完成，共 {len(actions)} 个语义化动作:\n")

    script = recorder.generate_semantic_script(actions)
    print(script)

    if args.output:
        recorder.save_semantic_script(actions, args.output)
