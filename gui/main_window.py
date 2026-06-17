"""
主窗口模块
提供图形用户界面，集成所有功能模块
"""
import sys
import os
from typing import Optional

# 导入核心模块
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# 使用统一的日志系统
from core.base.logger import get_logger
logger = get_logger(__name__)

from PyQt6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QLabel, QTableWidget, QTableWidgetItem,
    QHeaderView, QMessageBox, QFileDialog, QSpinBox,
    QDoubleSpinBox, QGroupBox, QTextEdit,
    QStatusBar, QToolBar, QMenuBar, QMenu,
    QDialog, QFormLayout, QDialogButtonBox, QComboBox,
    QProgressBar, QTabWidget, QSplitter, QInputDialog,
    QCheckBox, QApplication, QLineEdit
)
from PyQt6.QtCore import Qt, QTimer, QObject, pyqtSignal
from PyQt6.QtGui import QAction, QKeySequence, QFont, QClipboard

# 使用模块加载器导入核心模块
from core import (
    load_module,
    is_module_available,
    get_hotkey_manager,
    get_logger,
)

# 加载必需的核心模块
automation_module = load_module('automation', package='core', required=True)
ScriptManager = automation_module.ScriptManager
Action = automation_module.Action
ActionType = automation_module.ActionType

# 加载可选模块并检查可用性
INTERPRETER_AVAILABLE = is_module_available('script_interpreter', package='core')
SCHEDULER_AVAILABLE = is_module_available('scheduler', package='core')
WINDOW_MGR_AVAILABLE = is_module_available('window_manager', package='core')
BACKEND_INPUT_AVAILABLE = is_module_available('backend_input', package='core')
THREAD_MANAGER_AVAILABLE = is_module_available('thread_manager', package='core')
PACKAGER_AVAILABLE = is_module_available('packager', package='core')
OCR_ENGINE_AVAILABLE = is_module_available('ocr_engine', package='core')
PLUGIN_SYSTEM_AVAILABLE = is_module_available('plugin_system', package='core')
AI_DETECTOR_AVAILABLE = is_module_available('ai_detector', package='core')
SMART_RECORDER_AVAILABLE = is_module_available('smart_recorder', package='core')
VERSION_CTRL_AVAILABLE = is_module_available('version_control', package='core')
CLOUD_SYNC_AVAILABLE = is_module_available('cloud_sync', package='core')
PERFORMANCE_AVAILABLE = is_module_available('performance', package='core')
TEST_SUITE_AVAILABLE = is_module_available('test_suite', package='core')

# GUI模块可用性检查
GRAB_TOOL_AVAILABLE = is_module_available('grab_tool', package='gui')
LIBRARY_AVAILABLE = is_module_available('script_library', package='gui')
TRAY_AVAILABLE = is_module_available('tray_icon', package='gui')
CODE_EDITOR_AVAILABLE = is_module_available('code_editor', package='gui')


class PlayerSignalEmitter(QObject):
    """播放器信号发射器 - 用于线程安全的UI更新"""
    action_started = pyqtSignal(int, Action)
    action_ended = pyqtSignal(int, Action)
    script_ended = pyqtSignal()


# 按需加载模块类
def get_interpreter():
    """获取脚本解释器"""
    if INTERPRETER_AVAILABLE:
        module = load_module('script_interpreter', package='core')
        return module.ScriptInterpreter
    return None


def get_scheduler():
    """获取任务调度器"""
    if SCHEDULER_AVAILABLE:
        module = load_module('scheduler', package='core')
        return module.TaskScheduler, module.ScheduledTask
    return None, None


def get_window_manager():
    """获取窗口管理器"""
    if WINDOW_MGR_AVAILABLE:
        module = load_module('window_manager', package='core')
        return module.WindowManager
    return None


def get_backend_input():
    """获取后台输入"""
    if BACKEND_INPUT_AVAILABLE:
        module = load_module('backend_input', package='core')
        return module.get_backend_input()
    return None


def get_thread_manager():
    """获取线程管理器"""
    if THREAD_MANAGER_AVAILABLE:
        module = load_module('thread_manager', package='core')
        return module.get_thread_manager(), module.get_shared_vars
    return None, None


def get_packager():
    """获取打包器"""
    if PACKAGER_AVAILABLE:
        module = load_module('packager', package='core')
        return module.ScriptPackager
    return None


def get_ocr_engine():
    """获取OCR引擎"""
    if OCR_ENGINE_AVAILABLE:
        module = load_module('ocr_engine', package='core')
        return module.OcrEngine
    return None


def get_plugin_manager():
    """获取插件管理器"""
    if PLUGIN_SYSTEM_AVAILABLE:
        module = load_module('plugin_system', package='core')
        return module.get_plugin_manager()
    return None


def get_ai_detector():
    """获取AI检测器"""
    if AI_DETECTOR_AVAILABLE:
        module = load_module('ai_detector', package='core')
        return module.AiDetector
    return None


def get_smart_recorder():
    """获取智能录制器"""
    if SMART_RECORDER_AVAILABLE:
        module = load_module('smart_recorder', package='core')
        return module.SmartRecorder
    return None


def get_version_control():
    """获取版本控制"""
    if VERSION_CTRL_AVAILABLE:
        module = load_module('version_control', package='core')
        return module.ScriptVersionControl
    return None


def get_cloud_sync():
    """获取云同步"""
    if CLOUD_SYNC_AVAILABLE:
        module = load_module('cloud_sync', package='core')
        return module.CloudSync
    return None


def get_performance():
    """获取性能分析器"""
    if PERFORMANCE_AVAILABLE:
        module = load_module('performance', package='core')
        return module.PerformanceProfiler, module.MemoryOptimizer
    return None, None


def get_test_suite():
    """获取测试套件"""
    if TEST_SUITE_AVAILABLE:
        module = load_module('test_suite', package='core')
        return module.ScriptTestSuite
    return None


# GUI模块加载函数
def get_grab_tool():
    """获取抓取工具"""
    if GRAB_TOOL_AVAILABLE:
        module = load_module('grab_tool', package='gui')
        return module.GrabToolDialog
    return None


def get_script_library():
    """获取脚本库"""
    if LIBRARY_AVAILABLE:
        module = load_module('script_library', package='gui')
        return module.ScriptLibraryDialog
    return None


def get_tray_icon():
    """获取系统托盘图标"""
    if TRAY_AVAILABLE:
        module = load_module('tray_icon', package='gui')
        return module.SystemTrayIcon, module.is_system_tray_supported
    return None, None


def get_code_editor():
    """获取代码编辑器"""
    if CODE_EDITOR_AVAILABLE:
        module = load_module('code_editor', package='gui')
        return module.CodeEditor
    return None

# 基础层模块（从 core.base 导入，必需）
from core.base import (
    get_config_manager,
    ConfigManager,
    get_event_bus,
    EventNames,
    get_debugger,
    Debugger,
)

# 基础层模块可用性（总是可用）
CONFIG_MANAGER_AVAILABLE = True
EVENT_BUS_AVAILABLE = True
DEBUGGER_AVAILABLE = True

# 其他新增模块可用性检查
BACKEND_SCREEN_AVAILABLE = is_module_available('backend_screen_reader', package='core')
COM_PLUGIN_AVAILABLE = is_module_available('com_plugin_loader', package='core')


# 新增模块加载函数
def get_backend_screen_reader():
    """获取后台屏幕读取器"""
    if BACKEND_SCREEN_AVAILABLE:
        module = load_module('backend_screen_reader', package='core')
        return module.get_backend_screen_reader(), module.BackendScreenReader
    return None, None


def get_com_plugin_manager():
    """获取COM插件管理器"""
    if COM_PLUGIN_AVAILABLE:
        module = load_module('com_plugin_loader', package='core')
        return module.get_com_plugin_manager(), module.DaMoPlugin
    return None, None


class ScriptTable(QTableWidget):
    """脚本步骤表格 - 增强版，支持插入/删除/上移/下移"""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setColumnCount(4)
        self.setHorizontalHeaderLabels(["序号", "动作类型", "参数", "时间戳"])
        self.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        self.setColumnWidth(0, 60)
        self.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.setAlternatingRowColors(True)
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.customContextMenuRequested.connect(self._show_context_menu)
        self._actions_ref = None  # 外部引用的动作列表
    
    def set_actions_ref(self, actions: list):
        """设置外部动作列表引用"""
        self._actions_ref = actions
    
    def update_actions(self, actions: list):
        """更新动作列表"""
        self.setRowCount(len(actions))
        for i, action in enumerate(actions):
            self.setItem(i, 0, QTableWidgetItem(str(i + 1)))
            self.setItem(i, 1, QTableWidgetItem(action.action_type))
            self.setItem(i, 2, QTableWidgetItem(str(action.params)))
            self.setItem(i, 3, QTableWidgetItem(f"{action.timestamp:.3f}s"))
    
    def clear_actions(self):
        """清空动作列表"""
        self.setRowCount(0)
    
    def _show_context_menu(self, pos):
        """显示右键菜单"""
        if not self._actions_ref:
            return
        
        row = self.rowAt(pos.y())
        if row < 0:
            return
        
        menu = QMenu(self)
        
        action_insert_delay = menu.addAction("在此处插入延时")
        action_insert_click = menu.addAction("在此处插入鼠标点击")
        action_insert_key = menu.addAction("在此处插入按键")
        menu.addSeparator()
        action_move_up = menu.addAction("上移 (Ctrl+Up)")
        action_move_down = menu.addAction("下移 (Ctrl+Down)")
        menu.addSeparator()
        action_delete = menu.addAction("删除此步骤 (Delete)")
        action_delete_after = menu.addAction("删除此步骤及之后所有")
        
        selected = menu.exec(self.mapToGlobal(pos))
        if not selected:
            return
        
        if selected == action_delete:
            self._delete_row(row)
        elif selected == action_delete_after:
            self._delete_row_and_after(row)
        elif selected == action_move_up:
            self._move_row(row, -1)
        elif selected == action_move_down:
            self._move_row(row, 1)
        elif selected == action_insert_delay:
            self._insert_delay(row)
        elif selected == action_insert_click:
            self._insert_click(row)
        elif selected == action_insert_key:
            self._insert_key(row)
    
    def _delete_row(self, row: int):
        """删除指定行"""
        if 0 <= row < len(self._actions_ref):
            del self._actions_ref[row]
            self.update_actions(self._actions_ref)
    
    def _delete_row_and_after(self, row: int):
        """删除指定行及之后所有"""
        if 0 <= row < len(self._actions_ref):
            del self._actions_ref[row:]
            self.update_actions(self._actions_ref)
    
    def _move_row(self, row: int, direction: int):
        """移动行"""
        new_row = row + direction
        if 0 <= new_row < len(self._actions_ref):
            self._actions_ref[row], self._actions_ref[new_row] = \
                self._actions_ref[new_row], self._actions_ref[row]
            self.update_actions(self._actions_ref)
            self.selectRow(new_row)
    
    def _insert_delay(self, row: int):
        """在指定位置插入延时"""
        delay, ok = QInputDialog.getDouble(
            self, "插入延时", "延时时间（秒）:", 0.5, 0.01, 60, 2
        )
        if ok and self._actions_ref is not None:
            # 计算插入位置的时间戳
            if row > 0 and row <= len(self._actions_ref):
                ts = self._actions_ref[row - 1].timestamp + delay
            else:
                ts = delay
            new_action = Action(
                action_type=ActionType.DELAY.value,
                timestamp=ts,
                params={"seconds": delay}
            )
            self._actions_ref.insert(row, new_action)
            # 重新计算后续时间戳
            self._recalc_timestamps()
            self.update_actions(self._actions_ref)
    
    def _insert_click(self, row: int):
        """在指定位置插入鼠标点击"""
        x, ok1 = QInputDialog.getInt(self, "插入鼠标点击", "X 坐标:", 0, 0, 9999)
        if not ok1:
            return
        y, ok2 = QInputDialog.getInt(self, "插入鼠标点击", "Y 坐标:", 0, 0, 9999)
        if not ok2:
            return
        
        if self._actions_ref is not None:
            ts = self._actions_ref[row - 1].timestamp + 0.1 if row > 0 else 0.1
            # 添加按下和释放两个动作
            self._actions_ref.insert(row, Action(
                action_type=ActionType.MOUSE_CLICK.value,
                timestamp=ts,
                params={"x": x, "y": y, "button": "left", "pressed": True}
            ))
            self._actions_ref.insert(row + 1, Action(
                action_type=ActionType.MOUSE_CLICK.value,
                timestamp=ts + 0.05,
                params={"x": x, "y": y, "button": "left", "pressed": False}
            ))
            self._recalc_timestamps()
            self.update_actions(self._actions_ref)
    
    def _insert_key(self, row: int):
        """在指定位置插入按键"""
        key, ok = QInputDialog.getText(self, "插入按键", "按键名称 (如 a, enter, ctrl):")
        if ok and key and self._actions_ref is not None:
            ts = self._actions_ref[row - 1].timestamp + 0.1 if row > 0 else 0.1
            self._actions_ref.insert(row, Action(
                action_type=ActionType.KEY_DOWN.value,
                timestamp=ts,
                params={"key": key}
            ))
            self._actions_ref.insert(row + 1, Action(
                action_type=ActionType.KEY_UP.value,
                timestamp=ts + 0.05,
                params={"key": key}
            ))
            self._recalc_timestamps()
            self.update_actions(self._actions_ref)
    
    def _recalc_timestamps(self):
        """重新计算时间戳（保持相对间隔）"""
        if not self._actions_ref:
            return
        if len(self._actions_ref) <= 1:
            if self._actions_ref:
                self._actions_ref[0].timestamp = 0
            return
        # 保持第一个动作的时间戳为0，后续按间隔累加
        self._actions_ref[0].timestamp = 0
        for i in range(1, len(self._actions_ref)):
            prev = self._actions_ref[i - 1]
            curr = self._actions_ref[i]
            # 保持最小间隔
            gap = curr.timestamp - prev.timestamp
            if gap < 0.01:
                gap = 0.05
            self._actions_ref[i].timestamp = prev.timestamp + gap


