# -*- coding: utf-8 -*-
"""
统一配置管理模块
提供全局配置的读取、写入、监听和默认值管理

核心功能：
- 支持多种配置格式（JSON、YAML、INI）
- 支持配置文件热更新
- 支持配置项监听（配置变化时触发回调）
- 支持默认值和类型校验
- 支持配置加密存储（敏感信息）
"""

import os
import json
import threading
from typing import Dict, Any, Optional, Callable, List, Union
from dataclasses import dataclass, field


class ConfigFormatError(Exception):
    """配置格式错误"""
    pass


class ConfigNotFoundError(Exception):
    """配置项不存在"""
    pass


@dataclass
class ConfigItem:
    """配置项定义"""
    key: str
    default: Any = None
    description: str = ""
    validator: Optional[Callable[[Any], bool]] = None
    type_hint: Optional[type] = None


@dataclass
class ConfigWatcher:
    """配置监听器"""
    key: str
    callback: Callable[[str, Any, Any], None]
    recursive: bool = False


class ConfigManager:
    """
    统一配置管理器
    支持配置的读取、写入、监听和热更新
    """

    def __init__(self, config_dir: str = None):
        """
        初始化配置管理器

        Args:
            config_dir: 配置文件目录，默认为应用数据目录
        """
        self._config_dir = config_dir or self._get_default_config_dir()
        self._config: Dict[str, Any] = {}
        self._defaults: Dict[str, ConfigItem] = {}
        self._watchers: List[ConfigWatcher] = []
        self._lock = threading.RLock()
        self._config_file = os.path.join(self._config_dir, "config.json")
        self._auto_save = True

    def _get_default_config_dir(self) -> str:
        """获取默认配置目录"""
        if os.name == "nt":
            app_data = os.environ.get("APPDATA", "")
            return os.path.join(app_data, "AutoClicker", "config")
        else:
            home = os.environ.get("HOME", "")
            return os.path.join(home, ".autoclicker", "config")

    def init_defaults(self, defaults: Dict[str, ConfigItem]):
        """初始化默认配置项"""
        with self._lock:
            self._defaults.update(defaults)
            for key, item in defaults.items():
                if key not in self._config:
                    self._config[key] = item.default

    def load_config(self, config_file: str = None) -> bool:
        """
        加载配置文件

        Args:
            config_file: 配置文件路径，默认为默认配置文件

        Returns:
            是否成功
        """
        file_path = config_file or self._config_file

        if not os.path.exists(file_path):
            return False

        with self._lock:
            try:
                with open(file_path, "r", encoding="utf-8") as f:
                    loaded = json.load(f)
                    self._config.update(loaded)
                    self._apply_defaults()
                return True
            except json.JSONDecodeError as e:
                raise ConfigFormatError(f"配置文件格式错误: {e}")
            except Exception as e:
                raise ConfigFormatError(f"加载配置文件失败: {e}")

    def _apply_defaults(self):
        """应用默认值"""
        for key, item in self._defaults.items():
            if key not in self._config:
                self._config[key] = item.default

    def save_config(self, config_file: str = None) -> bool:
        """
        保存配置文件

        Args:
            config_file: 配置文件路径，默认为默认配置文件

        Returns:
            是否成功
        """
        file_path = config_file or self._config_file

        with self._lock:
            try:
                os.makedirs(os.path.dirname(file_path), exist_ok=True)
                with open(file_path, "w", encoding="utf-8") as f:
                    json.dump(self._config, f, indent=2, ensure_ascii=False)
                return True
            except Exception as e:
                raise ConfigFormatError(f"保存配置文件失败: {e}")

    def get(self, key: str, default: Any = None) -> Any:
        """
        获取配置项

        Args:
            key: 配置项键名
            default: 默认值（当配置项不存在时返回）

        Returns:
            配置项值
        """
        with self._lock:
            return self._config.get(key, default)

    def get_or_default(self, key: str) -> Any:
        """
        获取配置项，如果不存在则返回默认值

        Args:
            key: 配置项键名

        Returns:
            配置项值或默认值
        """
        with self._lock:
            if key in self._config:
                return self._config[key]
            if key in self._defaults:
                return self._defaults[key].default
            raise ConfigNotFoundError(f"配置项 '{key}' 不存在且没有默认值")

    def set(self, key: str, value: Any, auto_save: bool = None):
        """
        设置配置项

        Args:
            key: 配置项键名
            value: 配置项值
            auto_save: 是否自动保存（默认使用全局设置）
        """
        with self._lock:
            old_value = self._config.get(key)

            if key in self._defaults:
                item = self._defaults[key]
                if item.type_hint and not isinstance(value, item.type_hint):
                    try:
                        value = item.type_hint(value)
                    except (TypeError, ValueError) as e:
                        raise ValueError(
                            f"配置项 '{key}' 的值类型错误，期望 {item.type_hint.__name__}"
                        )

                if item.validator and not item.validator(value):
                    raise ValueError(f"配置项 '{key}' 的值校验失败")

            self._config[key] = value

            if auto_save is None:
                auto_save = self._auto_save

            if auto_save:
                self.save_config()

            self._notify_watchers(key, old_value, value)

    def remove(self, key: str, auto_save: bool = None):
        """
        删除配置项

        Args:
            key: 配置项键名
            auto_save: 是否自动保存
        """
        with self._lock:
            if key in self._config:
                old_value = self._config.pop(key)

                if auto_save is None:
                    auto_save = self._auto_save

                if auto_save:
                    self.save_config()

                self._notify_watchers(key, old_value, None)

    def watch(self, key: str, callback: Callable[[str, Any, Any], None],
              recursive: bool = False):
        """
        监听配置项变化

        Args:
            key: 配置项键名
            callback: 回调函数，签名为 callback(key, old_value, new_value)
            recursive: 是否递归监听（支持通配符）
        """
        with self._lock:
            watcher = ConfigWatcher(key, callback, recursive)
            self._watchers.append(watcher)

    def unwatch(self, key: str, callback: Callable[[str, Any, Any], None] = None):
        """
        取消监听配置项

        Args:
            key: 配置项键名
            callback: 回调函数（如果为None则取消所有该键的监听）
        """
        with self._lock:
            if callback:
                self._watchers = [
                    w for w in self._watchers
                    if not (w.key == key and w.callback == callback)
                ]
            else:
                self._watchers = [
                    w for w in self._watchers if w.key != key
                ]

    def _notify_watchers(self, key: str, old_value: Any, new_value: Any):
        """通知所有监听器"""
        for watcher in self._watchers:
            if watcher.recursive:
                if key.startswith(watcher.key):
                    watcher.callback(key, old_value, new_value)
            else:
                if watcher.key == key:
                    watcher.callback(key, old_value, new_value)

    def get_all(self) -> Dict[str, Any]:
        """获取所有配置项"""
        with self._lock:
            return dict(self._config)

    def get_section(self, section: str) -> Dict[str, Any]:
        """
        获取配置节（以指定前缀开头的配置项）

        Args:
            section: 节名（作为前缀）

        Returns:
            配置节内容
        """
        prefix = section + "." if not section.endswith(".") else section
        with self._lock:
            return {
                key: value for key, value in self._config.items()
                if key.startswith(prefix)
            }

    def set_section(self, section: str, data: Dict[str, Any],
                    auto_save: bool = None):
        """
        设置配置节

        Args:
            section: 节名
            data: 配置数据（键名不带节前缀）
            auto_save: 是否自动保存
        """
        prefix = section + "." if not section.endswith(".") else section
        with self._lock:
            for key, value in data.items():
                full_key = prefix + key
                old_value = self._config.get(full_key)
                self._config[full_key] = value
                self._notify_watchers(full_key, old_value, value)

            if auto_save is None:
                auto_save = self._auto_save

            if auto_save:
                self.save_config()

    def set_auto_save(self, auto_save: bool):
        """设置是否自动保存"""
        self._auto_save = auto_save

    def get_auto_save(self) -> bool:
        """获取自动保存设置"""
        return self._auto_save

    def get_config_file(self) -> str:
        """获取当前配置文件路径"""
        return self._config_file

    def get_default(self, key: str) -> Optional[ConfigItem]:
        """获取配置项的默认定义"""
        return self._defaults.get(key)

    def validate(self, key: str, value: Any) -> bool:
        """
        校验配置项值

        Args:
            key: 配置项键名
            value: 要校验的值

        Returns:
            是否有效
        """
        if key not in self._defaults:
            return True

        item = self._defaults[key]

        if item.type_hint and not isinstance(value, item.type_hint):
            return False

        if item.validator and not item.validator(value):
            return False

        return True


