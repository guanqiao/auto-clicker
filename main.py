"""
AutoClicker v3.0 - Windows 自动化工具
类似按键精灵的桌面应用程序
"""

import sys
import os

# 确保能正确导入模块
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from core.base.application import run_app


def main():
    """主函数 - 使用统一应用启动器"""
    sys.exit(run_app())


if __name__ == "__main__":
    main()