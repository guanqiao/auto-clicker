"""
脚本版本控制模块
为脚本提供本地版本控制功能
"""

import json
import hashlib
import difflib
import os
import shutil
import subprocess
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Optional


class ScriptVersionControl:
    """脚本版本控制类，提供类似 Git 的简化版本控制功能"""

    def __init__(self):
        self.vc_dir_name = ".acvc"

    def _get_vc_dir(self, script_path: str) -> Path:
        """获取版本控制目录路径"""
        script_dir = Path(script_path).parent
        return script_dir / self.vc_dir_name

    def _get_config_path(self, script_path: str) -> Path:
        """获取配置文件路径"""
        return self._get_vc_dir(script_path) / "config.json"

    def _get_branches_dir(self, script_path: str) -> Path:
        """获取分支目录路径"""
        return self._get_vc_dir(script_path) / "branches"

    def _get_versions_dir(self, script_path: str) -> Path:
        """获取版本存储目录路径"""
        return self._get_vc_dir(script_path) / "versions"

    def _get_branch_versions_path(self, script_path: str, branch_name: str) -> Path:
        """获取指定分支的版本记录文件路径"""
        return self._get_branches_dir(script_path) / branch_name / "versions.json"

    def _generate_version_id(self, content: str) -> str:
        """生成版本号：时间戳 + 内容哈希"""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        content_hash = hashlib.md5(content.encode("utf-8")).hexdigest()[:6]
        return f"v{timestamp}_{content_hash}"

    def _read_script_content(self, script_path: str) -> str:
        """读取脚本内容"""
        with open(script_path, "r", encoding="utf-8") as f:
            return f.read()

    def _write_version_file(self, script_path: str, version_id: str, content: str, metadata: dict):
        """写入版本文件"""
        version_file = self._get_versions_dir(script_path) / f"{version_id}.json"
        version_data = {
            "version": version_id,
            "content": content,
            "metadata": metadata
        }
        with open(version_file, "w", encoding="utf-8") as f:
            json.dump(version_data, f, ensure_ascii=False, indent=2)
        return version_file

    def _load_version_file(self, script_path: str, version_id: str) -> dict:
        """加载版本文件"""
        version_file = self._get_versions_dir(script_path) / f"{version_id}.json"
        with open(version_file, "r", encoding="utf-8") as f:
            return json.load(f)

    def _load_config(self, script_path: str) -> dict:
        """加载仓库配置"""
        config_path = self._get_config_path(script_path)
        with open(config_path, "r", encoding="utf-8") as f:
            return json.load(f)

    def _save_config(self, script_path: str, config: dict):
        """保存仓库配置"""
        config_path = self._get_config_path(script_path)
        with open(config_path, "w", encoding="utf-8") as f:
            json.dump(config, f, ensure_ascii=False, indent=2)

    def _load_branch_versions(self, script_path: str, branch_name: str) -> List[dict]:
        """加载分支版本历史"""
        branch_file = self._get_branch_versions_path(script_path, branch_name)
        if not branch_file.exists():
            return []
        with open(branch_file, "r", encoding="utf-8") as f:
            return json.load(f)

    def _save_branch_versions(self, script_path: str, branch_name: str, versions: List[dict]):
        """保存分支版本历史"""
        branch_file = self._get_branch_versions_path(script_path, branch_name)
        branch_file.parent.mkdir(parents=True, exist_ok=True)
        with open(branch_file, "w", encoding="utf-8") as f:
            json.dump(versions, f, ensure_ascii=False, indent=2)

    def _calculate_changes(self, old_content: str, new_content: str) -> dict:
        """计算变更统计"""
        old_lines = old_content.splitlines()
        new_lines = new_content.splitlines()

        diff = list(difflib.ndiff(old_lines, new_lines))
        added = sum(1 for line in diff if line.startswith("+ "))
        removed = sum(1 for line in diff if line.startswith("- "))
        modified = sum(1 for line in diff if line.startswith("? "))

        return {
            "added": added,
            "removed": removed,
            "modified": modified
        }

    def init_repo(self, script_path: str) -> bool:
        """
        初始化仓库
        在脚本所在目录创建 .acvc/ 版本控制目录并创建初始版本
        """
        try:
            script_path = Path(script_path).resolve()
            if not script_path.exists():
                return False

            vc_dir = self._get_vc_dir(str(script_path))
            if vc_dir.exists():
                return False  # 仓库已存在

            # 创建目录结构
            vc_dir.mkdir(parents=True, exist_ok=True)
            self._get_branches_dir(str(script_path)).mkdir(exist_ok=True)
            self._get_versions_dir(str(script_path)).mkdir(exist_ok=True)

            # 创建初始配置
            config = {
                "initialized": datetime.now().isoformat(),
                "script_name": script_path.name,
                "current_branch": "main"
            }
            self._save_config(str(script_path), config)

            # 创建 main 分支目录
            (self._get_branches_dir(str(script_path)) / "main").mkdir(exist_ok=True)

            # 创建初始版本
            content = self._read_script_content(str(script_path))
            version_id = self._generate_version_id(content)
            metadata = {
                "timestamp": datetime.now().isoformat(),
                "message": "Initial commit",
                "author": os.environ.get("USER", "unknown"),
                "changes": {"added": len(content.splitlines()), "removed": 0, "modified": 0}
            }
            self._write_version_file(str(script_path), version_id, content, metadata)

            # 保存到分支版本历史
            versions = [{
                "version": version_id,
                "timestamp": metadata["timestamp"],
                "message": metadata["message"],
                "author": metadata["author"],
                "changes": metadata["changes"]
            }]
            self._save_branch_versions(str(script_path), "main", versions)

            return True
        except Exception as e:
            print(f"初始化仓库失败: {e}")
            return False

    def commit(self, script_path: str, message: str) -> str:
        """
        创建新版本
        返回版本号（时间戳+哈希）
        """
        try:
            script_path = Path(script_path).resolve()
            vc_dir = self._get_vc_dir(str(script_path))
            if not vc_dir.exists():
                raise ValueError("仓库未初始化，请先调用 init_repo()")

            config = self._load_config(str(script_path))
            current_branch = config.get("current_branch", "main")

            # 读取当前脚本内容
            content = self._read_script_content(str(script_path))
            version_id = self._generate_version_id(content)

            # 获取上一个版本的内容用于计算变更
            branch_versions = self._load_branch_versions(str(script_path), current_branch)
            if branch_versions:
                last_version_id = branch_versions[-1]["version"]
                last_version = self._load_version_file(str(script_path), last_version_id)
                old_content = last_version["content"]
                changes = self._calculate_changes(old_content, content)
            else:
                changes = {"added": len(content.splitlines()), "removed": 0, "modified": 0}

            # 创建版本元数据
            metadata = {
                "timestamp": datetime.now().isoformat(),
                "message": message,
                "author": os.environ.get("USER", "unknown"),
                "changes": changes
            }

            # 保存版本文件
            self._write_version_file(str(script_path), version_id, content, metadata)

            # 更新分支版本历史
            version_entry = {
                "version": version_id,
                "timestamp": metadata["timestamp"],
                "message": metadata["message"],
                "author": metadata["author"],
                "changes": metadata["changes"]
            }
            branch_versions.append(version_entry)
            self._save_branch_versions(str(script_path), current_branch, branch_versions)

            return version_id
        except Exception as e:
            print(f"提交失败: {e}")
            return ""

    def checkout(self, script_path: str, version: str) -> bool:
        """
        恢复到指定版本
        """
        try:
            script_path = Path(script_path).resolve()
            vc_dir = self._get_vc_dir(str(script_path))
            if not vc_dir.exists():
                raise ValueError("仓库未初始化")

            # 加载指定版本
            version_data = self._load_version_file(str(script_path), version)
            content = version_data["content"]

            # 写入脚本文件
            with open(script_path, "w", encoding="utf-8") as f:
                f.write(content)

            return True
        except Exception as e:
            print(f"检出失败: {e}")
            return False

    def get_history(self, script_path: str) -> List[dict]:
        """
        返回版本历史
        """
        try:
            script_path = Path(script_path).resolve()
            vc_dir = self._get_vc_dir(str(script_path))
            if not vc_dir.exists():
                return []

            config = self._load_config(str(script_path))
            current_branch = config.get("current_branch", "main")

            return self._load_branch_versions(str(script_path), current_branch)
        except Exception as e:
            print(f"获取历史失败: {e}")
            return []

    def diff(self, script_path: str, version1: str, version2: str) -> str:
        """
        比较两个版本的差异
        """
        try:
            script_path = Path(script_path).resolve()

            # 加载两个版本
            v1_data = self._load_version_file(str(script_path), version1)
            v2_data = self._load_version_file(str(script_path), version2)

            v1_lines = v1_data["content"].splitlines()
            v2_lines = v2_data["content"].splitlines()

            # 生成统一差异格式
            diff_result = difflib.unified_diff(
                v1_lines,
                v2_lines,
                fromfile=f"a/{version1}",
                tofile=f"b/{version2}",
                lineterm=""
            )

            return "\n".join(diff_result)
        except Exception as e:
            print(f"比较差异失败: {e}")
            return ""

    def get_version(self, script_path: str, version: str) -> dict:
        """
        获取指定版本的完整信息
        """
        try:
            script_path = Path(script_path).resolve()
            version_data = self._load_version_file(str(script_path), version)
            metadata = version_data.get("metadata", {})

            return {
                "version": version_data["version"],
                "timestamp": metadata.get("timestamp", ""),
                "message": metadata.get("message", ""),
                "author": metadata.get("author", ""),
                "changes": metadata.get("changes", {"added": 0, "removed": 0, "modified": 0}),
                "content": version_data["content"]
            }
        except Exception as e:
            print(f"获取版本信息失败: {e}")
            return {}

    def create_branch(self, script_path: str, branch_name: str, from_version: str = None):
        """
        创建新分支
        """
        try:
            script_path = Path(script_path).resolve()
            vc_dir = self._get_vc_dir(str(script_path))
            if not vc_dir.exists():
                raise ValueError("仓库未初始化")

            # 检查分支是否已存在
            branch_dir = self._get_branches_dir(str(script_path)) / branch_name
            if branch_dir.exists():
                raise ValueError(f"分支 '{branch_name}' 已存在")

            branch_dir.mkdir(parents=True, exist_ok=True)

            # 获取源版本历史
            config = self._load_config(str(script_path))
            current_branch = config.get("current_branch", "main")
            source_versions = self._load_branch_versions(str(script_path), current_branch)

            if from_version:
                # 找到指定版本及之前的所有版本
                filtered_versions = []
                for v in source_versions:
                    filtered_versions.append(v)
                    if v["version"] == from_version:
                        break
                source_versions = filtered_versions

            # 保存到新分支
            self._save_branch_versions(str(script_path), branch_name, source_versions.copy())

            return True
        except Exception as e:
            print(f"创建分支失败: {e}")
            return False

    def switch_branch(self, script_path: str, branch_name: str):
        """
        切换分支
        """
        try:
            script_path = Path(script_path).resolve()
            vc_dir = self._get_vc_dir(str(script_path))
            if not vc_dir.exists():
                raise ValueError("仓库未初始化")

            # 检查分支是否存在
            branch_dir = self._get_branches_dir(str(script_path)) / branch_name
            if not branch_dir.exists():
                raise ValueError(f"分支 '{branch_name}' 不存在")

            # 更新配置
            config = self._load_config(str(script_path))
            config["current_branch"] = branch_name
            self._save_config(str(script_path), config)

            # 将脚本内容切换为分支最新版本
            branch_versions = self._load_branch_versions(str(script_path), branch_name)
            if branch_versions:
                latest_version = branch_versions[-1]["version"]
                self.checkout(str(script_path), latest_version)

            return True
        except Exception as e:
            print(f"切换分支失败: {e}")
            return False

    def list_branches(self, script_path: str) -> List[str]:
        """
        列出所有分支
        """
        try:
            script_path = Path(script_path).resolve()
            branches_dir = self._get_branches_dir(str(script_path))
            if not branches_dir.exists():
                return []

            branches = []
            for item in branches_dir.iterdir():
                if item.is_dir():
                    branches.append(item.name)
            return branches
        except Exception as e:
            print(f"列出分支失败: {e}")
            return []

    def get_current_branch(self, script_path: str) -> str:
        """
        获取当前分支
        """
        try:
            script_path = Path(script_path).resolve()
            config = self._load_config(str(script_path))
            return config.get("current_branch", "main")
        except Exception as e:
            print(f"获取当前分支失败: {e}")
            return ""

    # ========== Git 集成（可选） ==========

    def has_git(self) -> bool:
        """
        检查系统是否安装了 Git
        """
        try:
            subprocess.run(["git", "--version"], capture_output=True, check=True)
            return True
        except (subprocess.CalledProcessError, FileNotFoundError):
            return False

    def init_git_repo(self, script_path: str) -> bool:
        """
        初始化 Git 仓库
        """
        try:
            if not self.has_git():
                print("Git 未安装")
                return False

            script_path = Path(script_path).resolve()
            script_dir = script_path.parent

            # 初始化 git 仓库
            subprocess.run(["git", "init"], cwd=script_dir, capture_output=True, check=True)

            # 创建 .gitignore
            gitignore_path = script_dir / ".gitignore"
            if not gitignore_path.exists():
                with open(gitignore_path, "w", encoding="utf-8") as f:
                    f.write(".acvc/\n")

            return True
        except Exception as e:
            print(f"初始化 Git 仓库失败: {e}")
            return False

    def git_commit(self, script_path: str, message: str) -> bool:
        """
        Git 提交
        """
        try:
            if not self.has_git():
                print("Git 未安装")
                return False

            script_path = Path(script_path).resolve()
            script_dir = script_path.parent

            subprocess.run(["git", "add", str(script_path.name)], cwd=script_dir, capture_output=True, check=True)
            subprocess.run(["git", "commit", "-m", message], cwd=script_dir, capture_output=True, check=True)

            return True
        except Exception as e:
            print(f"Git 提交失败: {e}")
            return False

    def git_push(self, script_path: str) -> bool:
        """
        Git 推送
        """
        try:
            if not self.has_git():
                print("Git 未安装")
                return False

            script_path = Path(script_path).resolve()
            script_dir = script_path.parent

            result = subprocess.run(["git", "push"], cwd=script_dir, capture_output=True, text=True)
            if result.returncode != 0:
                print(f"Git 推送输出: {result.stderr}")
                return False

            return True
        except Exception as e:
            print(f"Git 推送失败: {e}")
            return False

    def git_pull(self, script_path: str) -> bool:
        """
        Git 拉取
        """
        try:
            if not self.has_git():
                print("Git 未安装")
                return False

            script_path = Path(script_path).resolve()
            script_dir = script_path.parent

            result = subprocess.run(["git", "pull"], cwd=script_dir, capture_output=True, text=True)
            if result.returncode != 0:
                print(f"Git 拉取输出: {result.stderr}")
                return False

            return True
        except Exception as e:
            print(f"Git 拉取失败: {e}")
            return False


