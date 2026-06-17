"""
云同步模块
支持脚本云端备份和脚本市场
"""

import json
import zipfile
import shutil
import os
import uuid
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Optional


class CloudSync:
    """云同步类，支持本地存储模式（无需网络）"""

    def __init__(self):
        self.base_dir = Path.home() / ".autoclicker"
        self.cloud_dir = self.base_dir / "cloud"
        self.backups_dir = self.cloud_dir / "backups"
        self.market_dir = self.cloud_dir / "market"
        self.market_scripts_dir = self.market_dir / "scripts"
        self.ratings_file = self.market_dir / "ratings.json"
        self.config_file = self.base_dir / "config.json"

        self._ensure_directories()
        self._init_config()
        self._init_ratings()

    def _ensure_directories(self):
        """确保目录结构存在"""
        self.base_dir.mkdir(parents=True, exist_ok=True)
        self.cloud_dir.mkdir(exist_ok=True)
        self.backups_dir.mkdir(exist_ok=True)
        self.market_dir.mkdir(exist_ok=True)
        self.market_scripts_dir.mkdir(exist_ok=True)

    def _init_config(self):
        """初始化配置文件"""
        if not self.config_file.exists():
            config = {
                "initialized": datetime.now().isoformat(),
                "mode": "local",
                "user": os.environ.get("USER", "anonymous")
            }
            with open(self.config_file, "w", encoding="utf-8") as f:
                json.dump(config, f, ensure_ascii=False, indent=2)

    def _init_ratings(self):
        """初始化评分文件"""
        if not self.ratings_file.exists():
            with open(self.ratings_file, "w", encoding="utf-8") as f:
                json.dump({}, f, ensure_ascii=False, indent=2)

    def _load_config(self) -> dict:
        """加载配置"""
        with open(self.config_file, "r", encoding="utf-8") as f:
            return json.load(f)

    def _save_config(self, config: dict):
        """保存配置"""
        with open(self.config_file, "w", encoding="utf-8") as f:
            json.dump(config, f, ensure_ascii=False, indent=2)

    def _load_ratings(self) -> dict:
        """加载评分数据"""
        with open(self.ratings_file, "r", encoding="utf-8") as f:
            return json.load(f)

    def _save_ratings(self, ratings: dict):
        """保存评分数据"""
        with open(self.ratings_file, "w", encoding="utf-8") as f:
            json.dump(ratings, f, ensure_ascii=False, indent=2)

    def _generate_backup_name(self, name: str) -> str:
        """生成备份文件名"""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        return f"{name}_{timestamp}"

    def _create_script_package(self, script_path: str, metadata: dict, output_path: Path):
        """创建 .acpkg 脚本包（ZIP 格式）"""
        script_path = Path(script_path).resolve()

        # 创建临时目录
        temp_dir = output_path.parent / f"_temp_{uuid.uuid4().hex}"
        temp_dir.mkdir(parents=True, exist_ok=True)

        try:
            # 复制脚本文件
            script_dest = temp_dir / "script.json"
            with open(script_path, "r", encoding="utf-8") as f:
                script_content = f.read()
            with open(script_dest, "w", encoding="utf-8") as f:
                json.dump({"content": script_content, "filename": script_path.name}, f, ensure_ascii=False, indent=2)

            # 创建 metadata.json
            metadata_dest = temp_dir / "metadata.json"
            with open(metadata_dest, "w", encoding="utf-8") as f:
                json.dump(metadata, f, ensure_ascii=False, indent=2)

            # 创建 resources 目录
            resources_dir = temp_dir / "resources"
            resources_dir.mkdir(exist_ok=True)

            # 打包为 ZIP
            with zipfile.ZipFile(output_path, "w", zipfile.ZIP_DEFLATED) as zf:
                zf.write(script_dest, "script.json")
                zf.write(metadata_dest, "metadata.json")
                # 添加 resources 目录（即使为空）
                zf.writestr("resources/", "")

        finally:
            # 清理临时目录
            if temp_dir.exists():
                shutil.rmtree(temp_dir)

    def _extract_script_package(self, package_path: Path, output_dir: Path) -> dict:
        """解压 .acpkg 脚本包"""
        with zipfile.ZipFile(package_path, "r") as zf:
            zf.extractall(output_dir)

        # 读取 metadata
        metadata_path = output_dir / "metadata.json"
        with open(metadata_path, "r", encoding="utf-8") as f:
            metadata = json.load(f)

        # 读取脚本内容
        script_path = output_dir / "script.json"
        with open(script_path, "r", encoding="utf-8") as f:
            script_data = json.load(f)

        return {
            "metadata": metadata,
            "script": script_data
        }

    # ========== 脚本备份 ==========

    def backup_script(self, script_path: str, name: str = None) -> bool:
        """
        将脚本备份到本地"云端"目录
        """
        try:
            script_path = Path(script_path).resolve()
            if not script_path.exists():
                print(f"脚本不存在: {script_path}")
                return False

            if name is None:
                name = script_path.stem

            backup_name = self._generate_backup_name(name)
            backup_file = self.backups_dir / f"{backup_name}.json"

            # 读取脚本内容
            with open(script_path, "r", encoding="utf-8") as f:
                content = f.read()

            # 创建备份数据
            backup_data = {
                "name": name,
                "backup_name": backup_name,
                "timestamp": datetime.now().isoformat(),
                "filename": script_path.name,
                "content": content,
                "size": len(content)
            }

            with open(backup_file, "w", encoding="utf-8") as f:
                json.dump(backup_data, f, ensure_ascii=False, indent=2)

            return True
        except Exception as e:
            print(f"备份失败: {e}")
            return False

    def restore_script(self, name: str, output_path: str) -> bool:
        """
        从备份恢复脚本
        """
        try:
            # 查找最新的匹配备份
            backups = self.list_backups()
            matching = [b for b in backups if b["name"] == name or b["backup_name"].startswith(name)]

            if not matching:
                print(f"未找到备份: {name}")
                return False

            # 按时间排序，取最新
            latest = sorted(matching, key=lambda x: x["timestamp"], reverse=True)[0]
            backup_file = self.backups_dir / f"{latest['backup_name']}.json"

            with open(backup_file, "r", encoding="utf-8") as f:
                backup_data = json.load(f)

            output_path = Path(output_path)
            output_path.parent.mkdir(parents=True, exist_ok=True)

            with open(output_path, "w", encoding="utf-8") as f:
                f.write(backup_data["content"])

            return True
        except Exception as e:
            print(f"恢复失败: {e}")
            return False

    def list_backups(self) -> List[dict]:
        """
        列出所有备份
        """
        backups = []
        try:
            for backup_file in self.backups_dir.glob("*.json"):
                with open(backup_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    backups.append({
                        "name": data.get("name", ""),
                        "backup_name": data.get("backup_name", ""),
                        "timestamp": data.get("timestamp", ""),
                        "filename": data.get("filename", ""),
                        "size": data.get("size", 0)
                    })
            return sorted(backups, key=lambda x: x["timestamp"], reverse=True)
        except Exception as e:
            print(f"列出备份失败: {e}")
            return []

    def delete_backup(self, backup_name: str) -> bool:
        """
        删除备份
        """
        try:
            backup_file = self.backups_dir / f"{backup_name}.json"
            if not backup_file.exists():
                print(f"备份不存在: {backup_name}")
                return False

            backup_file.unlink()
            return True
        except Exception as e:
            print(f"删除备份失败: {e}")
            return False

    # ========== 脚本市场 ==========

    class ScriptMarket:
        """脚本市场内部类"""

        def __init__(self, cloud_sync):
            self._cloud_sync = cloud_sync

        def publish_script(self, script_path: str, metadata: dict) -> bool:
            """
            发布脚本到市场
            metadata: {name, description, author, tags, category}
            """
            return self._cloud_sync._publish_script(script_path, metadata)

        def search_scripts(self, query: str = "", category: str = None, tags: List[str] = None) -> List[dict]:
            """
            搜索脚本
            """
            return self._cloud_sync._search_scripts(query, category, tags)

        def download_script(self, script_id: str, output_path: str) -> bool:
            """
            下载脚本
            """
            return self._cloud_sync._download_script(script_id, output_path)

        def rate_script(self, script_id: str, rating: int, comment: str = ""):
            """
            评分和评论
            """
            return self._cloud_sync._rate_script(script_id, rating, comment)

        def get_popular_scripts(self, limit: int = 10) -> List[dict]:
            """
            获取热门脚本
            """
            return self._cloud_sync._get_popular_scripts(limit)

    @property
    def market(self):
        """获取脚本市场实例"""
        return self.ScriptMarket(self)

    def _publish_script(self, script_path: str, metadata: dict) -> bool:
        """发布脚本到市场（内部实现）"""
        try:
            script_path = Path(script_path).resolve()
            if not script_path.exists():
                print(f"脚本不存在: {script_path}")
                return False

            # 生成脚本 ID
            script_id = uuid.uuid4().hex[:12]

            # 创建脚本目录
            script_dir = self.market_scripts_dir / script_id
            script_dir.mkdir(parents=True, exist_ok=True)

            # 完善元数据
            full_metadata = {
                "id": script_id,
                "name": metadata.get("name", script_path.stem),
                "description": metadata.get("description", ""),
                "author": metadata.get("author", "anonymous"),
                "tags": metadata.get("tags", []),
                "category": metadata.get("category", "general"),
                "published_at": datetime.now().isoformat(),
                "downloads": 0,
                "rating": 0.0,
                "rating_count": 0
            }

            # 创建 .acpkg 包
            package_path = script_dir / "package.acpkg"
            self._create_script_package(str(script_path), full_metadata, package_path)

            # 保存 metadata.json
            metadata_path = script_dir / "metadata.json"
            with open(metadata_path, "w", encoding="utf-8") as f:
                json.dump(full_metadata, f, ensure_ascii=False, indent=2)

            return True
        except Exception as e:
            print(f"发布脚本失败: {e}")
            return False

    def _search_scripts(self, query: str = "", category: str = None, tags: List[str] = None) -> List[dict]:
        """搜索脚本（内部实现）"""
        results = []
        try:
            for script_dir in self.market_scripts_dir.iterdir():
                if not script_dir.is_dir():
                    continue

                metadata_path = script_dir / "metadata.json"
                if not metadata_path.exists():
                    continue

                with open(metadata_path, "r", encoding="utf-8") as f:
                    metadata = json.load(f)

                # 过滤查询
                if query:
                    query_lower = query.lower()
                    searchable = f"{metadata.get('name', '')} {metadata.get('description', '')} {metadata.get('author', '')}"
                    if query_lower not in searchable.lower():
                        continue

                # 过滤分类
                if category and metadata.get("category") != category:
                    continue

                # 过滤标签
                if tags:
                    script_tags = set(metadata.get("tags", []))
                    if not script_tags.intersection(set(tags)):
                        continue

                results.append(metadata)

            return results
        except Exception as e:
            print(f"搜索脚本失败: {e}")
            return []

    def _download_script(self, script_id: str, output_path: str) -> bool:
        """下载脚本（内部实现）"""
        try:
            script_dir = self.market_scripts_dir / script_id
            if not script_dir.exists():
                print(f"脚本不存在: {script_id}")
                return False

            package_path = script_dir / "package.acpkg"
            if not package_path.exists():
                print(f"脚本包不存在: {script_id}")
                return False

            # 解压到临时目录
            temp_dir = script_dir / f"_extract_{uuid.uuid4().hex}"
            temp_dir.mkdir(parents=True, exist_ok=True)

            try:
                data = self._extract_script_package(package_path, temp_dir)

                # 写入输出路径
                output_path = Path(output_path)
                output_path.parent.mkdir(parents=True, exist_ok=True)

                script_data = data["script"]
                with open(output_path, "w", encoding="utf-8") as f:
                    f.write(script_data["content"])

                # 更新下载次数
                metadata_path = script_dir / "metadata.json"
                with open(metadata_path, "r", encoding="utf-8") as f:
                    metadata = json.load(f)

                metadata["downloads"] = metadata.get("downloads", 0) + 1
                with open(metadata_path, "w", encoding="utf-8") as f:
                    json.dump(metadata, f, ensure_ascii=False, indent=2)

                return True
            finally:
                if temp_dir.exists():
                    shutil.rmtree(temp_dir)

        except Exception as e:
            print(f"下载脚本失败: {e}")
            return False

    def _rate_script(self, script_id: str, rating: int, comment: str = ""):
        """评分和评论（内部实现）"""
        try:
            if not 1 <= rating <= 5:
                print("评分必须在 1-5 之间")
                return False

            script_dir = self.market_scripts_dir / script_id
            if not script_dir.exists():
                print(f"脚本不存在: {script_id}")
                return False

            # 更新评分数据
            ratings = self._load_ratings()
            if script_id not in ratings:
                ratings[script_id] = []

            ratings[script_id].append({
                "rating": rating,
                "comment": comment,
                "timestamp": datetime.now().isoformat()
            })
            self._save_ratings(ratings)

            # 更新脚本的平均评分
            metadata_path = script_dir / "metadata.json"
            with open(metadata_path, "r", encoding="utf-8") as f:
                metadata = json.load(f)

            script_ratings = ratings.get(script_id, [])
            avg_rating = sum(r["rating"] for r in script_ratings) / len(script_ratings)

            metadata["rating"] = round(avg_rating, 2)
            metadata["rating_count"] = len(script_ratings)

            with open(metadata_path, "w", encoding="utf-8") as f:
                json.dump(metadata, f, ensure_ascii=False, indent=2)

            return True
        except Exception as e:
            print(f"评分失败: {e}")
            return False

    def _get_popular_scripts(self, limit: int = 10) -> List[dict]:
        """获取热门脚本（内部实现）"""
        try:
            all_scripts = []
            for script_dir in self.market_scripts_dir.iterdir():
                if not script_dir.is_dir():
                    continue

                metadata_path = script_dir / "metadata.json"
                if not metadata_path.exists():
                    continue

                with open(metadata_path, "r", encoding="utf-8") as f:
                    metadata = json.load(f)

                # 计算热度分（下载量 + 评分 * 10）
                popularity = metadata.get("downloads", 0) + metadata.get("rating", 0) * 10
                metadata["popularity"] = popularity
                all_scripts.append(metadata)

            # 按热度排序
            all_scripts.sort(key=lambda x: x["popularity"], reverse=True)
            return all_scripts[:limit]
        except Exception as e:
            print(f"获取热门脚本失败: {e}")
            return []

    # ========== 导入/导出 ==========

    def export_script_package(self, script_path: str, metadata: dict, output_path: str) -> bool:
        """
        导出脚本为 .acpkg 包
        """
        try:
            output_path = Path(output_path)
            output_path.parent.mkdir(parents=True, exist_ok=True)
            self._create_script_package(script_path, metadata, output_path)
            return True
        except Exception as e:
            print(f"导出失败: {e}")
            return False

    def import_script_package(self, package_path: str, output_dir: str) -> dict:
        """
        导入 .acpkg 脚本包
        """
        try:
            package_path = Path(package_path).resolve()
            output_dir = Path(output_dir)
            output_dir.mkdir(parents=True, exist_ok=True)

            data = self._extract_script_package(package_path, output_dir)

            # 写入脚本文件
            script_data = data["script"]
            script_file = output_dir / script_data.get("filename", "script.py")
            with open(script_file, "w", encoding="utf-8") as f:
                f.write(script_data["content"])

            return {
                "script_path": str(script_file),
                "metadata": data["metadata"]
            }
        except Exception as e:
            print(f"导入失败: {e}")
            return {}


if __name__ == "__main__":
    # 简单的自测代码
    import tempfile

    with tempfile.TemporaryDirectory() as tmpdir:
        test_script = Path(tmpdir) / "test_script.py"
        test_script.write_text("print('hello from cloud')\n", encoding="utf-8")

        cs = CloudSync()

        # 测试备份
        assert cs.backup_script(str(test_script), "my-script") == True
        print("备份成功")

        backups = cs.list_backups()
        assert len(backups) >= 1
        print(f"备份列表: {len(backups)} 个")

        # 测试恢复
        restore_path = Path(tmpdir) / "restored.py"
        assert cs.restore_script("my-script", str(restore_path)) == True
        print("恢复成功")

        # 测试市场发布
        metadata = {
            "name": "Test Script",
            "description": "A test script for auto-clicker",
            "author": "tester",
            "tags": ["test", "demo"],
            "category": "automation"
        }
        assert cs.market.publish_script(str(test_script), metadata) == True
        print("发布脚本成功")

        # 测试搜索
        results = cs.market.search_scripts(query="Test")
        assert len(results) >= 1
        print(f"搜索结果: {len(results)} 个")

        script_id = results[0]["id"]

        # 测试评分
        assert cs.market.rate_script(script_id, 5, "Great script!") == True
        print("评分成功")

        # 测试下载
        download_path = Path(tmpdir) / "downloaded.py"
        assert cs.market.download_script(script_id, str(download_path)) == True
        print("下载成功")

        # 测试热门
        popular = cs.market.get_popular_scripts(limit=5)
        print(f"热门脚本: {len(popular)} 个")

        # 测试导出/导入
        export_path = Path(tmpdir) / "test.acpkg"
        assert cs.export_script_package(str(test_script), metadata, str(export_path)) == True
        print("导出成功")

        import_dir = Path(tmpdir) / "imported"
        import_result = cs.import_script_package(str(export_path), str(import_dir))
        assert "script_path" in import_result
        print("导入成功")

        # 测试删除备份
        backup_name = backups[0]["backup_name"]
        assert cs.delete_backup(backup_name) == True
        print("删除备份成功")

        print("\n所有测试通过！")
