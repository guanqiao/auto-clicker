# -*- coding: utf-8 -*-
"""
结构化日志模块
提供统一的日志记录接口，支持：
- 结构化日志输出（JSON格式）
- 日志级别控制
- 文件轮转
- 控制台和文件双输出
- 支持自定义日志处理器
"""

import os
import sys
import logging
import json
import threading
from logging.handlers import RotatingFileHandler
from datetime import datetime
from typing import Optional, Dict, Any, Callable


class JsonFormatter(logging.Formatter):
    """JSON格式日志格式化器"""

    def format(self, record: logging.LogRecord) -> str:
        log_entry = {
            "timestamp": datetime.fromtimestamp(record.created).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "module": record.module,
            "func": record.funcName,
            "line": record.lineno,
            "thread": record.threadName,
        }

        if record.exc_info:
            log_entry["exception"] = self.formatException(record.exc_info)

        if record.stack_info:
            log_entry["stack"] = self.formatStack(record.stack_info)

        if hasattr(record, "extra"):
            log_entry.update(record.extra)

        return json.dumps(log_entry, ensure_ascii=False)


class ColorFormatter(logging.Formatter):
    """带颜色的控制台日志格式化器"""

    COLORS = {
        "DEBUG": "\033[0;36m",
        "INFO": "\033[0;32m",
        "WARNING": "\033[0;33m",
        "ERROR": "\033[0;31m",
        "CRITICAL": "\033[1;31m",
        "RESET": "\033[0m",
    }

    def format(self, record: logging.LogRecord) -> str:
        color = self.COLORS.get(record.levelname, "")
        reset = self.COLORS["RESET"]
        timestamp = datetime.fromtimestamp(record.created).strftime("%Y-%m-%d %H:%M:%S")

        message = (
            f"{color}[{timestamp}] [{record.levelname}] [{record.name}] "
            f"{record.getMessage()}{reset}"
        )

        if record.exc_info:
            message += "\n" + self.formatException(record.exc_info)

        return message


class Logger:
    """
    结构化日志记录器
    提供统一的日志记录接口
    """

    def __init__(self, name: str, level: str = "INFO"):
        """
        初始化日志记录器

        Args:
            name: 日志记录器名称
            level: 日志级别
        """
        self._logger = logging.getLogger(name)
        self._logger.setLevel(level)
        self._logger.propagate = False

        self._handlers: Dict[str, logging.Handler] = {}
        self._lock = threading.RLock()

    def add_file_handler(self, file_path: str, max_size: int = 10 * 1024 * 1024,
                         backup_count: int = 5, level: str = "DEBUG"):
        """
        添加文件处理器

        Args:
            file_path: 日志文件路径
            max_size: 单个文件最大大小（字节）
            backup_count: 备份文件数
            level: 日志级别
        """
        with self._lock:
            if "file" in self._handlers:
                self._logger.removeHandler(self._handlers["file"])

            os.makedirs(os.path.dirname(file_path), exist_ok=True)

            handler = RotatingFileHandler(
                file_path,
                maxBytes=max_size,
                backupCount=backup_count,
                encoding="utf-8"
            )
            handler.setLevel(level)
            handler.setFormatter(JsonFormatter())

            self._logger.addHandler(handler)
            self._handlers["file"] = handler

    def add_console_handler(self, level: str = "INFO", colored: bool = True):
        """
        添加控制台处理器

        Args:
            level: 日志级别
            colored: 是否使用彩色输出
        """
        with self._lock:
            if "console" in self._handlers:
                self._logger.removeHandler(self._handlers["console"])

            handler = logging.StreamHandler(sys.stdout)
            handler.setLevel(level)

            if colored and sys.stdout.isatty():
                handler.setFormatter(ColorFormatter())
            else:
                formatter = logging.Formatter(
                    "[%(asctime)s] [%(levelname)s] [%(name)s] %(message)s"
                )
                handler.setFormatter(formatter)

            self._logger.addHandler(handler)
            self._handlers["console"] = handler

    def set_level(self, level: str):
        """设置日志级别"""
        self._logger.setLevel(level)
        for handler in self._handlers.values():
            handler.setLevel(level)

    def debug(self, message: str, **kwargs):
        """记录DEBUG级别日志"""
        self._log("debug", message, **kwargs)

    def info(self, message: str, **kwargs):
        """记录INFO级别日志"""
        self._log("info", message, **kwargs)

    def warning(self, message: str, **kwargs):
        """记录WARNING级别日志"""
        self._log("warning", message, **kwargs)

    def error(self, message: str, **kwargs):
        """记录ERROR级别日志"""
        self._log("error", message, **kwargs)

    def critical(self, message: str, **kwargs):
        """记录CRITICAL级别日志"""
        self._log("critical", message, **kwargs)

    def exception(self, message: str, exc_info: bool = True, **kwargs):
        """记录异常日志"""
        self._logger.exception(message, exc_info=exc_info, extra=kwargs)

    def _log(self, log_level: str, message: str, **kwargs):
        """通用日志记录方法"""
        method = getattr(self._logger, log_level)
        if kwargs:
            method(message, extra={"extra": kwargs})
        else:
            method(message)

    def get_logger(self) -> logging.Logger:
        """获取底层logging.Logger对象"""
        return self._logger

    def close(self):
        """关闭所有处理器"""
        with self._lock:
            for handler in self._handlers.values():
                handler.close()
                self._logger.removeHandler(handler)
            self._handlers.clear()


