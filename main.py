"""
AutoClicker v2.0 - Windows 自动化工具
类似按键精灵的桌面应用程序
"""
import sys
import os
import site
import traceback

# 初始化日志系统（使用新的结构化日志模块）
try:
    from core.logger import init_logging, get_main_logger
    init_logging({"level": "INFO"})
    logger = get_main_logger()
except ImportError:
    import logging
    log_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "logs")
    os.makedirs(log_dir, exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s [%(levelname)s] %(message)s',
        handlers=[
            logging.FileHandler(os.path.join(log_dir, "app.log"), encoding='utf-8'),
            logging.StreamHandler()
        ]
    )
    logger = logging.getLogger(__name__)

# 全局异常捕获
def global_excepthook(exc_type, exc_value, exc_traceback):
    """全局异常处理"""
    try:
        if exc_type == KeyboardInterrupt:
            try:
                logger.info("程序被用户中断")
            except Exception:
                pass
            return
        
        try:
            error_msg = "".join(traceback.format_exception(exc_type, exc_value, exc_traceback))
            logger.error(f"程序异常退出:\n{error_msg}")
        except Exception:
            pass
        
        try:
            import ctypes
            ctypes.windll.user32.MessageBoxW(
                None,
                f"程序异常退出！\n\n详情请查看日志文件:\n{os.path.join(log_dir, 'app.log')}",
                "AutoClicker - 错误",
                0x10  # MB_ICONERROR
            )
        except Exception:
            pass
        
        try:
            sys.__excepthook__(exc_type, exc_value, exc_traceback)
        except Exception:
            pass
    except Exception:
        pass

sys.excepthook = global_excepthook

# 添加用户站点包目录到sys.path
user_site = site.getusersitepackages()
if user_site not in sys.path:
    sys.path.insert(0, user_site)

# 确保能正确导入模块
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from PyQt6.QtWidgets import QApplication
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFont

from gui.main_window import MainWindow


def main():
    """主函数"""
    logger.info("AutoClicker 启动")
    
    try:
        # 启用高DPI支持
        if hasattr(Qt.ApplicationAttribute, 'AA_EnableHighDpiScaling'):
            QApplication.setAttribute(Qt.ApplicationAttribute.AA_EnableHighDpiScaling, True)
        if hasattr(Qt.ApplicationAttribute, 'AA_UseHighDpiPixmaps'):
            QApplication.setAttribute(Qt.ApplicationAttribute.AA_UseHighDpiPixmaps, True)
        
        app = QApplication(sys.argv)
        app.setApplicationName("AutoClicker")
        app.setApplicationVersion("2.0.0")
        
        # 关闭最后一个窗口时不退出（支持托盘后台运行）
        app.setQuitOnLastWindowClosed(False)
        
        # 设置全局字体
        font = QFont("Microsoft YaHei", 9)
        app.setFont(font)
        
        # 创建并显示主窗口
        window = MainWindow()
        window.show()
        
        logger.info("主窗口创建成功")
        sys.exit(app.exec())
    except Exception as e:
        logger.error(f"启动失败: {e}", exc_info=True)
        raise


if __name__ == "__main__":
    main()
