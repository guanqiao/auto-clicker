# -*- coding: utf-8 -*-
"""
脚本库管理面板
支持脚本列表管理、批量运行、脚本搜索
"""

import os
import json
import shutil
from datetime import datetime
from typing import List, Optional, Dict

from PyQt6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QGroupBox,
    QFormLayout,
    QFileDialog,
    QMessageBox,
    QMenu,
    QInputDialog,
    QAbstractItemView,
    QWidget,
    QApplication,
)
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QAction, QFont, QIcon


# ---------------------------------------------------------------------------
# 脚本元数据辅助
# ---------------------------------------------------------------------------

class ScriptMeta:
    """脚本元数据，用于在列表中展示和持久化。"""

    def __init__(
        self,
        filepath: str,
        name: str = "",
        step_count: int = 0,
        total_duration: float = 0.0,
        created_time: str = "",
        modified_time: str = "",
    ):
        self.filepath = filepath
        self.name = name or os.path.splitext(os.path.basename(filepath))[0]
        self.step_count = step_count
        self.total_duration = total_duration
        self.created_time = created_time
        self.modified_time = modified_time

    def display_text(self) -> str:
        """生成列表项的显示文本。"""
        created_short = ""
        if self.created_time:
            try:
                dt = datetime.fromisoformat(self.created_time)
                created_short = dt.strftime("%Y-%m-%d %H:%M")
            except (ValueError, TypeError):
                created_short = self.created_time[:16] if self.created_time else ""
        return (
            f"{self.name}  |  {self.step_count} 步  |  "
            f"时长 {self.total_duration:.1f}s  |  {created_short}"
        )

    @classmethod
    def from_json_file(cls, filepath: str) -> "ScriptMeta":
        """从 JSON 脚本文件中读取元数据。"""
        try:
            with open(filepath, "r", encoding="utf-8") as f:
                data = json.load(f)
            actions = data.get("actions", [])
            step_count = len(actions)
            total_duration = 0.0
            if actions:
                timestamps = [a.get("timestamp", 0) for a in actions]
                total_duration = max(timestamps) - min(timestamps) if timestamps else 0.0
            name = data.get("name", "")
            created_time = data.get("created_time", "")
            modified_time = data.get("modified_time", "")
            # 如果文件没有元数据字段，使用文件系统时间
            if not created_time:
                created_time = datetime.fromtimestamp(
                    os.path.getctime(filepath)
                ).isoformat()
            if not modified_time:
                modified_time = datetime.fromtimestamp(
                    os.path.getmtime(filepath)
                ).isoformat()
            return cls(
                filepath=filepath,
                name=name,
                step_count=step_count,
                total_duration=total_duration,
                created_time=created_time,
                modified_time=modified_time,
            )
        except (json.JSONDecodeError, KeyError, OSError):
            return cls(
                filepath=filepath,
                name=os.path.splitext(os.path.basename(filepath))[0],
            )


# ---------------------------------------------------------------------------
# ScriptLibraryDialog
# ---------------------------------------------------------------------------

