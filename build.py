"""
打包脚本
使用 PyInstaller 将应用打包为可执行文件
"""
import os
import sys
import subprocess
import shutil


def clean_build():
    """清理构建目录"""
    dirs_to_remove = ['build', 'dist', '__pycache__']
    for dir_name in dirs_to_remove:
        if os.path.exists(dir_name):
            print(f"删除 {dir_name}...")
            shutil.rmtree(dir_name)
    
    # 删除 .spec 文件
    for file in os.listdir('.'):
        if file.endswith('.spec'):
            print(f"删除 {file}...")
            os.remove(file)


def build_executable():
    """构建可执行文件"""
    print("开始打包 AutoClicker...")
    
    # PyInstaller 参数
    args = [
        'pyinstaller',
        '--name=AutoClicker',
        '--windowed',
        '--onefile',
        '--icon=NONE',
        '--add-data=core;core',
        '--add-data=gui;gui',
        '--hidden-import=pynput.keyboard._win32',
        '--hidden-import=pynput.mouse._win32',
        '--hidden-import=PIL',
        '--hidden-import=pyautogui',
        'main.py'
    ]
    
    try:
        subprocess.run(args, check=True)
        print("\n打包完成！")
        print("可执行文件位于: dist/AutoClicker.exe")
    except subprocess.CalledProcessError as e:
        print(f"打包失败: {e}")
        sys.exit(1)
    except FileNotFoundError:
        print("错误: 未找到 pyinstaller，请先安装: pip install pyinstaller")
        sys.exit(1)


def main():
    """主函数"""
    import argparse
    parser = argparse.ArgumentParser(description='AutoClicker 打包工具')
    parser.add_argument('--clean', action='store_true', help='清理构建文件')
    args = parser.parse_args()
    
    if args.clean:
        clean_build()
    else:
        build_executable()


if __name__ == '__main__':
    main()