class HotkeyDialog(QDialog):
    """热键设置对话框"""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("设置热键")
        self.setFixedSize(300, 200)
        
        layout = QFormLayout(self)
        
        self.record_key = QComboBox()
        self.record_key.addItems(["F6", "F7", "F8", "F9", "F10", "F11", "F12"])
        layout.addRow("录制热键:", self.record_key)
        
        self.play_key = QComboBox()
        self.play_key.addItems(["F6", "F7", "F8", "F9", "F10", "F11", "F12"])
        self.play_key.setCurrentText("F8")
        layout.addRow("播放热键:", self.play_key)
        
        self.stop_key = QComboBox()
        self.stop_key.addItems(["F6", "F7", "F8", "F9", "F10", "F11", "F12"])
        self.stop_key.setCurrentText("F9")
        layout.addRow("停止热键:", self.stop_key)
        
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addRow(buttons)


class MainWindow(QMainWindow):
    """主窗口 - 增强版"""
    
    def __init__(self):
        super().__init__()
        self.setWindowTitle("AutoClicker v3.0 - Windows 自动化工具")
        self.setMinimumSize(1000, 750)
        
        # 初始化核心模块
        self.script_manager = ScriptManager()
        self.hotkey_manager = get_hotkey_manager()
        self.current_actions: list = []
        self.current_script_name = "未命名脚本"
        
        # 初始化脚本解释器
        self.interpreter = None
        if INTERPRETER_AVAILABLE:
            self.interpreter = ScriptInterpreter()
            self.interpreter.on_trace_print = lambda msg: self.log(f"[脚本] {msg}")
        
        # 初始化定时任务调度器
        self.scheduler = None
        if SCHEDULER_AVAILABLE:
            self.scheduler = TaskScheduler()
            self.scheduler.start()
        
        # 初始化窗口管理器
        self.window_manager = None
        if WINDOW_MGR_AVAILABLE:
            self.window_manager = WindowManager()
        
        # 初始化插件系统
        self.plugin_manager = None
        if PLUGIN_SYSTEM_AVAILABLE:
            self.plugin_manager = get_plugin_manager()
            self.plugin_manager.load_builtin_plugins()
        
        # 初始化 AI 检测器
        self.ai_detector = None
        if AI_DETECTOR_AVAILABLE:
            self.ai_detector = AiDetector()
        
        # 初始化智能录制器
        self.smart_recorder = None
        if SMART_RECORDER_AVAILABLE:
            self.smart_recorder = SmartRecorder()
        
        # 初始化版本控制
        self.version_control = None
        if VERSION_CTRL_AVAILABLE:
            self.version_control = ScriptVersionControl()
        
        # 初始化云同步
        self.cloud_sync = None
        if CLOUD_SYNC_AVAILABLE:
            self.cloud_sync = CloudSync()
        
        # 初始化性能分析器
        self.profiler = None
        if PERFORMANCE_AVAILABLE:
            self.profiler = PerformanceProfiler()
        
        # 初始化测试套件
        self.test_suite = None
        if TEST_SUITE_AVAILABLE:
            self.test_suite = ScriptTestSuite()
        
        # 子窗口引用
        self._grab_tool = None
        self._script_library = None
        self._tray_icon = None
        
        # 线程安全信号发射器
        self._player_signals = PlayerSignalEmitter()
        
        # 热键设置
        self.record_hotkey = "f7"
        self.play_hotkey = "f8"
        self.stop_hotkey = "f9"
        
        # 视图模式：table=步骤表格, code=代码编辑
        self._view_mode = "table"
        
        # 调试状态
        self._debug_mode = False
        self._debug_running = False
        self._debug_vars = {}
        
        self._setup_ui()
        self._setup_menu()
        self._setup_toolbar()
        self._setup_statusbar()
        self._connect_signals()
        self._setup_global_hotkeys()
        self._setup_tray_icon()
        
        # 定时更新状态
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._update_status)
        self._timer.start(100)
    
    def _setup_ui(self):
        """设置用户界面"""
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        
        main_layout = QVBoxLayout(central_widget)
        main_layout.setSpacing(8)
        main_layout.setContentsMargins(8, 8, 8, 8)
        
        # 控制面板
        control_group = QGroupBox("控制面板")
        control_layout = QHBoxLayout(control_group)
        
        self.btn_record = QPushButton("开始录制 (F7)")
        self.btn_record.setCheckable(True)
        self.btn_record.setMinimumHeight(40)
        self.btn_record.setStyleSheet("""
            QPushButton { background-color: #e74c3c; color: white; font-weight: bold; border-radius: 5px; }
            QPushButton:checked { background-color: #c0392b; }
            QPushButton:hover { background-color: #c0392b; }
        """)
        
        self.btn_play = QPushButton("播放脚本 (F8)")
        self.btn_play.setMinimumHeight(40)
        self.btn_play.setStyleSheet("""
            QPushButton { background-color: #27ae60; color: white; font-weight: bold; border-radius: 5px; }
            QPushButton:hover { background-color: #219a52; }
            QPushButton:disabled { background-color: #95a5a6; }
        """)
        
        self.btn_stop = QPushButton("停止 (F9)")
        self.btn_stop.setMinimumHeight(40)
        self.btn_stop.setEnabled(False)
        self.btn_stop.setStyleSheet("""
            QPushButton { background-color: #f39c12; color: white; font-weight: bold; border-radius: 5px; }
            QPushButton:hover { background-color: #e67e22; }
            QPushButton:disabled { background-color: #95a5a6; }
        """)
        
        self.btn_pause = QPushButton("暂停")
        self.btn_pause.setCheckable(True)
        self.btn_pause.setMinimumHeight(40)
        self.btn_pause.setEnabled(False)
        
        control_layout.addWidget(self.btn_record)
        control_layout.addWidget(self.btn_play)
        control_layout.addWidget(self.btn_stop)
        control_layout.addWidget(self.btn_pause)
        
        # 播放设置
        settings_group = QGroupBox("播放设置")
        settings_layout = QHBoxLayout(settings_group)
        
        settings_layout.addWidget(QLabel("重复次数:"))
        self.spin_repeat = QSpinBox()
        self.spin_repeat.setRange(1, 9999)
        self.spin_repeat.setValue(1)
        settings_layout.addWidget(self.spin_repeat)
        
        settings_layout.addWidget(QLabel("播放速度:"))
        self.spin_speed = QDoubleSpinBox()
        self.spin_speed.setRange(0.1, 5.0)
        self.spin_speed.setValue(1.0)
        self.spin_speed.setSingleStep(0.1)
        settings_layout.addWidget(self.spin_speed)
        
        # 无限循环选项
        self.chk_infinite = QCheckBox("无限循环")
        settings_layout.addWidget(self.chk_infinite)
        self.chk_infinite.toggled.connect(lambda checked: self.spin_repeat.setEnabled(not checked))
        
        settings_layout.addStretch()
        
        # 脚本编辑区域 - 使用 Tab 切换
        script_group = QGroupBox("脚本编辑")
        script_layout = QVBoxLayout(script_group)
        
        self.tab_editor = QTabWidget()
        
        # Tab 1: 步骤表格视图
        self.table_actions = ScriptTable()
        self.table_actions.set_actions_ref(self.current_actions)
        self.tab_editor.addTab(self.table_actions, "步骤列表")
        
        # Tab 2: 代码编辑视图（使用 CodeEditor 或 QTextEdit 降级）
        if CODE_EDITOR_AVAILABLE:
            self.code_editor = CodeEditor()
            # 连接断点切换信号
            self.code_editor.breakpoint_toggled.connect(self._on_breakpoint_toggled)
        else:
            self.code_editor = QTextEdit()
            self.code_editor.setFont(QFont("Consolas", 10))
            self.code_editor.setStyleSheet("""
                QTextEdit {
                    background-color: #1e1e1e;
                    color: #d4d4d4;
                    font-family: Consolas, 'Courier New', monospace;
                    font-size: 13px;
                    padding: 5px;
                }
            """)
        
        if isinstance(self.code_editor, QTextEdit) and not CODE_EDITOR_AVAILABLE:
            self.code_editor.setPlaceholderText(
                "// 在此编写脚本代码\n"
                "// 支持: KeyPress, LeftClick, MoveTo, Delay, FindColor 等命令\n"
                "// 支持: If...ElseIf...Else...EndIf, For...Next, While...Wend\n"
                "// 支持: Dim, Sub...EndSub, Function...EndFunction\n\n"
                "// 示例:\n"
                'KeyPress "a"\n'
                "Delay 500\n"
                "LeftClick 100, 200\n"
                "MoveTo 300, 400\n"
                'TracePrint "脚本执行完成"\n'
            )
        self.tab_editor.addTab(self.code_editor, "代码编辑")
        
        script_layout.addWidget(self.tab_editor)
        
        # 底部区域：日志 + 变量监视 + 进度条
        bottom_splitter = QSplitter(Qt.Orientation.Vertical)
        
        # 日志区域
        log_group = QGroupBox("运行日志")
        log_layout = QVBoxLayout(log_group)
        
        self.text_log = QTextEdit()
        self.text_log.setReadOnly(True)
        self.text_log.setMaximumHeight(150)
        self.text_log.setFont(QFont("Consolas", 9))
        log_layout.addWidget(self.text_log)
        
        bottom_splitter.addWidget(log_group)
        
        # 变量监视面板（简化版）
        var_group = QGroupBox("变量监视")
        var_layout = QVBoxLayout(var_group)
        self.var_watch = QTextEdit()
        self.var_watch.setReadOnly(True)
        self.var_watch.setMaximumHeight(100)
        self.var_watch.setFont(QFont("Consolas", 9))
        self.var_watch.setPlaceholderText("调试变量将显示在此处...")
        var_layout.addWidget(self.var_watch)
        bottom_splitter.addWidget(var_group)
        
        # 进度条
        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)
        bottom_splitter.addWidget(self.progress_bar)
        
        bottom_splitter.setSizes([120, 80, 20])
        
        # 组装布局
        main_layout.addWidget(control_group)
        main_layout.addWidget(settings_group)
        main_layout.addWidget(script_group, 1)
        main_layout.addWidget(bottom_splitter)
    
    def _setup_menu(self):
        """设置菜单栏"""
        menubar = self.menuBar()
        
        # 文件菜单
        file_menu = menubar.addMenu("文件")
        
        self.action_new = QAction("新建脚本", self)
        self.action_new.setShortcut(QKeySequence.StandardKey.New)
        file_menu.addAction(self.action_new)
        
        self.action_open = QAction("打开脚本", self)
        self.action_open.setShortcut(QKeySequence.StandardKey.Open)
        file_menu.addAction(self.action_open)
        
        self.action_save = QAction("保存脚本", self)
        self.action_save.setShortcut(QKeySequence.StandardKey.Save)
        file_menu.addAction(self.action_save)
        
        file_menu.addSeparator()
        
        self.action_export_code = QAction("导出为脚本代码", self)
        file_menu.addAction(self.action_export_code)
        
        self.action_import_code = QAction("从代码导入", self)
        file_menu.addAction(self.action_import_code)
        
        file_menu.addSeparator()
        
        self.action_exit = QAction("退出", self)
        self.action_exit.setShortcut(QKeySequence("Ctrl+Q"))
        file_menu.addAction(self.action_exit)
        
        # 编辑菜单
        edit_menu = menubar.addMenu("编辑")
        
        self.action_clear = QAction("清空步骤", self)
        edit_menu.addAction(self.action_clear)
        
        self.action_insert_delay = QAction("插入延时", self)
        self.action_insert_delay.setShortcut(QKeySequence("Ctrl+D"))
        edit_menu.addAction(self.action_insert_delay)
        
        self.action_insert_click = QAction("插入鼠标点击", self)
        edit_menu.addAction(self.action_insert_click)
        
        self.action_insert_key = QAction("插入按键", self)
        edit_menu.addAction(self.action_insert_key)
        
        edit_menu.addSeparator()
        
        self.action_optimize = QAction("优化脚本（合并冗余步骤）", self)
        edit_menu.addAction(self.action_optimize)
        
        # 调试菜单
        debug_menu = menubar.addMenu("调试")
        
        self.action_debug_start = QAction("开始调试 (F5)", self)
        self.action_debug_start.setShortcut(QKeySequence("F5"))
        debug_menu.addAction(self.action_debug_start)
        
        self.action_debug_step = QAction("单步执行 (F10)", self)
        self.action_debug_step.setShortcut(QKeySequence("F10"))
        debug_menu.addAction(self.action_debug_step)
        
        self.action_debug_stop = QAction("停止调试 (Shift+F5)", self)
        self.action_debug_stop.setShortcut(QKeySequence("Shift+F5"))
        debug_menu.addAction(self.action_debug_stop)
        
        debug_menu.addSeparator()
        
        self.action_toggle_breakpoint = QAction("切换断点 (F9)", self)
        self.action_toggle_breakpoint.setShortcut(QKeySequence("F9"))
        debug_menu.addAction(self.action_toggle_breakpoint)
        
        self.action_clear_breakpoints = QAction("清除所有断点", self)
        debug_menu.addAction(self.action_clear_breakpoints)
        
        # 工具菜单
        tools_menu = menubar.addMenu("工具")
        
        self.action_grab_tool = QAction("按键抓抓", self)
        self.action_grab_tool.setShortcut(QKeySequence("Ctrl+G"))
        tools_menu.addAction(self.action_grab_tool)
        
        self.action_script_library = QAction("脚本库", self)
        self.action_script_library.setShortcut(QKeySequence("Ctrl+L"))
        tools_menu.addAction(self.action_script_library)
        
        tools_menu.addSeparator()
        
        self.action_run_code = QAction("运行代码编辑器中的脚本", self)
        self.action_run_code.setShortcut(QKeySequence("F5"))
        tools_menu.addAction(self.action_run_code)
        
        self.action_stop_code = QAction("停止脚本执行", self)
        self.action_stop_code.setShortcut(QKeySequence("Shift+F5"))
        tools_menu.addAction(self.action_stop_code)
        
        tools_menu.addSeparator()
        
        # 窗口管理子菜单
        if WINDOW_MGR_AVAILABLE:
            window_menu = tools_menu.addMenu("窗口管理")
            
            self.action_list_windows = QAction("枚举所有窗口", self)
            window_menu.addAction(self.action_list_windows)
            
            self.action_find_window = QAction("查找窗口", self)
            window_menu.addAction(self.action_find_window)
            
            self.action_activate_window = QAction("激活窗口", self)
            window_menu.addAction(self.action_activate_window)
        
        # 定时任务
        if SCHEDULER_AVAILABLE:
            self.action_scheduler = QAction("定时任务管理", self)
            tools_menu.addAction(self.action_scheduler)
        
        # 新增模块菜单项（优雅降级）
        tools_menu.addSeparator()
        
        if BACKEND_INPUT_AVAILABLE:
            self.action_backend_input = QAction("后台输入测试", self)
            tools_menu.addAction(self.action_backend_input)
        
        if THREAD_MANAGER_AVAILABLE:
            self.action_thread_manager = QAction("多线程管理", self)
            tools_menu.addAction(self.action_thread_manager)
        
        if PACKAGER_AVAILABLE:
            self.action_packager = QAction("打包为小精灵", self)
            tools_menu.addAction(self.action_packager)
        
        if OCR_ENGINE_AVAILABLE:
            self.action_ocr = QAction("OCR 文字识别", self)
            tools_menu.addAction(self.action_ocr)
        
        if PLUGIN_SYSTEM_AVAILABLE:
            self.action_plugin_manager = QAction("插件管理器", self)
            tools_menu.addAction(self.action_plugin_manager)
        
        tools_menu.addSeparator()
        
        # AI 功能
        if AI_DETECTOR_AVAILABLE:
            ai_menu = tools_menu.addMenu("AI 功能")
            self.action_ai_detect = QAction("AI 目标检测", self)
            ai_menu.addAction(self.action_ai_detect)
            self.action_ai_click = QAction("AI 智能点击", self)
            ai_menu.addAction(self.action_ai_click)
        
        if SMART_RECORDER_AVAILABLE:
            self.action_smart_record = QAction("智能录制 (AI识别UI元素)", self)
            tools_menu.addAction(self.action_smart_record)
        
        tools_menu.addSeparator()
        
        # 版本控制
        if VERSION_CTRL_AVAILABLE:
            vc_menu = tools_menu.addMenu("版本控制")
            self.action_vc_commit = QAction("提交版本", self)
            vc_menu.addAction(self.action_vc_commit)
            self.action_vc_history = QAction("版本历史", self)
            vc_menu.addAction(self.action_vc_history)
        
        # 云同步
        if CLOUD_SYNC_AVAILABLE:
            cloud_menu = tools_menu.addMenu("云同步")
            self.action_cloud_backup = QAction("备份脚本", self)
            cloud_menu.addAction(self.action_cloud_backup)
            self.action_cloud_market = QAction("脚本市场", self)
            cloud_menu.addAction(self.action_cloud_market)
        
        # 性能分析
        if PERFORMANCE_AVAILABLE:
            perf_menu = tools_menu.addMenu("性能分析")
            self.action_perf_profile = QAction("性能分析", self)
            perf_menu.addAction(self.action_perf_profile)
            self.action_perf_optimize = QAction("内存优化", self)
            perf_menu.addAction(self.action_perf_optimize)
        
        # 测试套件
        if TEST_SUITE_AVAILABLE:
            self.action_run_tests = QAction("运行自动化测试", self)
            tools_menu.addAction(self.action_run_tests)
        
        # 设置菜单
        settings_menu = menubar.addMenu("设置")
        
        self.action_hotkeys = QAction("热键设置", self)
        settings_menu.addAction(self.action_hotkeys)
        
        # 帮助菜单
        help_menu = menubar.addMenu("帮助")
        
        self.action_about = QAction("关于", self)
        help_menu.addAction(self.action_about)
    
    def _setup_toolbar(self):
        """设置工具栏"""
        toolbar = QToolBar()
        self.addToolBar(toolbar)
        
        toolbar.addAction(self.action_new)
        toolbar.addAction(self.action_open)
        toolbar.addAction(self.action_save)
        toolbar.addSeparator()
        toolbar.addAction(self.action_clear)
        toolbar.addSeparator()
        toolbar.addAction(self.action_grab_tool)
        toolbar.addAction(self.action_script_library)
        toolbar.addSeparator()
        toolbar.addAction(self.action_run_code)
    
    def _setup_statusbar(self):
        """设置状态栏"""
        self.statusbar = QStatusBar()
        self.setStatusBar(self.statusbar)
        
        self.status_label = QLabel("就绪")
        self.statusbar.addWidget(self.status_label)
        
        self.record_status = QLabel("未录制")
        self.record_status.setStyleSheet("color: #7f8c8d;")
        self.statusbar.addPermanentWidget(self.record_status)
        
        self.play_status = QLabel("未播放")
        self.play_status.setStyleSheet("color: #7f8c8d;")
        self.statusbar.addPermanentWidget(self.play_status)
        
        # 调试状态显示
        self.debug_status = QLabel("")
        self.debug_status.setStyleSheet("color: #9b59b6;")
        self.statusbar.addPermanentWidget(self.debug_status)
        
        # 鼠标坐标实时显示
        self.mouse_pos_label = QLabel("鼠标: -")
        self.mouse_pos_label.setStyleSheet("color: #3498db;")
        self.statusbar.addPermanentWidget(self.mouse_pos_label)
    
    def _connect_signals(self):
        """连接信号和槽"""
        # 按钮信号
        self.btn_record.toggled.connect(self._on_record_toggled)
        self.btn_play.clicked.connect(self._on_play_clicked)
        self.btn_stop.clicked.connect(self._on_stop_clicked)
        self.btn_pause.toggled.connect(self._on_pause_toggled)
        
        # 文件菜单信号
        self.action_new.triggered.connect(self._on_new_script)
        self.action_open.triggered.connect(self._on_open_script)
        self.action_save.triggered.connect(self._on_save_script)
        self.action_export_code.triggered.connect(self._on_export_code)
        self.action_import_code.triggered.connect(self._on_import_code)
        self.action_exit.triggered.connect(self._on_exit)
        
        # 编辑菜单信号
        self.action_clear.triggered.connect(self._on_clear_actions)
        self.action_insert_delay.triggered.connect(self._on_insert_delay)
        self.action_insert_click.triggered.connect(self._on_insert_click)
        self.action_insert_key.triggered.connect(self._on_insert_key)
        self.action_optimize.triggered.connect(self._on_optimize_script)
        
        # 调试菜单信号
        self.action_debug_start.triggered.connect(self._on_debug_start)
        self.action_debug_step.triggered.connect(self._on_debug_step)
        self.action_debug_stop.triggered.connect(self._on_debug_stop)
        self.action_toggle_breakpoint.triggered.connect(self._on_toggle_breakpoint)
        self.action_clear_breakpoints.triggered.connect(self._on_clear_breakpoints)
        
        # 工具菜单信号
        self.action_grab_tool.triggered.connect(self._on_open_grab_tool)
        self.action_script_library.triggered.connect(self._on_open_script_library)
        self.action_run_code.triggered.connect(self._on_run_code)
        self.action_stop_code.triggered.connect(self._on_stop_code)
        
        # 新增模块信号
        if BACKEND_INPUT_AVAILABLE and hasattr(self, 'action_backend_input'):
            self.action_backend_input.triggered.connect(self._on_backend_input_test)
        if THREAD_MANAGER_AVAILABLE and hasattr(self, 'action_thread_manager'):
            self.action_thread_manager.triggered.connect(self._on_thread_manager)
        if PACKAGER_AVAILABLE and hasattr(self, 'action_packager'):
            self.action_packager.triggered.connect(self._on_packager)
        if OCR_ENGINE_AVAILABLE and hasattr(self, 'action_ocr'):
            self.action_ocr.triggered.connect(self._on_ocr)
        if PLUGIN_SYSTEM_AVAILABLE and hasattr(self, 'action_plugin_manager'):
            self.action_plugin_manager.triggered.connect(self._on_plugin_manager)
        
        # AI 功能信号
        if AI_DETECTOR_AVAILABLE and hasattr(self, 'action_ai_detect'):
            self.action_ai_detect.triggered.connect(self._on_ai_detect)
        if AI_DETECTOR_AVAILABLE and hasattr(self, 'action_ai_click'):
            self.action_ai_click.triggered.connect(self._on_ai_click)
        if SMART_RECORDER_AVAILABLE and hasattr(self, 'action_smart_record'):
            self.action_smart_record.triggered.connect(self._on_smart_record)
        
        # 版本控制信号
        if VERSION_CTRL_AVAILABLE and hasattr(self, 'action_vc_commit'):
            self.action_vc_commit.triggered.connect(self._on_vc_commit)
        if VERSION_CTRL_AVAILABLE and hasattr(self, 'action_vc_history'):
            self.action_vc_history.triggered.connect(self._on_vc_history)
        
        # 云同步信号
        if CLOUD_SYNC_AVAILABLE and hasattr(self, 'action_cloud_backup'):
            self.action_cloud_backup.triggered.connect(self._on_cloud_backup)
        if CLOUD_SYNC_AVAILABLE and hasattr(self, 'action_cloud_market'):
            self.action_cloud_market.triggered.connect(self._on_cloud_market)
        
        # 性能分析信号
        if PERFORMANCE_AVAILABLE and hasattr(self, 'action_perf_profile'):
            self.action_perf_profile.triggered.connect(self._on_perf_profile)
        if PERFORMANCE_AVAILABLE and hasattr(self, 'action_perf_optimize'):
            self.action_perf_optimize.triggered.connect(self._on_perf_optimize)
        
        # 测试套件信号
        if TEST_SUITE_AVAILABLE and hasattr(self, 'action_run_tests'):
            self.action_run_tests.triggered.connect(self._on_run_tests)
        
        # 窗口管理信号
        if WINDOW_MGR_AVAILABLE:
            self.action_list_windows.triggered.connect(self._on_list_windows)
            self.action_find_window.triggered.connect(self._on_find_window)
            self.action_activate_window.triggered.connect(self._on_activate_window)
        
        # 定时任务信号
        if SCHEDULER_AVAILABLE:
            self.action_scheduler.triggered.connect(self._on_open_scheduler)
        
        # 设置菜单信号
        self.action_hotkeys.triggered.connect(self._on_hotkey_settings)
        self.action_about.triggered.connect(self._on_about)
        
        # 播放器信号连接（线程安全）
        self._player_signals.action_started.connect(self._on_action_start)
        self._player_signals.action_ended.connect(self._on_action_end)
        self._player_signals.script_ended.connect(self._on_script_end)
        
        # 播放器回调（转发到信号发射器）
        self.script_manager.player.on_action_start = lambda i, a: self._player_signals.action_started.emit(i, a)
        self.script_manager.player.on_action_end = lambda i, a: self._player_signals.action_ended.emit(i, a)
        self.script_manager.player.on_script_end = lambda: self._player_signals.script_ended.emit()
        
        # Tab 切换
        self.tab_editor.currentChanged.connect(self._on_tab_changed)
    
    def _setup_tray_icon(self):
        """设置系统托盘"""
        if not TRAY_AVAILABLE or not is_system_tray_supported():
            return
        
        self._tray_icon = SystemTrayIcon(self)
        
        # 连接托盘信号
        self._tray_icon.show_main_window.connect(self._show_window)
        self._tray_icon.toggle_record.connect(lambda: self.btn_record.toggle())
        self._tray_icon.play_script.connect(self._on_play_clicked)
        self._tray_icon.stop_script.connect(self._on_stop_clicked)
        self._tray_icon.open_grab_tool.connect(self._on_open_grab_tool)
        self._tray_icon.open_script_library.connect(self._on_open_script_library)
        self._tray_icon.open_scheduler.connect(self._on_open_scheduler)
        self._tray_icon.quit_app.connect(self._force_quit)
    
    def _setup_global_hotkeys(self):
        """设置全局热键"""
        try:
            self.hotkey_manager.register_hotkey(self.record_hotkey, self._hotkey_record)
            self.hotkey_manager.register_hotkey(self.play_hotkey, self._hotkey_play)
            self.hotkey_manager.register_hotkey(self.stop_hotkey, self._hotkey_stop)
            self.hotkey_manager.start_listening()
            self.log("全局热键已启用")
        except Exception as e:
            self.log(f"全局热键初始化失败: {e}")
    
    # ========== 热键回调 ==========
    
    def _hotkey_record(self):
        if not self.script_manager.player.is_playing:
            self.btn_record.toggle()
    
    def _hotkey_play(self):
        if not self.script_manager.recorder.is_recording and self.btn_play.isEnabled():
            self._on_play_clicked()
    
    def _hotkey_stop(self):
        if self.script_manager.player.is_playing:
            self._on_stop_clicked()
    
    # ========== 录制相关 ==========
    
    def _on_record_toggled(self, checked: bool):
        if checked:
            self._start_recording()
        else:
            self._stop_recording()
    
    def _start_recording(self):
        self.current_actions = []
        self.table_actions.clear_actions()
        self.table_actions.set_actions_ref(self.current_actions)
        self.script_manager.recorder.start_recording()
        
        self.btn_record.setText("停止录制 (F7)")
        self.record_status.setText("录制中...")
        self.record_status.setStyleSheet("color: #e74c3c; font-weight: bold;")
        self.status_label.setText("正在录制操作...")
        self.btn_play.setEnabled(False)
        self.log("开始录制")
        
        if self._tray_icon:
            self._tray_icon.notify("开始录制", "AutoClicker 正在录制操作...")
    
    def _stop_recording(self):
        self.current_actions = self.script_manager.recorder.stop_recording()
        self.table_actions.update_actions(self.current_actions)
        
        self.btn_record.setText("开始录制 (F7)")
        self.record_status.setText("未录制")
        self.record_status.setStyleSheet("color: #7f8c8d;")
        self.status_label.setText(f"录制完成，共 {len(self.current_actions)} 个步骤")
        self.btn_play.setEnabled(len(self.current_actions) > 0)
        self.log(f"录制完成，共 {len(self.current_actions)} 个步骤")
        
        if self._tray_icon:
            self._tray_icon.notify("录制完成", f"共录制 {len(self.current_actions)} 个步骤")
    
    # ========== 播放相关 ==========
    
    def _on_play_clicked(self):
        if not self.current_actions:
            QMessageBox.warning(self, "警告", "没有可播放的脚本步骤")
            return
        
        repeat = 999999 if self.chk_infinite.isChecked() else self.spin_repeat.value()
        speed = self.spin_speed.value()
        
        self.script_manager.player.play(self.current_actions, repeat, speed)
        
        self.btn_play.setEnabled(False)
        self.btn_stop.setEnabled(True)
        self.btn_pause.setEnabled(True)
        self.btn_record.setEnabled(False)
        self.play_status.setText("播放中...")
        self.play_status.setStyleSheet("color: #27ae60; font-weight: bold;")
        self.status_label.setText("正在执行脚本...")
        
        self.progress_bar.setVisible(True)
        total = len(self.current_actions) * min(repeat, 1)
        self.progress_bar.setMaximum(total if not self.chk_infinite.isChecked() else 100)
        self.progress_bar.setValue(0)
        
        self.log(f"开始播放脚本 (重复 {repeat if not self.chk_infinite.isChecked() else '无限'} 次, 速度 {speed}x)")
    
    def _on_stop_clicked(self):
        self.script_manager.player.stop()
        if self.interpreter:
            self.interpreter.stop()
        self._reset_play_state()
        self.log("脚本已停止")
    
    def _on_pause_toggled(self, checked: bool):
        if checked:
            self.script_manager.player.pause()
            self.btn_pause.setText("继续")
            self.play_status.setText("已暂停")
            self.play_status.setStyleSheet("color: #f39c12; font-weight: bold;")
            self.log("脚本已暂停")
        else:
            self.script_manager.player.resume()
            self.btn_pause.setText("暂停")
            self.play_status.setText("播放中...")
            self.play_status.setStyleSheet("color: #27ae60; font-weight: bold;")
            self.log("脚本已继续")
    
    def _on_action_start(self, index: int, action: Action):
        self.status_label.setText(f"执行: {action.action_type}")
        if not self.chk_infinite.isChecked():
            current = self.progress_bar.value() + 1
            self.progress_bar.setValue(current)
    
    def _on_action_end(self, index: int, action: Action):
        pass
    
    def _on_script_end(self):
        self._reset_play_state()
        self.log("脚本执行完成")
        if self._tray_icon:
            self._tray_icon.notify("脚本执行完成", "脚本已成功执行完毕")
    
    def _reset_play_state(self):
        self.btn_play.setEnabled(len(self.current_actions) > 0)
        self.btn_stop.setEnabled(False)
        self.btn_pause.setEnabled(False)
        self.btn_pause.setChecked(False)
        self.btn_pause.setText("暂停")
        self.btn_record.setEnabled(True)
        self.play_status.setText("未播放")
        self.play_status.setStyleSheet("color: #7f8c8d;")
        self.status_label.setText("就绪")
        self.progress_bar.setVisible(False)
    
    # ========== 调试相关 ==========
    
    def _on_debug_start(self):
        """开始调试（运行到断点或结束）"""
        if not CODE_EDITOR_AVAILABLE:
            QMessageBox.warning(self, "警告", "CodeEditor 模块不可用，调试功能受限")
            return
        self._debug_mode = True
        self._debug_running = True
        self.debug_status.setText("调试中")
        self.debug_status.setStyleSheet("color: #9b59b6; font-weight: bold;")
        self.log("开始调试...")
        # 简化版：直接运行代码并在每行模拟断点检查
        self._on_run_code()
    
    def _on_debug_step(self):
        """单步执行下一行"""
        if not self._debug_mode:
            QMessageBox.information(self, "提示", "请先开始调试 (F5)")
            return
        self.log("单步执行...")
        # 简化版：提示用户单步功能需要完整调试器支持
        QMessageBox.information(self, "单步执行", "单步执行功能需要完整调试器支持。\n当前为简化版调试。")
    
    def _on_debug_stop(self):
        """停止调试"""
        self._debug_mode = False
        self._debug_running = False
        self.debug_status.setText("")
        self.debug_status.setStyleSheet("color: #9b59b6;")
        if CODE_EDITOR_AVAILABLE:
            self.code_editor.clear_current_line()
        self._on_stop_code()
        self.log("调试已停止")
    
    def _on_toggle_breakpoint(self):
        """切换当前行断点"""
        if not CODE_EDITOR_AVAILABLE:
            QMessageBox.warning(self, "警告", "CodeEditor 模块不可用")
            return
        cursor = self.code_editor.textCursor()
        line = cursor.blockNumber()
        self.code_editor.toggle_breakpoint(line)
    
    def _on_clear_breakpoints(self):
        """清除所有断点"""
        if not CODE_EDITOR_AVAILABLE:
            return
        self.code_editor.clear_all_breakpoints()
        self.log("已清除所有断点")
    
    def _on_breakpoint_toggled(self, line: int, enabled: bool):
        """断点切换回调"""
        self.log(f"{'设置' if enabled else '取消'}断点: 第 {line + 1} 行")
    
    def _update_var_watch(self):
        """更新变量监视面板"""
        if not self._debug_vars:
            self.var_watch.setText("暂无变量")
            return
        lines = []
        for name, value in self._debug_vars.items():
            lines.append(f"{name} = {value}")
        self.var_watch.setText("\n".join(lines))
    
    # ========== 文件操作 ==========
    
    def _on_new_script(self):
        self.current_actions = []
        self.current_script_name = "未命名脚本"
        self.table_actions.clear_actions()
        self.table_actions.set_actions_ref(self.current_actions)
        if CODE_EDITOR_AVAILABLE:
            self.code_editor.set_text("")
        else:
            self.code_editor.clear()
        self.setWindowTitle(f"AutoClicker v2.0 - {self.current_script_name}")
        self.log("新建脚本")
    
    def _on_open_script(self):
        filepath, _ = QFileDialog.getOpenFileName(
            self, "打开脚本", "", "JSON 文件 (*.json);;脚本代码 (*.txt)"
        )
        if filepath:
            try:
                if filepath.endswith('.txt'):
                    with open(filepath, 'r', encoding='utf-8') as f:
                        code = f.read()
                    if CODE_EDITOR_AVAILABLE:
                        self.code_editor.set_text(code)
                    else:
                        self.code_editor.setText(code)
                    self.tab_editor.setCurrentIndex(1)
                    self.log(f"已加载脚本代码: {filepath}")
                else:
                    name, actions = self.script_manager.load_script(filepath)
                    self.current_script_name = name
                    self.current_actions = actions
                    self.table_actions.set_actions_ref(self.current_actions)
                    self.table_actions.update_actions(actions)
                    self.setWindowTitle(f"AutoClicker v2.0 - {name}")
                    self.btn_play.setEnabled(len(actions) > 0)
                    self.log(f"已加载脚本: {name} ({len(actions)} 个步骤)")
            except Exception as e:
                QMessageBox.critical(self, "错误", f"加载脚本失败: {e}")
    
    def _on_save_script(self):
        if not self.current_actions:
            QMessageBox.warning(self, "警告", "没有可保存的脚本步骤")
            return
        filepath, _ = QFileDialog.getSaveFileName(
            self, "保存脚本", f"{self.current_script_name}.json", "JSON 文件 (*.json)"
        )
        if filepath:
            try:
                self.script_manager.save_script(
                    self.current_script_name, self.current_actions, filepath
                )
                self.log(f"脚本已保存: {filepath}")
            except Exception as e:
                QMessageBox.critical(self, "错误", f"保存脚本失败: {e}")
    
    def _on_export_code(self):
        """将步骤导出为脚本代码"""
        if not self.current_actions:
            QMessageBox.warning(self, "警告", "没有可导出的步骤")
            return
        if not INTERPRETER_AVAILABLE:
            QMessageBox.warning(self, "警告", "脚本解释器模块不可用")
            return
        
        code = self.interpreter.actions_to_script(self.current_actions)
        if CODE_EDITOR_AVAILABLE:
            self.code_editor.set_text(code)
        else:
            self.code_editor.setText(code)
        self.tab_editor.setCurrentIndex(1)
        self.log("已将步骤导出为脚本代码")
    
    def _on_import_code(self):
        """从代码导入（执行代码生成动作）"""
        QMessageBox.information(self, "提示", 
            "代码导入功能会执行脚本代码。\n"
            "脚本代码中的键鼠命令将被录制为步骤。\n"
            "此功能需要脚本解释器支持。")
    
    # ========== 编辑操作 ==========
    
    def _on_clear_actions(self):
        if self.current_actions:
            reply = QMessageBox.question(
                self, "确认", "确定要清空所有步骤吗？",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
            )
            if reply == QMessageBox.StandardButton.Yes:
                self.current_actions = []
                self.table_actions.clear_actions()
                self.table_actions.set_actions_ref(self.current_actions)
                self.btn_play.setEnabled(False)
                self.log("已清空所有步骤")
    
    def _on_insert_delay(self):
        delay, ok = QInputDialog.getDouble(self, "插入延时", "延时时间（秒）:", 0.5, 0.01, 60, 2)
        if ok and self.current_actions:
            ts = self.current_actions[-1].timestamp + delay if self.current_actions else delay
            self.current_actions.append(Action(
                action_type=ActionType.DELAY.value, timestamp=ts, params={"seconds": delay}
            ))
            self.table_actions.update_actions(self.current_actions)
            self.btn_play.setEnabled(True)
    
    def _on_insert_click(self):
        x, ok1 = QInputDialog.getInt(self, "插入鼠标点击", "X 坐标:", 0, 0, 9999)
        if not ok1:
            return
        y, ok2 = QInputDialog.getInt(self, "插入鼠标点击", "Y 坐标:", 0, 0, 9999)
        if not ok2:
            return
        ts = self.current_actions[-1].timestamp + 0.1 if self.current_actions else 0.1
        self.current_actions.append(Action(
            action_type=ActionType.MOUSE_CLICK.value, timestamp=ts,
            params={"x": x, "y": y, "button": "left", "pressed": True}
        ))
        self.current_actions.append(Action(
            action_type=ActionType.MOUSE_CLICK.value, timestamp=ts + 0.05,
            params={"x": x, "y": y, "button": "left", "pressed": False}
        ))
        self.table_actions.update_actions(self.current_actions)
        self.btn_play.setEnabled(True)
    
    def _on_insert_key(self):
        key, ok = QInputDialog.getText(self, "插入按键", "按键名称 (如 a, enter, ctrl):")
        if ok and key:
            ts = self.current_actions[-1].timestamp + 0.1 if self.current_actions else 0.1
            self.current_actions.append(Action(
                action_type=ActionType.KEY_DOWN.value, timestamp=ts, params={"key": key}
            ))
            self.current_actions.append(Action(
                action_type=ActionType.KEY_UP.value, timestamp=ts + 0.05, params={"key": key}
            ))
            self.table_actions.update_actions(self.current_actions)
            self.btn_play.setEnabled(True)
    
    def _on_optimize_script(self):
        """优化脚本 - 合并冗余步骤"""
        if not self.current_actions:
            return
        original = len(self.current_actions)
        optimized = []
        i = 0
        while i < len(self.current_actions):
            action = self.current_actions[i]
            # 跳过连续的鼠标移动（只保留最后一个）
            if (action.action_type == ActionType.MOUSE_MOVE.value and
                i + 1 < len(self.current_actions) and
                self.current_actions[i + 1].action_type == ActionType.MOUSE_MOVE.value):
                i += 1
                continue
            optimized.append(action)
            i += 1
        self.current_actions = optimized
        self.table_actions.update_actions(self.current_actions)
        removed = original - len(self.current_actions)
        self.log(f"优化完成: 移除了 {removed} 个冗余步骤")
    
    # ========== 代码执行 ==========
    
    def _on_run_code(self):
        """运行代码编辑器中的脚本"""
        if not INTERPRETER_AVAILABLE:
            QMessageBox.warning(self, "警告", "脚本解释器模块不可用")
            return
        
        if CODE_EDITOR_AVAILABLE:
            code = self.code_editor.get_text().strip()
        else:
            code = self.code_editor.toPlainText().strip()
        if not code:
            QMessageBox.warning(self, "警告", "代码编辑器为空")
            return
        
        self.log("开始执行脚本代码...")
        self.btn_stop.setEnabled(True)
        
        def on_done():
            self._reset_play_state()
        
        self.interpreter.run_async(code, callback=on_done)
    
    def _on_stop_code(self):
        if self.interpreter:
            self.interpreter.stop()
        self._reset_play_state()
        self.log("脚本执行已停止")
    
    # ========== Tab 切换 ==========
    
    def _on_tab_changed(self, index: int):
        """Tab 切换时同步数据"""
        if index == 0:
            # 切换到步骤列表
            self.table_actions.update_actions(self.current_actions)
        elif index == 1:
            # 切换到代码编辑 - 如果代码为空且有步骤，自动生成代码
            code_text = ""
            if CODE_EDITOR_AVAILABLE:
                code_text = self.code_editor.get_text().strip()
            else:
                code_text = self.code_editor.toPlainText().strip()
            if not code_text and self.current_actions:
                if INTERPRETER_AVAILABLE:
                    code = self.interpreter.actions_to_script(self.current_actions)
                    if CODE_EDITOR_AVAILABLE:
                        self.code_editor.set_text(code)
                    else:
                        self.code_editor.setText(code)
    
    # ========== 新增模块功能 ==========
    
    def _on_backend_input_test(self):
        """后台输入测试"""
        if not BACKEND_INPUT_AVAILABLE:
            QMessageBox.warning(self, "警告", "后台输入模块不可用")
            return
        bi = get_backend_input()
        hwnd_str, ok = QInputDialog.getText(self, "后台输入测试", "输入目标窗口句柄 (0 表示当前前台窗口):")
        if not ok:
            return
        try:
            hwnd = int(hwnd_str) if hwnd_str else 0
            if hwnd:
                bi.bind_window(hwnd)
            # 简单测试：发送一个 'a' 键
            result = bi.send_key(hwnd or bi.get_bound_window(), "a")
            self.log(f"后台输入测试: {'成功' if result else '失败'}")
        except Exception as e:
            QMessageBox.critical(self, "错误", f"后台输入测试失败: {e}")
    
    def _on_thread_manager(self):
        """多线程管理"""
        if not THREAD_MANAGER_AVAILABLE:
            QMessageBox.warning(self, "警告", "多线程管理模块不可用")
            return
        tm = get_thread_manager()
        dialog = QDialog(self)
        dialog.setWindowTitle("多线程管理")
        dialog.setMinimumSize(500, 350)
        layout = QVBoxLayout(dialog)
        
        table = QTableWidget()
        table.setColumnCount(4)
        table.setHorizontalHeaderLabels(["ID", "名称", "运行中", "存活"])
        table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        
        def refresh():
            tm.cleanup_finished()
            threads = tm.list_threads()
            table.setRowCount(len(threads))
            for i, t in enumerate(threads):
                table.setItem(i, 0, QTableWidgetItem(str(t["thread_id"])))
                table.setItem(i, 1, QTableWidgetItem(t["name"]))
                table.setItem(i, 2, QTableWidgetItem("是" if t["is_running"] else "否"))
                table.setItem(i, 3, QTableWidgetItem("是" if t["is_alive"] else "否"))
        
        refresh()
        layout.addWidget(table)
        
        btn_layout = QHBoxLayout()
        btn_refresh = QPushButton("刷新")
        btn_refresh.clicked.connect(refresh)
        btn_stop = QPushButton("停止选中线程")
        btn_stop_all = QPushButton("停止全部")
        btn_close = QPushButton("关闭")
        btn_close.clicked.connect(dialog.reject)
        btn_layout.addStretch()
        btn_layout.addWidget(btn_refresh)
        btn_layout.addWidget(btn_stop)
        btn_layout.addWidget(btn_stop_all)
        btn_layout.addWidget(btn_close)
        layout.addLayout(btn_layout)
        
        def stop_selected():
            row = table.currentRow()
            if row >= 0:
                tid = int(table.item(row, 0).text())
                tm.stop_thread(tid)
                refresh()
                self.log(f"已停止线程 ID={tid}")
        
        def stop_all():
            tm.stop_all_threads()
            refresh()
            self.log("已停止所有线程")
        
        btn_stop.clicked.connect(stop_selected)
        btn_stop_all.clicked.connect(stop_all)
        dialog.exec()
    
    def _on_packager(self):
        """打包为小精灵"""
        if not PACKAGER_AVAILABLE:
            QMessageBox.warning(self, "警告", "打包模块不可用")
            return
        filepath, _ = QFileDialog.getOpenFileName(self, "选择要打包的脚本", "", "Python 脚本 (*.py);;所有文件 (*)")
        if not filepath:
            return
        output, _ = QFileDialog.getSaveFileName(self, "保存位置", "AutoScript.exe", "可执行文件 (*.exe);;批处理 (*.bat)")
        if not output:
            return
        packager = ScriptPackager()
        ok = packager.pack(filepath, output, config={"name": os.path.basename(output)})
        if ok:
            self.log(f"打包成功: {output}")
            QMessageBox.information(self, "打包完成", f"已成功打包到:\n{output}")
        else:
            QMessageBox.critical(self, "打包失败", "打包过程中出现错误，请查看日志。")
    
    def _on_ocr(self):
        """OCR 文字识别"""
        if not OCR_ENGINE_AVAILABLE:
            QMessageBox.warning(self, "警告", "OCR 引擎模块不可用")
            return
        engine = OcrEngine()
        if not engine.is_available():
            QMessageBox.warning(self, "警告", "没有可用的 OCR 引擎，请安装 easyocr 或 pytesseract")
            return
        region_str, ok = QInputDialog.getText(
            self, "OCR 识别", "输入屏幕区域 (left,top,right,bottom)，留空识别全屏:"
        )
        if not ok:
            return
        region = None
        if region_str.strip():
            try:
                parts = [int(x.strip()) for x in region_str.split(",")]
                if len(parts) == 4:
                    region = tuple(parts)
            except Exception:
                pass
        self.log("正在进行 OCR 识别...")
        text = engine.recognize_screen(region=region)
        self.log(f"OCR 识别结果: {text[:200]}{'...' if len(text) > 200 else ''}")
        # 显示结果对话框
        dialog = QDialog(self)
        dialog.setWindowTitle("OCR 识别结果")
        dialog.setMinimumSize(400, 300)
        layout = QVBoxLayout(dialog)
        text_edit = QTextEdit()
        text_edit.setPlainText(text)
        layout.addWidget(text_edit)
        btn = QPushButton("关闭")
        btn.clicked.connect(dialog.reject)
        layout.addWidget(btn)
        dialog.exec()
    
    def _on_plugin_manager(self):
        """插件管理器"""
        if not PLUGIN_SYSTEM_AVAILABLE or not self.plugin_manager:
            QMessageBox.warning(self, "警告", "插件系统模块不可用")
            return
        dialog = QDialog(self)
        dialog.setWindowTitle("插件管理器")
        dialog.setMinimumSize(500, 400)
        layout = QVBoxLayout(dialog)
        
        table = QTableWidget()
        table.setColumnCount(4)
        table.setHorizontalHeaderLabels(["名称", "版本", "作者", "方法数"])
        table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        
        def refresh():
            plugins = self.plugin_manager.list_plugins()
            table.setRowCount(len(plugins))
            for i, p in enumerate(plugins):
                table.setItem(i, 0, QTableWidgetItem(p["name"]))
                table.setItem(i, 1, QTableWidgetItem(p["version"]))
                table.setItem(i, 2, QTableWidgetItem(p["author"]))
                table.setItem(i, 3, QTableWidgetItem(str(len(p["methods"]))))
        
        refresh()
        layout.addWidget(table)
        
        btn_layout = QHBoxLayout()
        btn_load = QPushButton("从文件加载插件")
        btn_refresh = QPushButton("刷新")
        btn_test = QPushButton("测试调用")
        btn_close = QPushButton("关闭")
        btn_close.clicked.connect(dialog.reject)
        btn_layout.addStretch()
        btn_layout.addWidget(btn_load)
        btn_layout.addWidget(btn_refresh)
        btn_layout.addWidget(btn_test)
        btn_layout.addWidget(btn_close)
        layout.addLayout(btn_layout)
        
        def load_from_file():
            filepath, _ = QFileDialog.getOpenFileName(dialog, "选择插件文件", "", "Python 文件 (*.py)")
            if filepath:
                ok = self.plugin_manager.load_plugin_from_file(filepath)
                refresh()
                self.log(f"加载插件 {'成功' if ok else '失败'}: {filepath}")
        
        def test_call():
            row = table.currentRow()
            if row < 0:
                return
            name = table.item(row, 0).text()
            methods = self.plugin_manager.get_plugin(name).get_methods()
            if methods:
                method = methods[0]
                try:
                    result = self.plugin_manager.call_plugin_method(name, method)
                    QMessageBox.information(dialog, "测试调用", f"插件: {name}\n方法: {method}\n结果: {result}")
                except Exception as e:
                    QMessageBox.warning(dialog, "调用失败", str(e))
        
        btn_load.clicked.connect(load_from_file)
        btn_refresh.clicked.connect(refresh)
        btn_test.clicked.connect(test_call)
        dialog.exec()
    
    # ========== 工具窗口 ==========
    
    def _on_open_grab_tool(self):
        """打开按键抓抓工具"""
        if not GRAB_TOOL_AVAILABLE:
            QMessageBox.warning(self, "警告", "按键抓抓模块不可用")
            return
        if self._grab_tool is None or not self._grab_tool.isVisible():
            self._grab_tool = GrabToolDialog(self)
        self._grab_tool.show()
        self._grab_tool.raise_()
    
    def _on_open_script_library(self):
        """打开脚本库"""
        if not LIBRARY_AVAILABLE:
            QMessageBox.warning(self, "警告", "脚本库模块不可用")
            return
        if self._script_library is None or not self._script_library.isVisible():
            self._script_library = ScriptLibraryDialog(self)
            self._script_library.script_selected.connect(self._on_library_script_selected)
            self._script_library.script_run_requested.connect(self._on_library_run_script)
        self._script_library.show()
        self._script_library.raise_()
    
    def _on_library_script_selected(self, filepath: str):
        """脚本库选中脚本"""
        try:
            name, actions = self.script_manager.load_script(filepath)
            self.current_script_name = name
            self.current_actions = actions
            self.table_actions.set_actions_ref(self.current_actions)
            self.table_actions.update_actions(actions)
            self.setWindowTitle(f"AutoClicker v2.0 - {name}")
            self.btn_play.setEnabled(len(actions) > 0)
            self.log(f"从脚本库加载: {name} ({len(actions)} 个步骤)")
        except Exception as e:
            QMessageBox.critical(self, "错误", f"加载脚本失败: {e}")
    
    def _on_library_run_script(self, filepath: str):
        """脚本库请求运行脚本"""
        self._on_library_script_selected(filepath)
        if self.current_actions:
            self._on_play_clicked()
    
    # ========== 窗口管理 ==========
    
    def _on_list_windows(self):
        """枚举所有窗口"""
        if not WINDOW_MGR_AVAILABLE or not self.window_manager:
            return
        windows = self.window_manager.list_all_windows()
        if not windows:
            self.log("未找到可见窗口")
            return
        
        # 显示窗口列表对话框
        dialog = QDialog(self)
        dialog.setWindowTitle("窗口列表")
        dialog.setMinimumSize(500, 400)
        layout = QVBoxLayout(dialog)
        
        table = QTableWidget()
        table.setColumnCount(3)
        table.setHorizontalHeaderLabels(["句柄", "标题", "类名"])
        table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        table.setRowCount(len(windows))
        
        for i, w in enumerate(windows):
            table.setItem(i, 0, QTableWidgetItem(str(w.get("hwnd", ""))))
            table.setItem(i, 1, QTableWidgetItem(w.get("title", "")))
            table.setItem(i, 2, QTableWidgetItem(w.get("class_name", "")))
        
        table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        table.doubleClicked.connect(lambda: dialog.accept())
        layout.addWidget(table)
        
        btn_layout = QHBoxLayout()
        btn_copy = QPushButton("复制句柄")
        btn_copy.clicked.connect(lambda: self._copy_to_clipboard(
            str(windows[table.currentRow()].get("hwnd", "")) if table.currentRow() >= 0 else ""
        ))
        btn_close = QPushButton("关闭")
        btn_close.clicked.connect(dialog.reject)
        btn_layout.addStretch()
        btn_layout.addWidget(btn_copy)
        btn_layout.addWidget(btn_close)
        layout.addLayout(btn_layout)
        
        dialog.exec()
    
    def _on_find_window(self):
        """查找窗口"""
        if not WINDOW_MGR_AVAILABLE or not self.window_manager:
            return
        keyword, ok = QInputDialog.getText(self, "查找窗口", "输入窗口标题关键字:")
        if ok and keyword:
            windows = self.window_manager.find_windows_by_title(keyword)
            if windows:
                for w in windows:
                    self.log(f"找到窗口: [{w['hwnd']}] {w['title']}")
            else:
                self.log(f"未找到包含 '{keyword}' 的窗口")
    
    def _on_activate_window(self):
        """激活窗口"""
        if not WINDOW_MGR_AVAILABLE or not self.window_manager:
            return
        hwnd_str, ok = QInputDialog.getText(self, "激活窗口", "输入窗口句柄:")
        if ok and hwnd_str:
            try:
                hwnd = int(hwnd_str)
                title = self.window_manager.get_window_title(hwnd)
                if self.window_manager.activate_window(hwnd):
                    self.log(f"已激活窗口: [{hwnd}] {title}")
                else:
                    self.log(f"激活窗口失败: [{hwnd}]")
            except ValueError:
                QMessageBox.warning(self, "错误", "请输入有效的窗口句柄（整数）")
    
    # ========== 定时任务 ==========
    
    def _on_open_scheduler(self):
        """打开定时任务管理"""
        if not SCHEDULER_AVAILABLE:
            QMessageBox.warning(self, "警告", "定时任务模块不可用")
            return
        
        dialog = QDialog(self)
        dialog.setWindowTitle("定时任务管理")
        dialog.setMinimumSize(600, 400)
        layout = QVBoxLayout(dialog)
        
        # 任务列表
        table = QTableWidget()
        table.setColumnCount(6)
        table.setHorizontalHeaderLabels(["名称", "脚本路径", "触发类型", "触发时间", "下次执行", "状态"])
        table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        
        tasks = self.scheduler.get_tasks()
        table.setRowCount(len(tasks))
        for i, task in enumerate(tasks):
            table.setItem(i, 0, QTableWidgetItem(task.name))
            table.setItem(i, 1, QTableWidgetItem(task.script_path))
            table.setItem(i, 2, QTableWidgetItem(task.trigger_type))
            table.setItem(i, 3, QTableWidgetItem(task.trigger_time))
            table.setItem(i, 4, QTableWidgetItem(
                task.next_run.strftime("%Y-%m-%d %H:%M:%S") if task.next_run else "-"
            ))
            table.setItem(i, 5, QTableWidgetItem("启用" if task.enabled else "禁用"))
        
        layout.addWidget(table)
        
        # 操作按钮
        btn_layout = QHBoxLayout()
        btn_add = QPushButton("添加任务")
        btn_remove = QPushButton("删除任务")
        btn_refresh = QPushButton("刷新")
        btn_close = QPushButton("关闭")
        btn_layout.addStretch()
        btn_layout.addWidget(btn_add)
        btn_layout.addWidget(btn_remove)
        btn_layout.addWidget(btn_refresh)
        btn_layout.addWidget(btn_close)
        layout.addLayout(btn_layout)
        
        def refresh():
            tasks = self.scheduler.get_tasks()
            table.setRowCount(len(tasks))
            for i, task in enumerate(tasks):
                table.setItem(i, 0, QTableWidgetItem(task.name))
                table.setItem(i, 1, QTableWidgetItem(task.script_path))
                table.setItem(i, 2, QTableWidgetItem(task.trigger_type))
                table.setItem(i, 3, QTableWidgetItem(task.trigger_time))
                table.setItem(i, 4, QTableWidgetItem(
                    task.next_run.strftime("%Y-%m-%d %H:%M:%S") if task.next_run else "-"
                ))
                table.setItem(i, 5, QTableWidgetItem("启用" if task.enabled else "禁用"))
        
        btn_refresh.clicked.connect(refresh)
        btn_close.clicked.connect(dialog.reject)
        
        def add_task():
            name, ok1 = QInputDialog.getText(dialog, "添加定时任务", "任务名称:")
            if not ok1 or not name:
                return
            filepath, _ = QFileDialog.getOpenFileName(dialog, "选择脚本", "", "JSON 文件 (*.json)")
            if not filepath:
                return
            
            task = ScheduledTask(
                name=name,
                script_path=filepath,
                enabled=True,
                trigger_type="daily",
                trigger_time="08:00",
                on_trigger=lambda fp=filepath: self._on_library_run_script(fp)
            )
            self.scheduler.add_task(task)
            refresh()
            self.log(f"已添加定时任务: {name}")
        
        btn_add.clicked.connect(add_task)
        
        def remove_task():
            row = table.currentRow()
            if row >= 0:
                name = table.item(row, 0).text()
                self.scheduler.remove_task(name)
                refresh()
                self.log(f"已删除定时任务: {name}")
        
        btn_remove.clicked.connect(remove_task)
        
        dialog.exec()
    
    # ========== 热键设置 ==========
    
    def _on_hotkey_settings(self):
        dialog = HotkeyDialog(self)
        dialog.record_key.setCurrentText(self.record_hotkey.upper())
        dialog.play_key.setCurrentText(self.play_hotkey.upper())
        dialog.stop_key.setCurrentText(self.stop_hotkey.upper())
        
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.hotkey_manager.stop_listening()
            self.record_hotkey = dialog.record_key.currentText().lower()
            self.play_hotkey = dialog.play_key.currentText().lower()
            self.stop_hotkey = dialog.stop_key.currentText().lower()
            
            self.btn_record.setText(f"开始录制 ({self.record_hotkey.upper()})")
            self.btn_play.setText(f"播放脚本 ({self.play_hotkey.upper()})")
            self.btn_stop.setText(f"停止 ({self.stop_hotkey.upper()})")
            
            self.hotkey_manager.clear()
            self.hotkey_manager.register_hotkey(self.record_hotkey, self._hotkey_record)
            self.hotkey_manager.register_hotkey(self.play_hotkey, self._hotkey_play)
            self.hotkey_manager.register_hotkey(self.stop_hotkey, self._hotkey_stop)
            self.hotkey_manager.start_listening()
            self.log(f"热键已更新: 录制={self.record_hotkey.upper()}, 播放={self.play_hotkey.upper()}, 停止={self.stop_hotkey.upper()}")
    
    # ========== 窗口操作 ==========
    
    def _show_window(self):
        self.show()
        self.raise_()
        self.activateWindow()
    
    def _on_exit(self):
        if self._tray_icon:
            self.hide()
        else:
            self._force_quit()
    
    def _force_quit(self):
        if self.script_manager.recorder.is_recording:
            self.script_manager.recorder.stop_recording()
        if self.script_manager.player.is_playing:
            self.script_manager.player.stop()
        if self.interpreter:
            self.interpreter.stop()
        if self.scheduler:
            self.scheduler.stop()
        self.hotkey_manager.stop_listening()
        QApplication.quit()
    
    def closeEvent(self, event):
        """关闭事件 - 最小化到托盘"""
        if self._tray_icon:
            event.ignore()
            self.hide()
            if self._tray_icon:
                self._tray_icon.notify("AutoClicker", "程序已最小化到系统托盘")
        else:
            self._force_quit()
            event.accept()
    
    def _on_about(self):
        QMessageBox.about(
            self,
            "关于 AutoClicker",
            "<h2>AutoClicker v3.0</h2>"
            "<p>类似按键精灵的 Windows 自动化工具</p>"
            "<p></p>"
            "<p><b>核心功能:</b></p>"
            "<ul>"
            "<li>脚本录制与回放（普通/智能AI录制）</li>"
            "<li>脚本代码编辑器（语法高亮/断点调试/代码折叠）</li>"
            "<li>按键抓抓工具（截图取色/坐标抓取/图像截取）</li>"
            "<li>全局热键控制</li>"
            "<li>多脚本库管理</li>"
            "<li>定时任务调度</li>"
            "<li>窗口管理（查找/激活/枚举）</li>"
            "<li>系统托盘后台运行</li>"
            "<li>后台键鼠模拟（绑定窗口句柄）</li>"
            "<li>多线程脚本执行</li>"
            "<li>小精灵打包发布</li>"
            "<li>OCR 文字识别</li>"
            "<li>插件系统（Plugin.XXX 调用）</li>"
            "<li>YOLO AI 目标检测</li>"
            "<li>版本控制（Git集成）</li>"
            "<li>云同步与脚本市场</li>"
            "<li>性能分析与内存优化</li>"
            "<li>自动化测试套件</li>"
            "</ul>"
        )
    
    # ========== AI 功能 ==========
    
    def _on_ai_detect(self):
        """AI 目标检测"""
        if not AI_DETECTOR_AVAILABLE or not self.ai_detector:
            QMessageBox.warning(self, "警告", "AI 检测模块不可用")
            return
        if not self.ai_detector.is_available():
            QMessageBox.warning(self, "警告", "AI 模型未加载，请安装 ultralytics 或 onnxruntime")
            return
        self.log("正在进行 AI 目标检测...")
        results = self.ai_detector.detect_screen()
        if results:
            self.log(f"检测到 {len(results)} 个目标:")
            for r in results[:10]:
                self.log(f"  - {r['class']} ({r['confidence']:.2f}) @ ({r['center'][0]}, {r['center'][1]})")
        else:
            self.log("未检测到目标")
    
    def _on_ai_click(self):
        """AI 智能点击"""
        if not AI_DETECTOR_AVAILABLE or not self.ai_detector:
            QMessageBox.warning(self, "警告", "AI 检测模块不可用")
            return
        label, ok = QInputDialog.getText(self, "AI 智能点击", "输入目标标签 (如 button, textbox):")
        if ok and label:
            self.log(f"正在查找并点击: {label}")
            result = self.ai_detector.click_on(label)
            self.log(f"点击结果: {'成功' if result else '失败'}")
    
    def _on_smart_record(self):
        """智能录制"""
        if not SMART_RECORDER_AVAILABLE or not self.smart_recorder:
            QMessageBox.warning(self, "警告", "智能录制模块不可用")
            return
        reply = QMessageBox.question(
            self, "智能录制", "智能录制将使用 AI 识别 UI 元素并生成语义化脚本。\n是否开始？",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if reply == QMessageBox.StandardButton.Yes:
            self.log("开始智能录制...")
            self.smart_recorder.start_smart_recording()
            QMessageBox.information(self, "智能录制", "正在进行智能录制，请执行操作...\n点击确定停止录制。")
            actions = self.smart_recorder.stop_smart_recording()
            self.current_actions = actions
            self.table_actions.set_actions_ref(self.current_actions)
            self.table_actions.update_actions(actions)
            self.btn_play.setEnabled(len(actions) > 0)
            # 生成语义化代码
            code = self.smart_recorder.generate_semantic_script(actions)
            if CODE_EDITOR_AVAILABLE:
                self.code_editor.set_text(code)
            else:
                self.code_editor.setText(code)
            self.tab_editor.setCurrentIndex(1)
            self.log(f"智能录制完成，共 {len(actions)} 个步骤")
    
    # ========== 版本控制 ==========
    
    def _on_vc_commit(self):
        """提交版本"""
        if not VERSION_CTRL_AVAILABLE or not self.version_control:
            QMessageBox.warning(self, "警告", "版本控制模块不可用")
            return
        filepath, _ = QFileDialog.getOpenFileName(self, "选择要提交的脚本", "", "JSON 文件 (*.json)")
        if not filepath:
            return
        message, ok = QInputDialog.getText(self, "提交版本", "输入提交说明:")
        if ok and message:
            self.version_control.init_repo(filepath)
            version = self.version_control.commit(filepath, message)
            self.log(f"已提交版本: {version}")
            QMessageBox.information(self, "提交成功", f"版本号: {version}")
    
    def _on_vc_history(self):
        """版本历史"""
        if not VERSION_CTRL_AVAILABLE or not self.version_control:
            QMessageBox.warning(self, "警告", "版本控制模块不可用")
            return
        filepath, _ = QFileDialog.getOpenFileName(self, "选择脚本", "", "JSON 文件 (*.json)")
        if not filepath:
            return
        history = self.version_control.get_history(filepath)
        if not history:
            QMessageBox.information(self, "版本历史", "暂无版本历史")
            return
        dialog = QDialog(self)
        dialog.setWindowTitle("版本历史")
        dialog.setMinimumSize(600, 400)
        layout = QVBoxLayout(dialog)
        table = QTableWidget()
        table.setColumnCount(4)
        table.setHorizontalHeaderLabels(["版本号", "时间", "说明", "变更"])
        table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        table.setRowCount(len(history))
        for i, h in enumerate(history):
            table.setItem(i, 0, QTableWidgetItem(h.get("version", "")))
            table.setItem(i, 1, QTableWidgetItem(h.get("timestamp", "")))
            table.setItem(i, 2, QTableWidgetItem(h.get("message", "")))
            changes = h.get("changes", {})
            table.setItem(i, 3, QTableWidgetItem(f"+{changes.get('added', 0)} -{changes.get('removed', 0)}"))
        layout.addWidget(table)
        btn = QPushButton("关闭")
        btn.clicked.connect(dialog.reject)
        layout.addWidget(btn)
        dialog.exec()
    
    # ========== 云同步 ==========
    
    def _on_cloud_backup(self):
        """备份脚本"""
        if not CLOUD_SYNC_AVAILABLE or not self.cloud_sync:
            QMessageBox.warning(self, "警告", "云同步模块不可用")
            return
        filepath, _ = QFileDialog.getOpenFileName(self, "选择要备份的脚本", "", "JSON 文件 (*.json)")
        if not filepath:
            return
        name, ok = QInputDialog.getText(self, "备份脚本", "输入备份名称:")
        if ok and name:
            if self.cloud_sync.backup_script(filepath, name):
                self.log(f"已备份脚本: {name}")
                QMessageBox.information(self, "备份成功", f"脚本已备份: {name}")
            else:
                QMessageBox.critical(self, "备份失败", "备份过程中出现错误")
    
    def _on_cloud_market(self):
        """脚本市场"""
        if not CLOUD_SYNC_AVAILABLE or not self.cloud_sync:
            QMessageBox.warning(self, "警告", "云同步模块不可用")
            return
        dialog = QDialog(self)
        dialog.setWindowTitle("脚本市场")
        dialog.setMinimumSize(700, 500)
        layout = QVBoxLayout(dialog)
        
        # 搜索栏
        search_layout = QHBoxLayout()
        search_edit = QLineEdit()
        search_edit.setPlaceholderText("搜索脚本...")
        search_btn = QPushButton("搜索")
        search_layout.addWidget(search_edit)
        search_layout.addWidget(search_btn)
        layout.addLayout(search_layout)
        
        # 脚本列表
        table = QTableWidget()
        table.setColumnCount(5)
        table.setHorizontalHeaderLabels(["名称", "作者", "分类", "评分", "下载"])
        table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        
        def refresh(query=""):
            scripts = self.cloud_sync.market.search_scripts(query)
            table.setRowCount(len(scripts))
            for i, s in enumerate(scripts):
                table.setItem(i, 0, QTableWidgetItem(s.get("name", "")))
                table.setItem(i, 1, QTableWidgetItem(s.get("author", "")))
                table.setItem(i, 2, QTableWidgetItem(s.get("category", "")))
                table.setItem(i, 3, QTableWidgetItem(str(s.get("rating", 0))))
                table.setItem(i, 4, QTableWidgetItem(str(s.get("downloads", 0))))
        
        refresh()
        layout.addWidget(table)
        
        btn_layout = QHBoxLayout()
        btn_refresh = QPushButton("刷新")
        btn_refresh.clicked.connect(lambda: refresh(search_edit.text()))
        btn_download = QPushButton("下载选中")
        btn_publish = QPushButton("发布脚本")
        btn_close = QPushButton("关闭")
        btn_close.clicked.connect(dialog.reject)
        btn_layout.addStretch()
        btn_layout.addWidget(btn_refresh)
        btn_layout.addWidget(btn_download)
        btn_layout.addWidget(btn_publish)
        btn_layout.addWidget(btn_close)
        layout.addLayout(btn_layout)
        
        def download():
            row = table.currentRow()
            if row >= 0:
                script_id = table.item(row, 0).text()
                path, _ = QFileDialog.getSaveFileName(dialog, "保存脚本", f"{script_id}.json", "JSON 文件 (*.json)")
                if path:
                    if self.cloud_sync.market.download_script(script_id, path):
                        self.log(f"已下载脚本: {script_id}")
                    else:
                        QMessageBox.warning(dialog, "下载失败", "无法下载脚本")
        
        def publish():
            filepath, _ = QFileDialog.getOpenFileName(dialog, "选择脚本", "", "JSON 文件 (*.json)")
            if filepath:
                name = os.path.basename(filepath)
                meta = {"name": name, "author": "User", "category": "通用", "tags": []}
                if self.cloud_sync.market.publish_script(filepath, meta):
                    self.log(f"已发布脚本: {name}")
                    refresh()
                else:
                    QMessageBox.warning(dialog, "发布失败", "无法发布脚本")
        
        btn_download.clicked.connect(download)
        btn_publish.clicked.connect(publish)
        search_btn.clicked.connect(lambda: refresh(search_edit.text()))
        dialog.exec()
    
    # ========== 性能分析 ==========
    
    def _on_perf_profile(self):
        """性能分析"""
        if not PERFORMANCE_AVAILABLE or not self.profiler:
            QMessageBox.warning(self, "警告", "性能分析模块不可用")
            return
        if not self.current_actions:
            QMessageBox.warning(self, "警告", "没有可分析的脚本")
            return
        self.profiler.start_profiling()
        # 模拟执行并分析
        report = self.profiler.stop_profiling()
        dialog = QDialog(self)
        dialog.setWindowTitle("性能分析报告")
        dialog.setMinimumSize(500, 400)
        layout = QVBoxLayout(dialog)
        text = QTextEdit()
        text.setReadOnly(True)
        text.setPlainText(
            f"总执行时间: {report.get('total_time', 0):.3f} 秒\n"
            f"动作数量: {report.get('action_count', 0)}\n"
            f"平均动作时间: {report.get('avg_action_time', 0):.4f} 秒\n"
            f"内存峰值: {report.get('memory_peak_mb', 0):.2f} MB\n"
            f"CPU 使用率: {report.get('cpu_usage_percent', 0):.1f}%\n"
        )
        layout.addWidget(text)
        btn = QPushButton("关闭")
        btn.clicked.connect(dialog.reject)
        layout.addWidget(btn)
        dialog.exec()
    
    def _on_perf_optimize(self):
        """内存优化"""
        if not PERFORMANCE_AVAILABLE:
            QMessageBox.warning(self, "警告", "性能优化模块不可用")
            return
        if not self.current_actions:
            return
        optimizer = MemoryOptimizer()
        suggestions = optimizer.suggest_optimizations(self.current_actions)
        if suggestions:
            self.log("优化建议:")
            for s in suggestions:
                self.log(f"  - {s}")
            reply = QMessageBox.question(
                self, "优化建议", "\n".join(suggestions[:5]) + "\n\n是否应用优化？",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
            )
            if reply == QMessageBox.StandardButton.Yes:
                self.current_actions = optimizer.compact_script(self.current_actions)
                self.table_actions.update_actions(self.current_actions)
                self.log("已应用内存优化")
        else:
            QMessageBox.information(self, "优化", "暂无优化建议")
    
    # ========== 测试套件 ==========
    
    def _on_run_tests(self):
        """运行自动化测试"""
        if not TEST_SUITE_AVAILABLE or not self.test_suite:
            QMessageBox.warning(self, "警告", "测试套件模块不可用")
            return
        self.log("开始运行自动化测试...")
        report = self.test_suite.run_all_tests()
        dialog = QDialog(self)
        dialog.setWindowTitle("测试结果")
        dialog.setMinimumSize(500, 400)
        layout = QVBoxLayout(dialog)
        text = QTextEdit()
        text.setReadOnly(True)
        text.setPlainText(
            f"总计: {report.total}\n"
            f"通过: {report.passed}\n"
            f"失败: {report.failed}\n"
            f"跳过: {report.skipped}\n"
            f"耗时: {report.duration:.3f} 秒\n\n"
            f"详细结果:\n"
        )
        for r in report.results:
            status = "通过" if r.success else "失败"
            text.append(f"  [{status}] {r.name} ({r.duration:.3f}s)\n")
            if r.error:
                text.append(f"    错误: {r.error}\n")
        layout.addWidget(text)
        btn = QPushButton("关闭")
        btn.clicked.connect(dialog.reject)
        layout.addWidget(btn)
        dialog.exec()
        self.log(f"测试完成: {report.passed}/{report.total} 通过")
    
    def _update_status(self):
        """更新状态"""
        try:
            if self.script_manager.recorder.is_recording:
                count = len(self.script_manager.recorder.actions)
                self.record_status.setText(f"录制中... ({count} 步)")
            
            if self.script_manager.player.is_playing:
                if self.script_manager.player.is_paused:
                    self.play_status.setText("已暂停")
                else:
                    self.play_status.setText("播放中...")
            
            # 更新鼠标坐标（播放时跳过，避免与pyautogui操作冲突）
            if not self.script_manager.player.is_playing:
                try:
                    import pyautogui
                    x, y = pyautogui.position()
                    self.mouse_pos_label.setText(f"鼠标: ({x}, {y})")
                except Exception:
                    pass
        except KeyboardInterrupt:
            pass
        except Exception as e:
            logger.error(f"更新状态失败: {e}")
    
    def _copy_to_clipboard(self, text: str):
        """复制文本到剪贴板"""
        clipboard = QApplication.clipboard()
        clipboard.setText(text)
        self.log(f"已复制到剪贴板: {text}")
    
    def log(self, message: str):
        """添加日志"""
        from datetime import datetime
        timestamp = datetime.now().strftime("%H:%M:%S")
        self.text_log.append(f"[{timestamp}] {message}")
        # 自动滚动到底部
        scrollbar = self.text_log.verticalScrollBar()
        scrollbar.setValue(scrollbar.maximum())