class ScriptLibraryDialog(QDialog):
    """脚本库管理面板，对标按键精灵的脚本库功能。"""

    # ---- 信号 ----
    script_selected = pyqtSignal(str)           # 选中脚本信号 (filepath)
    script_run_requested = pyqtSignal(str)      # 请求运行脚本信号 (filepath)
    scripts_imported = pyqtSignal(list)          # 批量导入信号 (List[str])

    def __init__(self, parent=None, scripts_dir: str = "./scripts/"):
        super().__init__(parent)
        self.setWindowTitle("脚本库")
        self.resize(700, 500)

        self._scripts_dir = scripts_dir
        self._script_metas: Dict[str, ScriptMeta] = {}  # filepath -> ScriptMeta

        self._init_ui()
        self._connect_signals()
        self._ensure_scripts_dir()
        self._refresh_script_list()

    # ---- UI 初始化 ----

    def _init_ui(self):
        """构建界面布局。"""
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(10, 10, 10, 10)
        main_layout.setSpacing(8)

        # ---- 顶部：搜索栏 + 操作按钮 ----
        top_layout = QHBoxLayout()

        self._search_edit = QLineEdit()
        self._search_edit.setPlaceholderText("按名称搜索脚本...")
        self._search_edit.setClearButtonEnabled(True)
        top_layout.addWidget(self._search_edit, stretch=1)

        self._btn_import = QPushButton("导入脚本")
        self._btn_new = QPushButton("新建脚本")
        self._btn_batch_run = QPushButton("批量运行")
        self._btn_delete = QPushButton("删除选中")

        top_layout.addWidget(self._btn_import)
        top_layout.addWidget(self._btn_new)
        top_layout.addWidget(self._btn_batch_run)
        top_layout.addWidget(self._btn_delete)

        main_layout.addLayout(top_layout)

        # ---- 中部：脚本列表 ----
        list_group = QGroupBox("脚本列表")
        list_layout = QVBoxLayout(list_group)

        self._script_list = QListWidget()
        self._script_list.setSelectionMode(
            QAbstractItemView.SelectionMode.ExtendedSelection
        )
        self._script_list.setContextMenuPolicy(
            Qt.ContextMenuPolicy.CustomContextMenu
        )
        self._script_list.setFont(QFont("Microsoft YaHei", 10))
        list_layout.addWidget(self._script_list)

        main_layout.addWidget(list_group, stretch=1)

        # ---- 底部：脚本信息面板 ----
        self._info_group = QGroupBox("脚本信息")
        info_layout = QFormLayout(self._info_group)
        info_layout.setSpacing(6)

        self._lbl_info_name = QLabel("--")
        self._lbl_info_steps = QLabel("--")
        self._lbl_info_duration = QLabel("--")
        self._lbl_info_created = QLabel("--")
        self._lbl_info_modified = QLabel("--")
        self._lbl_info_path = QLabel("--")

        info_layout.addRow("名称:", self._lbl_info_name)
        info_layout.addRow("步骤数:", self._lbl_info_steps)
        info_layout.addRow("总时长:", self._lbl_info_duration)
        info_layout.addRow("创建时间:", self._lbl_info_created)
        info_layout.addRow("修改时间:", self._lbl_info_modified)
        info_layout.addRow("文件路径:", self._lbl_info_path)

        main_layout.addWidget(self._info_group)

    # ---- 信号连接 ----

    def _connect_signals(self):
        """连接信号和槽。"""
        # 搜索实时过滤
        self._search_edit.textChanged.connect(self._on_search_text_changed)

        # 列表事件
        self._script_list.itemDoubleClicked.connect(self._on_item_double_clicked)
        self._script_list.itemSelectionChanged.connect(self._on_selection_changed)
        self._script_list.customContextMenuRequested.connect(
            self._on_context_menu
        )

        # 按钮
        self._btn_import.clicked.connect(self._on_import)
        self._btn_new.clicked.connect(self._on_new_script)
        self._btn_batch_run.clicked.connect(self._on_batch_run)
        self._btn_delete.clicked.connect(self._on_delete_selected)

    # ---- 脚本目录管理 ----

    def _ensure_scripts_dir(self):
        """确保脚本目录存在。"""
        try:
            os.makedirs(self._scripts_dir, exist_ok=True)
        except OSError:
            pass

    def _scan_scripts(self) -> List[str]:
        """扫描脚本目录中的 .json 文件，返回文件路径列表。"""
        json_files = []
        if not os.path.isdir(self._scripts_dir):
            return json_files
        try:
            for filename in os.listdir(self._scripts_dir):
                if filename.lower().endswith(".json"):
                    json_files.append(
                        os.path.join(self._scripts_dir, filename)
                    )
        except OSError:
            pass
        return sorted(json_files)

    def _refresh_script_list(self):
        """刷新脚本列表（重新扫描目录）。"""
        current_search = self._search_edit.text().strip().lower()

        # 重新扫描并构建元数据
        filepaths = self._scan_scripts()
        self._script_metas.clear()
        for fp in filepaths:
            meta = ScriptMeta.from_json_file(fp)
            self._script_metas[fp] = meta

        # 填充列表
        self._script_list.blockSignals(True)
        self._script_list.clear()

        for fp, meta in self._script_metas.items():
            if current_search and current_search not in meta.name.lower():
                continue
            item = QListWidgetItem(meta.display_text())
            item.setData(Qt.ItemDataRole.UserRole, fp)
            self._script_list.addItem(item)

        self._script_list.blockSignals(False)

        # 如果有搜索文本，保持过滤状态
        if current_search:
            self._apply_filter(current_search)

    def _apply_filter(self, keyword: str):
        """根据关键字过滤列表项。"""
        keyword = keyword.lower()
        for i in range(self._script_list.count()):
            item = self._script_list.item(i)
            fp = item.data(Qt.ItemDataRole.UserRole)
            meta = self._script_metas.get(fp)
            if meta and keyword in meta.name.lower():
                item.setHidden(False)
            else:
                item.setHidden(True)

    # ---- 槽函数 ----

    def _on_search_text_changed(self, text: str):
        """搜索框文本变化时实时过滤。"""
        keyword = text.strip().lower()
        if not keyword:
            for i in range(self._script_list.count()):
                self._script_list.item(i).setHidden(False)
        else:
            self._apply_filter(keyword)

    def _on_item_double_clicked(self, item: QListWidgetItem):
        """双击列表项：加载脚本到主窗口。"""
        filepath = item.data(Qt.ItemDataRole.UserRole)
        if filepath:
            self.script_selected.emit(filepath)

    def _on_selection_changed(self):
        """选中项变化时更新信息面板。"""
        items = self._script_list.selectedItems()
        if items:
            item = items[0]
            filepath = item.data(Qt.ItemDataRole.UserRole)
            meta = self._script_metas.get(filepath)
            if meta:
                self._update_info_panel(meta)
        else:
            self._clear_info_panel()

    def _on_context_menu(self, pos):
        """右键菜单。"""
        item = self._script_list.itemAt(pos)
        if not item:
            return

        filepath = item.data(Qt.ItemDataRole.UserRole)
        menu = QMenu(self)

        action_run = menu.addAction("运行")
        action_edit = menu.addAction("编辑")
        action_rename = menu.addAction("重命名")
        menu.addSeparator()
        action_export = menu.addAction("导出")
        menu.addSeparator()
        action_delete = menu.addAction("删除")

        chosen = menu.exec(self._script_list.mapToGlobal(pos))

        if chosen == action_run:
            self.script_run_requested.emit(filepath)
        elif chosen == action_edit:
            self.script_selected.emit(filepath)
        elif chosen == action_rename:
            self._rename_script(filepath)
        elif chosen == action_export:
            self._export_script(filepath)
        elif chosen == action_delete:
            self._delete_script(filepath)

    def _on_import(self):
        """导入脚本：从文件选择对话框中选择 .json 文件导入到脚本库。"""
        filepaths, _ = QFileDialog.getOpenFileNames(
            self,
            "导入脚本",
            "",
            "JSON 脚本文件 (*.json)",
        )
        if not filepaths:
            return

        imported: List[str] = []
        for src_path in filepaths:
            try:
                # 验证是否为合法的脚本 JSON
                with open(src_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if "actions" not in data:
                    QMessageBox.warning(
                        self,
                        "导入失败",
                        f"文件 {os.path.basename(src_path)} 不是有效的脚本文件。",
                    )
                    continue

                # 复制到脚本目录
                filename = os.path.basename(src_path)
                dest_path = os.path.join(self._scripts_dir, filename)
                # 如果目标已存在，自动重命名
                if os.path.exists(dest_path):
                    base, ext = os.path.splitext(filename)
                    counter = 1
                    while os.path.exists(dest_path):
                        dest_path = os.path.join(
                            self._scripts_dir, f"{base}_{counter}{ext}"
                        )
                        counter += 1

                shutil.copy2(src_path, dest_path)
                imported.append(dest_path)
            except (json.JSONDecodeError, OSError, shutil.Error) as e:
                QMessageBox.warning(
                    self,
                    "导入失败",
                    f"导入 {os.path.basename(src_path)} 失败:\n{e}",
                )

        if imported:
            self._refresh_script_list()
            self.scripts_imported.emit(imported)
            QMessageBox.information(
                self, "导入完成", f"成功导入 {len(imported)} 个脚本。"
            )

    def _on_new_script(self):
        """新建空白脚本。"""
        name, ok = QInputDialog.getText(
            self, "新建脚本", "请输入脚本名称:", text="新脚本"
        )
        if not ok or not name.strip():
            return

        name = name.strip()
        filename = f"{name}.json"
        filepath = os.path.join(self._scripts_dir, filename)

        # 避免文件名冲突
        if os.path.exists(filepath):
            base, ext = os.path.splitext(filename)
            counter = 1
            while os.path.exists(filepath):
                filepath = os.path.join(
                    self._scripts_dir, f"{base}_{counter}{ext}"
                )
                counter += 1

        now = datetime.now().isoformat()
        data = {
            "name": name,
            "created_time": now,
            "modified_time": now,
            "actions": [],
        }

        try:
            with open(filepath, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            self._refresh_script_list()
            # 选中新创建的脚本
            for i in range(self._script_list.count()):
                item = self._script_list.item(i)
                if item.data(Qt.ItemDataRole.UserRole) == filepath:
                    self._script_list.setCurrentItem(item)
                    break
        except OSError as e:
            QMessageBox.critical(
                self, "创建失败", f"创建脚本失败:\n{e}"
            )

    def _on_batch_run(self):
        """批量运行选中的脚本。"""
        items = self._script_list.selectedItems()
        if not items:
            QMessageBox.information(self, "提示", "请先选择要运行的脚本。")
            return

        filepaths = [
            item.data(Qt.ItemDataRole.UserRole) for item in items
        ]
        for fp in filepaths:
            self.script_run_requested.emit(fp)

    def _on_delete_selected(self):
        """删除选中的脚本。"""
        items = self._script_list.selectedItems()
        if not items:
            QMessageBox.information(self, "提示", "请先选择要删除的脚本。")
            return

        reply = QMessageBox.question(
            self,
            "确认删除",
            f"确定要删除选中的 {len(items)} 个脚本吗？\n此操作不可撤销。",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return

        for item in items:
            filepath = item.data(Qt.ItemDataRole.UserRole)
            self._delete_script(filepath, confirm=False)

        self._refresh_script_list()

    def _delete_script(self, filepath: str, confirm: bool = True):
        """删除单个脚本文件。"""
        if confirm:
            reply = QMessageBox.question(
                self,
                "确认删除",
                f"确定要删除脚本 \"{os.path.basename(filepath)}\" 吗？\n此操作不可撤销。",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if reply != QMessageBox.StandardButton.Yes:
                return

        try:
            os.remove(filepath)
            self._script_metas.pop(filepath, None)
        except OSError as e:
            QMessageBox.warning(
                self, "删除失败", f"删除脚本失败:\n{e}"
            )

    def _rename_script(self, filepath: str):
        """重命名脚本。"""
        meta = self._script_metas.get(filepath)
        old_name = meta.name if meta else os.path.splitext(
            os.path.basename(filepath)
        )[0]

        new_name, ok = QInputDialog.getText(
            self, "重命名脚本", "请输入新名称:", text=old_name
        )
        if not ok or not new_name.strip() or new_name.strip() == old_name:
            return

        new_name = new_name.strip()
        new_filename = f"{new_name}.json"
        new_filepath = os.path.join(self._scripts_dir, new_filename)

        # 避免文件名冲突
        if os.path.exists(new_filepath) and new_filepath != filepath:
            base, ext = os.path.splitext(new_filename)
            counter = 1
            while os.path.exists(new_filepath):
                new_filepath = os.path.join(
                    self._scripts_dir, f"{base}_{counter}{ext}"
                )
                counter += 1

        try:
            # 更新 JSON 中的 name 字段
            with open(filepath, "r", encoding="utf-8") as f:
                data = json.load(f)
            data["name"] = new_name
            data["modified_time"] = datetime.now().isoformat()

            # 如果文件名也变了，重命名文件
            if new_filepath != filepath:
                os.rename(filepath, new_filepath)
                filepath = new_filepath

            with open(filepath, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)

            self._refresh_script_list()
        except (json.JSONDecodeError, OSError) as e:
            QMessageBox.critical(
                self, "重命名失败", f"重命名脚本失败:\n{e}"
            )

    def _export_script(self, filepath: str):
        """导出脚本到用户指定位置。"""
        meta = self._script_metas.get(filepath)
        default_name = meta.name if meta else os.path.basename(filepath)
        dest_path, _ = QFileDialog.getSaveFileName(
            self,
            "导出脚本",
            f"{default_name}.json",
            "JSON 脚本文件 (*.json)",
        )
        if not dest_path:
            return

        try:
            shutil.copy2(filepath, dest_path)
            QMessageBox.information(
                self, "导出成功", f"脚本已导出到:\n{dest_path}"
            )
        except (OSError, shutil.Error) as e:
            QMessageBox.critical(
                self, "导出失败", f"导出脚本失败:\n{e}"
            )

    # ---- 信息面板 ----

    def _update_info_panel(self, meta: ScriptMeta):
        """更新脚本信息面板。"""
        self._lbl_info_name.setText(meta.name)
        self._lbl_info_steps.setText(str(meta.step_count))
        self._lbl_info_duration.setText(f"{meta.total_duration:.2f} 秒")

        if meta.created_time:
            try:
                dt = datetime.fromisoformat(meta.created_time)
                self._lbl_info_created.setText(dt.strftime("%Y-%m-%d %H:%M:%S"))
            except (ValueError, TypeError):
                self._lbl_info_created.setText(meta.created_time)
        else:
            self._lbl_info_created.setText("--")

        if meta.modified_time:
            try:
                dt = datetime.fromisoformat(meta.modified_time)
                self._lbl_info_modified.setText(dt.strftime("%Y-%m-%d %H:%M:%S"))
            except (ValueError, TypeError):
                self._lbl_info_modified.setText(meta.modified_time)
        else:
            self._lbl_info_modified.setText("--")

        self._lbl_info_path.setText(meta.filepath)

    def _clear_info_panel(self):
        """清空信息面板。"""
        for lbl in (
            self._lbl_info_name,
            self._lbl_info_steps,
            self._lbl_info_duration,
            self._lbl_info_created,
            self._lbl_info_modified,
            self._lbl_info_path,
        ):
            lbl.setText("--")

    # ---- 公共方法 ----

    def get_selected_script(self) -> Optional[str]:
        """返回当前选中的脚本文件路径，无选中返回 None。"""
        items = self._script_list.selectedItems()
        if items:
            return items[0].data(Qt.ItemDataRole.UserRole)
        return None

    def refresh(self):
        """刷新脚本列表（外部调用接口）。"""
        self._refresh_script_list()

    def set_scripts_dir(self, path: str):
        """设置脚本目录并刷新。"""
        self._scripts_dir = path
        self._ensure_scripts_dir()
        self._refresh_script_list()


# ---------------------------------------------------------------------------
# 独立运行入口
# ---------------------------------------------------------------------------

def main():
    app = QApplication([])
    app.setStyle("Fusion")
    dialog = ScriptLibraryDialog()
    dialog.show()
    app.exec()


if __name__ == "__main__":
    main()
