"""
打包模块
将脚本打包为独立的可执行文件（小精灵）
"""

import os
import sys
import base64
import shutil
import tempfile
import subprocess
import logging
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)


class ScriptPackager:
    """
    脚本打包器，将脚本打包为独立可执行文件（小精灵）。
    对标按键精灵的打包功能。
    """

    DEFAULT_CONFIG = {
        "name": "AutoScript",
        "description": "由 AutoClicker 打包的自动化脚本",
        "icon_path": None,
        "version": "1.0.0",
        "author": "Unknown",
        "windowed": True,
    }

    def __init__(self):
        self._temp_dir: Optional[str] = None

    def pack(self, script_path: str, output_path: str, config: dict = None) -> bool:
        """
        将脚本文件打包为独立可执行文件。

        Args:
            script_path: 原始脚本文件路径
            output_path: 输出 EXE/BAT 路径
            config: 打包配置选项

        Returns:
            打包是否成功
        """
        cfg = {**self.DEFAULT_CONFIG, **(config or {})}

        if not os.path.isfile(script_path):
            logger.error(f"脚本文件不存在: {script_path}")
            return False

        # 读取脚本内容
        try:
            with open(script_path, "r", encoding="utf-8") as f:
                script_data = f.read()
        except Exception as e:
            logger.error(f"读取脚本失败: {e}")
            return False

        # 优先尝试方案 A：PyInstaller
        if self.check_pyinstaller():
            logger.info("使用 PyInstaller 方案打包...")
            return self._pack_with_pyinstaller(script_data, output_path, cfg)
        else:
            logger.warning("PyInstaller 未安装，回退到方案 B（自解压批处理）...")
            return self._pack_with_bat(script_data, output_path, cfg)

    def _pack_with_pyinstaller(self, script_data: str, output_path: str, config: dict) -> bool:
        """
        方案 A：使用 PyInstaller 打包为单文件 EXE。
        """
        self._temp_dir = tempfile.mkdtemp(prefix="ac_packager_")
        try:
            runner_path = os.path.join(self._temp_dir, "runner.py")
            runner_code = self._generate_runner_script(script_data, config)
            with open(runner_path, "w", encoding="utf-8") as f:
                f.write(runner_code)

            # 构建 PyInstaller 命令
            cmd = [
                sys.executable, "-m", "PyInstaller",
                "--onefile",
                "--noconfirm",
                "--distpath", os.path.dirname(os.path.abspath(output_path)),
                "--workpath", os.path.join(self._temp_dir, "build"),
                "--specpath", self._temp_dir,
                "--name", os.path.splitext(os.path.basename(output_path))[0],
            ]

            if config.get("windowed", True):
                cmd.append("--windowed")

            icon_path = config.get("icon_path")
            if icon_path and os.path.isfile(icon_path):
                cmd.extend(["--icon", os.path.abspath(icon_path)])

            cmd.append(runner_path)

            logger.info(f"执行命令: {' '.join(cmd)}")
            result = subprocess.run(cmd, capture_output=True, text=True)
            if result.returncode != 0:
                logger.error(f"PyInstaller 打包失败:\n{result.stderr}")
                return False

            logger.info(f"打包成功: {output_path}")
            return True
        except Exception as e:
            logger.error(f"PyInstaller 打包异常: {e}")
            return False
        finally:
            self._cleanup_temp()

    def _pack_with_bat(self, script_data: str, output_path: str, config: dict) -> bool:
        """
        方案 B：生成自解压批处理文件。
        """
        try:
            bat_content = self._generate_bat_wrapper(script_data, config)
            # 确保输出扩展名为 .bat
            base, ext = os.path.splitext(output_path)
            if ext.lower() != ".bat":
                output_path = base + ".bat"

            with open(output_path, "w", encoding="utf-8") as f:
                f.write(bat_content)

            logger.info(f"批处理打包成功: {output_path}")
            return True
        except Exception as e:
            logger.error(f"批处理打包失败: {e}")
            return False

    def _generate_runner_script(self, script_data: str, config: dict) -> str:
        """
        生成嵌入脚本数据的 Python 运行器代码（方案 A）。
        """
        encoded = base64.b64encode(script_data.encode("utf-8")).decode("ascii")
        name = config.get("name", "AutoScript")
        description = config.get("description", "")
        version = config.get("version", "1.0.0")
        author = config.get("author", "Unknown")

        runner = f'''#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
{name} v{version}
{description}
Author: {author}
由 AutoClicker 打包生成
"""

import base64
import sys
import os
import tempfile
import subprocess

_SCRIPT_DATA = """{encoded}"""


def main():
    script_bytes = base64.b64decode(_SCRIPT_DATA)
    script_text = script_bytes.decode("utf-8")

    # 写入临时文件并执行
    tmp_dir = tempfile.gettempdir()
    script_path = os.path.join(tmp_dir, "__ac_runner_script__.py")
    with open(script_path, "w", encoding="utf-8") as f:
        f.write(script_text)

    # 将脚本所在目录加入 sys.path，方便导入同级模块
    sys.path.insert(0, os.path.dirname(script_path))

    # 使用 exec 在本地运行脚本，保持 __name__ == "__main__"
    code = compile(script_text, script_path, "exec")
    exec(code, {{"__name__": "__main__", "__file__": script_path}})


if __name__ == "__main__":
    main()
'''
        return runner

    def _generate_bat_wrapper(self, script_data: str, config: dict) -> str:
        """
        生成自解压批处理包装器（方案 B）。
        将脚本 Base64 编码后嵌入批处理，运行时解码并通过 Python 执行。
        """
        encoded = base64.b64encode(script_data.encode("utf-8")).decode("ascii")
        name = config.get("name", "AutoScript")
        description = config.get("description", "")
        version = config.get("version", "1.0.0")
        author = config.get("author", "Unknown")

        # 每行 76 字符，避免 bat 行过长
        lines = [encoded[i:i + 76] for i in range(0, len(encoded), 76)]
        encoded_multiline = "\n".join(lines)

        bat_template = f'''@echo off
chcp 65001 >nul 2>&1
title {name} v{version}
echo {name} v{version}
echo {description}
echo Author: {author}
echo.

python --version >nul 2>&1
if errorlevel 1 (
    echo [错误] 未检测到 Python，请先安装 Python 3.8+。
    echo 下载地址: https://www.python.org/downloads/
    pause
    exit /b 1
)

set "TMP_SCRIPT=%TEMP%\\__ac_bat_runner_script__.py"
(
echo import base64, sys, os, tempfile
echo script_data = """{encoded_multiline}"""
echo script_bytes = base64.b64decode(script_data.replace(chr(10), "").replace(chr(13), ""))
echo script_text = script_bytes.decode("utf-8")
echo tmp_dir = tempfile.gettempdir()
echo script_path = os.path.join(tmp_dir, "__ac_bat_runner_script__.py")
echo with open(script_path, "w", encoding="utf-8") as f:
echo     f.write(script_text)
echo sys.path.insert(0, os.path.dirname(script_path))
echo code = compile(script_text, script_path, "exec")
echo exec(code, {{"__name__": "__main__", "__file__": script_path}})
) > "%TMP_SCRIPT%"

python "%TMP_SCRIPT%"
if errorlevel 1 (
    echo [错误] 脚本执行失败。
    pause
)
'''
        return bat_template

    def check_pyinstaller(self) -> bool:
        """
        检查是否已安装 PyInstaller。
        """
        try:
            import importlib.util
            spec = importlib.util.find_spec("PyInstaller")
            return spec is not None
        except Exception:
            return False

    def _cleanup_temp(self):
        """
        清理临时目录。
        """
        if self._temp_dir and os.path.isdir(self._temp_dir):
            try:
                shutil.rmtree(self._temp_dir)
            except Exception as e:
                logger.warning(f"清理临时目录失败: {e}")
            finally:
                self._temp_dir = None


if __name__ == "__main__":
    # 简单的 CLI 测试入口
    import argparse

    parser = argparse.ArgumentParser(description="AutoClicker 脚本打包器（小精灵）")
    parser.add_argument("script", help="要打包的脚本路径")
    parser.add_argument("-o", "--output", required=True, help="输出文件路径")
    parser.add_argument("--name", default="AutoScript", help="应用名称")
    parser.add_argument("--description", default="", help="应用描述")
    parser.add_argument("--icon", default=None, help="图标路径")
    parser.add_argument("--version", default="1.0.0", help="版本号")
    parser.add_argument("--author", default="Unknown", help="作者")
    parser.add_argument("--windowed", action="store_true", default=True, help="窗口模式")
    parser.add_argument("--console", dest="windowed", action="store_false", help="控制台模式")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")

    packager = ScriptPackager()
    ok = packager.pack(
        args.script,
        args.output,
        config={
            "name": args.name,
            "description": args.description,
            "icon_path": args.icon,
            "version": args.version,
            "author": args.author,
            "windowed": args.windowed,
        },
    )
    sys.exit(0 if ok else 1)
