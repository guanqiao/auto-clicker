"""
测试运行器
重置日志配置，避免与主程序冲突
"""
import sys
import logging
import pytest

logging.basicConfig(level=logging.WARNING)

sys.path.insert(0, '.')

if __name__ == '__main__':
    exit_code = pytest.main(["-v", "tests/"])
    sys.exit(exit_code)