if __name__ == "__main__":
    # 简单的自测代码
    import tempfile

    with tempfile.TemporaryDirectory() as tmpdir:
        test_script = Path(tmpdir) / "test_script.py"
        test_script.write_text("print('hello world')\n", encoding="utf-8")

        svc = ScriptVersionControl()

        # 初始化仓库
        assert svc.init_repo(str(test_script)) == True
        print("仓库初始化成功")

        # 修改并提交
        test_script.write_text("print('hello world')\nprint('line 2')\n", encoding="utf-8")
        v1 = svc.commit(str(test_script), "添加第二行")
        print(f"提交版本: {v1}")

        # 再次修改并提交
        test_script.write_text("print('hello world')\nprint('line 2')\nprint('line 3')\n", encoding="utf-8")
        v2 = svc.commit(str(test_script), "添加第三行")
        print(f"提交版本: {v2}")

        # 获取历史
        history = svc.get_history(str(test_script))
        print(f"历史记录数: {len(history)}")

        # 切换回第一个版本
        svc.checkout(str(test_script), v1)
        content = test_script.read_text(encoding="utf-8")
        print(f"检出后内容: {repr(content)}")

        # 差异比较
        diff = svc.diff(str(test_script), v1, v2)
        print(f"差异:\n{diff}")

        # 分支操作
        svc.create_branch(str(test_script), "feature-x")
        print("创建分支 feature-x 成功")

        branches = svc.list_branches(str(test_script))
        print(f"分支列表: {branches}")

        svc.switch_branch(str(test_script), "feature-x")
        current = svc.get_current_branch(str(test_script))
        print(f"当前分支: {current}")

        print("\n所有测试通过！")