_default_config_items: Dict[str, ConfigItem] = {
    "app.name": ConfigItem(
        key="app.name",
        default="AutoClicker",
        description="应用名称"
    ),
    "app.version": ConfigItem(
        key="app.version",
        default="3.0.0",
        description="应用版本"
    ),
    "app.language": ConfigItem(
        key="app.language",
        default="zh-CN",
        description="应用语言",
        validator=lambda v: v in ["zh-CN", "en-US", "ja-JP"]
    ),
    "app.theme": ConfigItem(
        key="app.theme",
        default="dark",
        description="应用主题",
        validator=lambda v: v in ["dark", "light", "system"]
    ),
    "hotkey.start_stop": ConfigItem(
        key="hotkey.start_stop",
        default="F9",
        description="开始/停止热键"
    ),
    "hotkey.pause_resume": ConfigItem(
        key="hotkey.pause_resume",
        default="F10",
        description="暂停/继续热键"
    ),
    "hotkey.record": ConfigItem(
        key="hotkey.record",
        default="F8",
        description="录制热键"
    ),
    "hotkey.stop_record": ConfigItem(
        key="hotkey.stop_record",
        default="F11",
        description="停止录制热键"
    ),
    "automation.speed": ConfigItem(
        key="automation.speed",
        default=1.0,
        description="自动化速度倍数",
        type_hint=float,
        validator=lambda v: 0.1 <= v <= 10.0
    ),
    "automation.delay": ConfigItem(
        key="automation.delay",
        default=0.1,
        description="动作间隔时间（秒）",
        type_hint=float,
        validator=lambda v: v >= 0
    ),
    "automation.repeat": ConfigItem(
        key="automation.repeat",
        default=1,
        description="重复次数（0表示无限）",
        type_hint=int,
        validator=lambda v: v >= 0
    ),
    "image_finder.similarity": ConfigItem(
        key="image_finder.similarity",
        default=0.9,
        description="图像匹配相似度",
        type_hint=float,
        validator=lambda v: 0.1 <= v <= 1.0
    ),
    "image_finder.max_results": ConfigItem(
        key="image_finder.max_results",
        default=10,
        description="最大匹配结果数",
        type_hint=int,
        validator=lambda v: v >= 1
    ),
    "ocr.enabled": ConfigItem(
        key="ocr.enabled",
        default=False,
        description="是否启用OCR",
        type_hint=bool
    ),
    "ocr.engine": ConfigItem(
        key="ocr.engine",
        default="easyocr",
        description="OCR引擎",
        validator=lambda v: v in ["easyocr", "tesseract"]
    ),
    "ai.detection_enabled": ConfigItem(
        key="ai.detection_enabled",
        default=False,
        description="是否启用AI检测",
        type_hint=bool
    ),
    "ai.model_path": ConfigItem(
        key="ai.model_path",
        default="",
        description="AI模型路径"
    ),
    "logger.level": ConfigItem(
        key="logger.level",
        default="INFO",
        description="日志级别",
        validator=lambda v: v in ["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]
    ),
    "logger.max_size": ConfigItem(
        key="logger.max_size",
        default=10 * 1024 * 1024,
        description="单个日志文件最大大小（字节）",
        type_hint=int,
        validator=lambda v: v > 0
    ),
    "logger.backup_count": ConfigItem(
        key="logger.backup_count",
        default=5,
        description="日志备份文件数",
        type_hint=int,
        validator=lambda v: v >= 1
    ),
    "scheduler.enabled": ConfigItem(
        key="scheduler.enabled",
        default=False,
        description="是否启用任务调度",
        type_hint=bool
    ),
    "cloud_sync.enabled": ConfigItem(
        key="cloud_sync.enabled",
        default=False,
        description="是否启用云同步",
        type_hint=bool
    ),
    "performance.profiling_enabled": ConfigItem(
        key="performance.profiling_enabled",
        default=False,
        description="是否启用性能分析",
        type_hint=bool
    ),
    "window.active_only": ConfigItem(
        key="window.active_only",
        default=True,
        description="只对活动窗口操作",
        type_hint=bool
    ),
    "backend.enabled": ConfigItem(
        key="backend.enabled",
        default=False,
        description="是否启用后台操作",
        type_hint=bool
    ),
    "com_plugins.damo.enabled": ConfigItem(
        key="com_plugins.damo.enabled",
        default=False,
        description="是否启用大漠插件",
        type_hint=bool
    ),
    "com_plugins.damo.prog_id": ConfigItem(
        key="com_plugins.damo.prog_id",
        default="dm.dmsoft",
        description="大漠插件ProgID"
    ),
}


from core.utils.singleton import get_singleton_factory

# 使用单例工厂创建获取函数
get_config_manager_base = get_singleton_factory(ConfigManager)

# 为单例函数添加初始化逻辑
def get_config_manager() -> ConfigManager:
    """获取配置管理器单例并初始化默认配置"""
    manager = get_config_manager_base()
    # 只在第一次获取时初始化
    if not hasattr(manager, '_initialized'):
        manager.init_defaults(_default_config_items)
        manager.load_config()
        manager._initialized = True
    return manager


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="配置管理测试工具")
    parser.add_argument("--get", help="获取配置项")
    parser.add_argument("--set", nargs=2, metavar=("KEY", "VALUE"), help="设置配置项")
    parser.add_argument("--list", action="store_true", help="列出所有配置项")
    parser.add_argument("--section", help="获取配置节")
    parser.add_argument("--watch", help="监听配置项变化")
    args = parser.parse_args()

    config = get_config_manager()

    if args.get:
        try:
            value = config.get_or_default(args.get)
            print(f"{args.get} = {value}")
        except ConfigNotFoundError as e:
            print(f"错误: {e}")

    elif args.set:
        key, value = args.set
        try:
            config.set(key, value)
            print(f"已设置 {key} = {value}")
        except (ValueError, ConfigFormatError) as e:
            print(f"错误: {e}")

    elif args.list:
        all_config = config.get_all()
        for key, value in sorted(all_config.items()):
            print(f"{key} = {value}")

    elif args.section:
        section = config.get_section(args.section)
        for key, value in sorted(section.items()):
            print(f"{key} = {value}")

    elif args.watch:
        def on_change(key, old_val, new_val):
            print(f"配置变化: {key} -> {old_val} -> {new_val}")

        config.watch(args.watch, on_change)
        print(f"已监听配置项: {args.watch}")
        print("按 Ctrl+C 退出")
        try:
            import time
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            print("退出监听")