class LoggerFactory:
    """
    日志工厂
    管理多个日志记录器实例
    """

    def __init__(self):
        self._loggers: Dict[str, Logger] = {}
        self._lock = threading.RLock()
        self._default_level = "INFO"
        self._default_file_path = None
        self._default_max_size = 10 * 1024 * 1024
        self._default_backup_count = 5
        self._enable_console = True

    def set_defaults(self, level: str = "INFO", file_path: str = None,
                     max_size: int = 10 * 1024 * 1024, backup_count: int = 5,
                     enable_console: bool = True):
        """
        设置默认配置

        Args:
            level: 默认日志级别
            file_path: 默认日志文件路径
            max_size: 默认文件最大大小
            backup_count: 默认备份文件数
            enable_console: 是否启用控制台输出
        """
        with self._lock:
            self._default_level = level
            self._default_file_path = file_path
            self._default_max_size = max_size
            self._default_backup_count = backup_count
            self._enable_console = enable_console

    def get_logger(self, name: str) -> Logger:
        """
        获取或创建日志记录器

        Args:
            name: 日志记录器名称

        Returns:
            Logger实例
        """
        with self._lock:
            if name in self._loggers:
                return self._loggers[name]

            logger = Logger(name, self._default_level)

            if self._enable_console:
                logger.add_console_handler(self._default_level)

            if self._default_file_path:
                file_path = self._default_file_path.replace("{name}", name)
                logger.add_file_handler(
                    file_path,
                    self._default_max_size,
                    self._default_backup_count,
                    self._default_level
                )

            self._loggers[name] = logger
            return logger

    def get_main_logger(self) -> Logger:
        """获取主日志记录器"""
        return self.get_logger("AutoClicker")

    def get_core_logger(self) -> Logger:
        """获取核心模块日志记录器"""
        return self.get_logger("AutoClicker.Core")

    def get_automation_logger(self) -> Logger:
        """获取自动化模块日志记录器"""
        return self.get_logger("AutoClicker.Automation")

    def get_gui_logger(self) -> Logger:
        """获取GUI模块日志记录器"""
        return self.get_logger("AutoClicker.GUI")

    def get_plugin_logger(self) -> Logger:
        """获取插件模块日志记录器"""
        return self.get_logger("AutoClicker.Plugin")

    def set_level(self, level: str):
        """设置所有日志记录器的级别"""
        with self._lock:
            self._default_level = level
            for logger in self._loggers.values():
                logger.set_level(level)

    def close_all(self):
        """关闭所有日志记录器"""
        with self._lock:
            for logger in self._loggers.values():
                logger.close()
            self._loggers.clear()


_logger_factory: Optional[LoggerFactory] = None


def get_logger_factory() -> LoggerFactory:
    """获取日志工厂单例"""
    global _logger_factory
    if _logger_factory is None:
        _logger_factory = LoggerFactory()
    return _logger_factory


def get_logger(name: str) -> Logger:
    """获取日志记录器"""
    return get_logger_factory().get_logger(name)


def get_main_logger() -> Logger:
    """获取主日志记录器"""
    return get_logger_factory().get_main_logger()


def init_logging(config: Optional[Dict[str, Any]] = None):
    """
    初始化日志系统

    Args:
        config: 日志配置
    """
    factory = get_logger_factory()

    if config:
        level = config.get("level", "INFO")
        max_size = config.get("max_size", 10 * 1024 * 1024)
        backup_count = config.get("backup_count", 5)
    else:
        level = "INFO"
        max_size = 10 * 1024 * 1024
        backup_count = 5

    if os.name == "nt":
        log_dir = os.path.join(os.environ.get("APPDATA", ""), "AutoClicker", "logs")
    else:
        log_dir = os.path.join(os.environ.get("HOME", ""), ".autoclicker", "logs")

    os.makedirs(log_dir, exist_ok=True)
    file_path = os.path.join(log_dir, "autoclicker.log")

    factory.set_defaults(
        level=level,
        file_path=file_path,
        max_size=max_size,
        backup_count=backup_count,
        enable_console=True
    )

    main_logger = factory.get_main_logger()
    main_logger.info("日志系统初始化完成", level=level, file=file_path)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="日志测试工具")
    parser.add_argument("--level", default="INFO", help="日志级别")
    parser.add_argument("--test-all", action="store_true", help="测试所有级别")
    args = parser.parse_args()

    init_logging({"level": args.level})

    logger = get_main_logger()

    if args.test_all:
        logger.debug("这是一条 DEBUG 级别的日志")
        logger.info("这是一条 INFO 级别的日志")
        logger.warning("这是一条 WARNING 级别的日志")
        logger.error("这是一条 ERROR 级别的日志")
        logger.critical("这是一条 CRITICAL 级别的日志")

        try:
            raise ValueError("测试异常")
        except ValueError:
            logger.exception("捕获到异常")

        logger.info("带额外字段的日志", user="test", action="login", result="success")
    else:
        logger.info("日志系统已启动，级别: %s", args.level)