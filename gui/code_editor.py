# -*- coding: utf-8 -*-
"""
code_editor.py
功能完整的代码编辑器控件，对标按键精灵的脚本编辑器。
基于 PyQt6 的 QPlainTextEdit，支持行号、语法高亮、代码折叠、断点、自动缩进、括号匹配、代码补全等。
"""

from __future__ import annotations

import re
from typing import Dict, List, Optional, Set, Tuple

try:
    from PyQt6.QtCore import (
        Qt,
        QRect,
        QSize,
        pyqtSignal,
        QPoint,
    )
    from PyQt6.QtGui import (
        QColor,
        QFont,
        QKeyEvent,
        QMouseEvent,
        QPaintEvent,
        QPainter,
        QPen,
        QTextCharFormat,
        QTextCursor,
        QTextDocument,
        QTextFormat,
        QSyntaxHighlighter,
        QKeySequence,
        QResizeEvent,
        QWheelEvent,
    )
    from PyQt6.QtWidgets import (
        QPlainTextEdit,
        QWidget,
        QApplication,
        QCompleter,
    )
    from PyQt6.QtCore import QStringListModel
except Exception as _e:  # pragma: no cover
    raise ImportError("PyQt6 is required for code_editor.py") from _e


# ---------------------------------------------------------------------------
# 配色方案（VS Code 暗色主题风格）
# ---------------------------------------------------------------------------
class EditorTheme:
    BACKGROUND = QColor("#1e1e1e")
    FOREGROUND = QColor("#d4d4d4")
    LINE_NUMBER_BACKGROUND = QColor("#1e1e1e")
    LINE_NUMBER_FOREGROUND = QColor("#858585")
    CURRENT_LINE_BACKGROUND = QColor("#2a2d2e")
    DEBUG_CURRENT_LINE_BACKGROUND = QColor("#3d3a1a")
    SELECTION_BACKGROUND = QColor("#264f78")
    FOLD_INDICATOR = QColor("#c5c5c5")
    BREAKPOINT_COLOR = QColor("#e51400")

    # 语法高亮颜色
    KEYWORD_COLOR = QColor("#569cd6")
    COMMAND_COLOR = QColor("#dcdcaa")
    COMMENT_COLOR = QColor("#6a9955")
    STRING_COLOR = QColor("#ce9178")
    NUMBER_COLOR = QColor("#b5cea8")
    FUNCTION_COLOR = QColor("#dcdcaa")
    OPERATOR_COLOR = QColor("#d4d4d4")
    IDENTIFIER_COLOR = QColor("#9cdcfe")


# ---------------------------------------------------------------------------
# 常量定义
# ---------------------------------------------------------------------------
KEYWORDS: Set[str] = {
    "If", "ElseIf", "Else", "EndIf",
    "For", "Next",
    "While", "Wend",
    "Do", "Loop",
    "Sub", "EndSub",
    "Function", "EndFunction",
    "Dim", "Global", "Local",
    "Call", "Return", "Exit",
    "Then", "And", "Or", "Not",
    "True", "False",
}

COMMANDS: Set[str] = {
    "KeyPress", "KeyDown", "KeyUp",
    "LeftClick", "RightClick", "DoubleClick",
    "MoveTo", "MoveR", "MouseGetPos",
    "WheelUp", "WheelDown",
    "Delay", "FindColor", "FindPic", "GetColor",
    "SnapShot", "TracePrint", "SendString",
    "RunApp", "MessageBox", "ExitScript", "SetTimer",
}

BUILTIN_FUNCTIONS: Set[str] = {
    "CStr", "CInt", "CLng", "CDbl", "CBool",
    "Abs", "Len", "Mid", "Left", "Right",
    "Trim", "LTrim", "RTrim",
    "UCase", "LCase",
    "InStr", "InStrRev",
    "Replace", "Split", "Join",
    "Asc", "Chr",
    "Int", "Fix", "Round", "Sgn",
    "Now", "Date", "Time", "Timer",
    "Randomize", "Rnd",
    "MsgBox", "InputBox",
    "CreateObject",
}

BLOCK_START_KEYWORDS: Set[str] = {"If", "For", "While", "Do", "Sub", "Function"}
BLOCK_END_KEYWORDS: Set[str] = {"EndIf", "Next", "Wend", "Loop", "EndSub", "EndFunction"}
BLOCK_PAIRS: Dict[str, str] = {
    "If": "EndIf",
    "For": "Next",
    "While": "Wend",
    "Do": "Loop",
    "Sub": "EndSub",
    "Function": "EndFunction",
}
REVERSE_BLOCK_PAIRS: Dict[str, str] = {v: k for k, v in BLOCK_PAIRS.items()}

ALL_COMPLETION_WORDS: List[str] = sorted(KEYWORDS | COMMANDS | BUILTIN_FUNCTIONS)

FOLD_MARKER_SIZE: int = 10


# ---------------------------------------------------------------------------
# LineNumberArea：行号区域 + 折叠标记 + 断点
# ---------------------------------------------------------------------------
class LineNumberArea(QWidget):
    """编辑器左侧行号区域，同时负责绘制折叠标记和断点。"""

    def __init__(self, editor: "CodeEditor") -> None:
        super().__init__(editor)
        self._editor = editor
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    # ---- QWidget 接口 ----

    def sizeHint(self) -> QSize:
        return QSize(self._editor.line_number_area_width(), 0)

    def paintEvent(self, event: QPaintEvent) -> None:
        self._editor.line_number_area_paint_event(event)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            line = self._editor.line_at_y(event.position().y())
            if line >= 0:
                # 判断点击的是折叠标记区域还是断点区域
                x = event.position().x()
                fold_x = self._editor.fold_marker_x()
                if abs(x - fold_x) <= FOLD_MARKER_SIZE:
                    self._editor.toggle_fold(line)
                else:
                    self._editor.toggle_breakpoint(line)
        super().mousePressEvent(event)

    def wheelEvent(self, event: QWheelEvent) -> None:
        # 将滚轮事件转发给编辑器，保持同步滚动
        self._editor.wheelEvent(event)


# ---------------------------------------------------------------------------
# SyntaxHighlighter：语法高亮
# ---------------------------------------------------------------------------
class SyntaxHighlighter(QSyntaxHighlighter):
    """按键精灵脚本语法高亮器。"""

    def __init__(self, document: QTextDocument) -> None:
        super().__init__(document)
        self._init_formats()
        self._build_rules()

    def _init_formats(self) -> None:
        self.keyword_fmt = QTextCharFormat()
        self.keyword_fmt.setForeground(EditorTheme.KEYWORD_COLOR)
        self.keyword_fmt.setFontWeight(QFont.Weight.Bold)

        self.command_fmt = QTextCharFormat()
        self.command_fmt.setForeground(EditorTheme.COMMAND_COLOR)

        self.comment_fmt = QTextCharFormat()
        self.comment_fmt.setForeground(EditorTheme.COMMENT_COLOR)
        self.comment_fmt.setFontItalic(True)

        self.string_fmt = QTextCharFormat()
        self.string_fmt.setForeground(EditorTheme.STRING_COLOR)

        self.number_fmt = QTextCharFormat()
        self.number_fmt.setForeground(EditorTheme.NUMBER_COLOR)

        self.function_fmt = QTextCharFormat()
        self.function_fmt.setForeground(EditorTheme.FUNCTION_COLOR)

        self.operator_fmt = QTextCharFormat()
        self.operator_fmt.setForeground(EditorTheme.OPERATOR_COLOR)

        self.identifier_fmt = QTextCharFormat()
        self.identifier_fmt.setForeground(EditorTheme.IDENTIFIER_COLOR)

    def _build_rules(self) -> None:
        # 正则规则列表，按优先级排序
        self.rules: List[Tuple[re.Pattern, QTextCharFormat]] = []

        # 1. 注释（// 或 Rem 开头）
        self.rules.append((re.compile(r"//.*"), self.comment_fmt))
        self.rules.append((re.compile(r"\bRem\b.*", re.IGNORECASE), self.comment_fmt))

        # 2. 字符串（双引号包裹，支持转义）
        self.rules.append((re.compile(r'"(?:[^"\\]|\\.)*"'), self.string_fmt))

        # 3. 数字（整数、浮点数、十六进制）
        self.rules.append((re.compile(r"\b0[xX][0-9a-fA-F]+\b"), self.number_fmt))
        self.rules.append((re.compile(r"\b\d+\.\d+([eE][+-]?\d+)?\b"), self.number_fmt))
        self.rules.append((re.compile(r"\b\d+\b"), self.number_fmt))

        # 4. 关键字（不区分大小写）
        kw_pattern = r"\b(" + "|".join(re.escape(k) for k in KEYWORDS) + r")\b"
        self.rules.append((re.compile(kw_pattern, re.IGNORECASE), self.keyword_fmt))

        # 5. 命令（不区分大小写）
        cmd_pattern = r"\b(" + "|".join(re.escape(c) for c in COMMANDS) + r")\b"
        self.rules.append((re.compile(cmd_pattern, re.IGNORECASE), self.command_fmt))

        # 6. 内置函数（不区分大小写）
        func_pattern = r"\b(" + "|".join(re.escape(f) for f in BUILTIN_FUNCTIONS) + r")\b"
        self.rules.append((re.compile(func_pattern, re.IGNORECASE), self.function_fmt))

    def highlightBlock(self, text: str) -> None:
        # 先应用默认格式（不做额外处理，保留文档默认样式）
        # 依次应用规则
        for pattern, fmt in self.rules:
            for match in pattern.finditer(text):
                start, end = match.span()
                self.setFormat(start, end - start, fmt)

        # 括号匹配高亮由编辑器单独处理，不在这里实现


# ---------------------------------------------------------------------------
# CodeEditor：主编辑器类
# ---------------------------------------------------------------------------
class CodeEditor(QPlainTextEdit):
    """
    按键精灵风格的脚本代码编辑器。

    功能：
    - 行号显示
    - 语法高亮
    - 代码折叠（简化版）
    - 断点支持
    - 当前行高亮（调试）
    - 自动缩进
    - 括号匹配
    - 代码补全
    - 深色主题
    """

    breakpoint_toggled = pyqtSignal(int, bool)
    """参数：行号(0-based), 是否启用"""

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)

        # ---- 内部状态 ----
        self._breakpoints: Set[int] = set()
        self._folded_lines: Set[int] = set()  # 被折叠的起始行（0-based）
        self._current_debug_line: int = -1
        self._block_structure: List[Tuple[int, int, str]] = []  # (start, end, block_type)
        self._last_match_pos: int = -1

        # ---- 初始化 UI ----
        self._setup_ui()
        self._setup_completer()
        self._setup_signals()

        # ---- 初始化高亮 ----
        self._highlighter = SyntaxHighlighter(self.document())

    # ------------------------------------------------------------------
    # UI 初始化
    # ------------------------------------------------------------------
    def _setup_ui(self) -> None:
        # 字体
        font = QFont("Consolas", 11)
        if not QFont(font).exactMatch():
            font = QFont("Courier New", 11)
        if not QFont(font).exactMatch():
            font = QFont("Monospace", 11)
        font.setFixedPitch(True)
        self.setFont(font)

        # 颜色 / 样式
        self.setStyleSheet(f"""
            QPlainTextEdit {{
                background-color: {EditorTheme.BACKGROUND.name()};
                color: {EditorTheme.FOREGROUND.name()};
                selection-background-color: {EditorTheme.SELECTION_BACKGROUND.name()};
                border: none;
            }}
        """)

        # 当前行高亮
        self.setCursorWidth(2)

        # 行号区域
        self._line_number_area = LineNumberArea(self)
        self.update_line_number_area_width(0)

    def _setup_completer(self) -> None:
        self._completer = QCompleter(ALL_COMPLETION_WORDS, self)
        self._completer.setWidget(self)
        self._completer.setCompletionMode(QCompleter.CompletionMode.PopupCompletion)
        self._completer.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        self._completer.setModelSorting(QCompleter.ModelSorting.CaseInsensitivelySortedModel)
        self._completer.activated.connect(self._insert_completion)

    def _setup_signals(self) -> None:
        self.blockCountChanged.connect(self.update_line_number_area_width)
        self.updateRequest.connect(self._on_update_request)
        self.cursorPositionChanged.connect(self._on_cursor_position_changed)
        self.textChanged.connect(self._on_text_changed)

    # ------------------------------------------------------------------
    # 行号区域宽度计算
    # ------------------------------------------------------------------
    def line_number_area_width(self) -> int:
        digits = max(1, len(str(self.blockCount())))
        # 行号宽度 + 折叠标记宽度 + 断点圆点宽度 + 边距
        fold_width = FOLD_MARKER_SIZE + 8
        breakpoint_width = 14
        padding = 12
        fm = self.fontMetrics()
        return fm.horizontalAdvance("9") * digits + fold_width + breakpoint_width + padding

    def fold_marker_x(self) -> int:
        # 折叠标记的中心 X 坐标
        fm = self.fontMetrics()
        digits = max(1, len(str(self.blockCount())))
        line_num_width = fm.horizontalAdvance("9") * digits + 6
        return line_num_width + FOLD_MARKER_SIZE // 2 + 2

    def update_line_number_area_width(self, _new_block_count: int) -> None:
        self.setViewportMargins(self.line_number_area_width(), 0, 0, 0)

    def _on_update_request(self, rect: QRect, dy: int) -> None:
        if dy != 0:
            self._line_number_area.scroll(0, dy)
        else:
            self._line_number_area.update(
                0, rect.y(), self._line_number_area.width(), rect.height()
            )
        if rect.contains(self.viewport().rect()):
            self.update_line_number_area_width(0)

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        cr = self.contentsRect()
        self._line_number_area.setGeometry(
            QRect(cr.left(), cr.top(), self.line_number_area_width(), cr.height())
        )

    # ------------------------------------------------------------------
    # 行号区域绘制
    # ------------------------------------------------------------------
    def line_number_area_paint_event(self, event: QPaintEvent) -> None:
        painter = QPainter(self._line_number_area)
        painter.fillRect(event.rect(), EditorTheme.LINE_NUMBER_BACKGROUND)

        block = self.firstVisibleBlock()
        block_number = block.blockNumber()
        top = round(self.blockBoundingGeometry(block).translated(self.contentOffset()).top())
        bottom = top + round(self.blockBoundingRect(block).height())

        fm = self.fontMetrics()
        digits = max(1, len(str(self.blockCount())))
        line_num_width = fm.horizontalAdvance("9") * digits + 6
        fold_x = self.fold_marker_x()

        while block.isValid() and top <= event.rect().bottom():
            if block.isVisible() and bottom >= event.rect().top():
                # 当前行背景
                if block_number == self.textCursor().blockNumber():
                    painter.fillRect(
                        0, top, self._line_number_area.width(), fm.height(),
                        EditorTheme.CURRENT_LINE_BACKGROUND,
                    )

                # 调试当前行背景
                if block_number == self._current_debug_line:
                    painter.fillRect(
                        0, top, self._line_number_area.width(), fm.height(),
                        EditorTheme.DEBUG_CURRENT_LINE_BACKGROUND,
                    )

                # 断点圆点
                if block_number in self._breakpoints:
                    painter.setBrush(EditorTheme.BREAKPOINT_COLOR)
                    painter.setPen(Qt.PenStyle.NoPen)
                    painter.drawEllipse(
                        QPoint(line_num_width + 4, top + fm.height() // 2),
                        5, 5,
                    )

                # 折叠标记
                fold_info = self._get_fold_info_for_line(block_number)
                if fold_info is not None:
                    is_folded = block_number in self._folded_lines
                    self._draw_fold_marker(painter, fold_x, top + fm.height() // 2, is_folded)

                # 行号文字
                painter.setPen(EditorTheme.LINE_NUMBER_FOREGROUND)
                painter.drawText(
                    0, top, line_num_width, fm.height(),
                    Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                    str(block_number + 1),
                )

            block = block.next()
            top = bottom
            bottom = top + round(self.blockBoundingRect(block).height())
            block_number += 1

        painter.end()

    def _draw_fold_marker(self, painter: QPainter, cx: int, cy: int, collapsed: bool) -> None:
        painter.setPen(QPen(EditorTheme.FOLD_INDICATOR, 1))
        painter.setBrush(EditorTheme.BACKGROUND)
        half = FOLD_MARKER_SIZE // 2
        rect = QRect(cx - half, cy - half, FOLD_MARKER_SIZE, FOLD_MARKER_SIZE)
        painter.drawRect(rect)
        painter.drawLine(cx - half + 2, cy, cx + half - 2, cy)
        if collapsed:
            painter.drawLine(cx, cy - half + 2, cx, cy + half - 2)

    def line_at_y(self, y: float) -> int:
        block = self.firstVisibleBlock()
        block_number = block.blockNumber()
        top = round(self.blockBoundingGeometry(block).translated(self.contentOffset()).top())
        bottom = top + round(self.blockBoundingRect(block).height())
        while block.isValid():
            if block.isVisible() and top <= y < bottom:
                return block_number
            block = block.next()
            top = bottom
            bottom = top + round(self.blockBoundingRect(block).height())
            block_number += 1
        return -1

    # ------------------------------------------------------------------
    # 代码折叠
    # ------------------------------------------------------------------
    def _on_text_changed(self) -> None:
        self._update_block_structure()

    def _update_block_structure(self) -> None:
        """分析文本块结构，用于折叠。"""
        self._block_structure.clear()
        doc = self.document()
        stack: List[Tuple[int, str]] = []  # (block_number, block_type)
        for i in range(doc.blockCount()):
            block = doc.findBlockByNumber(i)
            text = block.text().strip()
            if not text:
                continue
            first_word = text.split()[0]
            upper = first_word
            if upper in BLOCK_START_KEYWORDS:
                stack.append((i, upper))
            elif upper in BLOCK_END_KEYWORDS:
                if stack:
                    start, btype = stack.pop()
                    if BLOCK_PAIRS.get(btype) == upper:
                        self._block_structure.append((start, i, btype))
        # 清理已失效的折叠
        valid_starts = {s for s, _, _ in self._block_structure}
        self._folded_lines = {ln for ln in self._folded_lines if ln in valid_starts}

    def _get_fold_info_for_line(self, line: int) -> Optional[Tuple[int, int, str]]:
        for start, end, btype in self._block_structure:
            if start == line:
                return (start, end, btype)
        return None

    def toggle_fold(self, line: int) -> None:
        info = self._get_fold_info_for_line(line)
        if info is None:
            return
        start, end, _ = info
        if line in self._folded_lines:
            # 展开
            self._folded_lines.discard(line)
            for i in range(start + 1, end + 1):
                block = self.document().findBlockByNumber(i)
                block.setVisible(True)
        else:
            # 折叠
            self._folded_lines.add(line)
            for i in range(start + 1, end + 1):
                block = self.document().findBlockByNumber(i)
                block.setVisible(False)
        self.document().markContentsDirty(0, self.document().characterCount())
        self.viewport().update()
        self._line_number_area.update()

    # ------------------------------------------------------------------
    # 断点
    # ------------------------------------------------------------------
    def toggle_breakpoint(self, line: int) -> None:
        if line < 0 or line >= self.document().blockCount():
            return
        if line in self._breakpoints:
            self._breakpoints.discard(line)
            enabled = False
        else:
            self._breakpoints.add(line)
            enabled = True
        self._line_number_area.update()
        self.breakpoint_toggled.emit(line, enabled)

    def has_breakpoint(self, line: int) -> bool:
        return line in self._breakpoints

    def clear_all_breakpoints(self) -> None:
        self._breakpoints.clear()
        self._line_number_area.update()

    def breakpoints(self) -> Set[int]:
        return set(self._breakpoints)

    # ------------------------------------------------------------------
    # 当前调试行
    # ------------------------------------------------------------------
    def set_current_line(self, line: int) -> None:
        self._current_debug_line = line
        self._line_number_area.update()
        if line >= 0:
            block = self.document().findBlockByNumber(line)
            cursor = QTextCursor(block)
            self.setTextCursor(cursor)
            self.centerCursor()

    def clear_current_line(self) -> None:
        self._current_debug_line = -1
        self._line_number_area.update()

    # ------------------------------------------------------------------
    # 当前行高亮（普通编辑状态）
    # ------------------------------------------------------------------
    def _on_cursor_position_changed(self) -> None:
        self._highlight_current_line()
        self._line_number_area.update()

    def _highlight_current_line(self) -> None:
        extra_selections = []
        if not self.isReadOnly():
            selection = QPlainTextEdit.ExtraSelection()
            line_color = EditorTheme.CURRENT_LINE_BACKGROUND
            selection.format.setBackground(line_color)
            selection.format.setProperty(QTextFormat.Property.FullWidthSelection, True)
            selection.cursor = self.textCursor()
            selection.cursor.clearSelection()
            extra_selections.append(selection)
        self.setExtraSelections(extra_selections)

    # ------------------------------------------------------------------
    # 自动缩进
    # ------------------------------------------------------------------
    def keyPressEvent(self, event: QKeyEvent) -> None:
        key = event.key()
        modifiers = event.modifiers()

        # Tab 补全触发
        if key == Qt.Key.Key_Tab and self._completer.popup().isVisible():
            self._completer.activated.emit(self._completer.currentCompletion())
            return

        # Enter / Return：自动缩进
        if key in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            cursor = self.textCursor()
            block = cursor.block()
            text = block.text()
            indent = self._get_indent(text)

            # 判断是否需要增加缩进
            stripped = text.strip()
            first_word = stripped.split()[0] if stripped else ""
            if first_word in BLOCK_START_KEYWORDS:
                indent += "    "

            cursor.insertBlock()
            cursor.insertText(indent)
            self.setTextCursor(cursor)
            return

        # Backspace：智能删除缩进
        if key == Qt.Key.Key_Backspace and not modifiers:
            cursor = self.textCursor()
            if cursor.atBlockStart() or not cursor.hasSelection():
                block = cursor.block()
                text_before = block.text()[:cursor.positionInBlock()]
                if text_before and text_before == " " * len(text_before) and len(text_before) > 0:
                    # 删除 4 个空格或全部
                    remove = 4 if len(text_before) >= 4 else len(text_before)
                    for _ in range(remove):
                        cursor.deletePreviousChar()
                    return

        # 输入右括号时匹配左括号
        if key in (Qt.Key.Key_ParenRight, Qt.Key.Key_BracketRight, Qt.Key.Key_BraceRight):
            super().keyPressEvent(event)
            self._match_bracket()
            return

        # 代码补全触发字符
        super().keyPressEvent(event)
        self._maybe_show_completer()

    def _get_indent(self, text: str) -> str:
        """获取当前行的缩进空格。"""
        match = re.match(r"^(\s*)", text)
        return match.group(1) if match else ""

    def _maybe_show_completer(self) -> None:
        cursor = self.textCursor()
        line_text = cursor.block().text()
        pos = cursor.positionInBlock()
        prefix = line_text[:pos]
        # 提取当前词
        match = re.search(r"[A-Za-z_]\w*$", prefix)
        if match:
            word = match.group(0)
            if len(word) >= 1:
                self._completer.setCompletionPrefix(word)
                if self._completer.completionCount() > 0:
                    cr = self.cursorRect()
                    cr.setWidth(
                        self._completer.popup().sizeHintForColumn(0)
                        + self._completer.popup().verticalScrollBar().sizeHint().width()
                    )
                    self._completer.complete(cr)
                return
        self._completer.popup().hide()

    def _insert_completion(self, completion: str) -> None:
        cursor = self.textCursor()
        line_text = cursor.block().text()
        pos = cursor.positionInBlock()
        prefix = line_text[:pos]
        match = re.search(r"[A-Za-z_]\w*$", prefix)
        if match:
            start_pos = cursor.position() - len(match.group(0))
            cursor.setPosition(start_pos)
            cursor.movePosition(QTextCursor.MoveOperation.EndOfWord, QTextCursor.MoveMode.KeepAnchor)
            cursor.removeSelectedText()
        cursor.insertText(completion)
        self.setTextCursor(cursor)

    # ------------------------------------------------------------------
    # 括号匹配
    # ------------------------------------------------------------------
    def _match_bracket(self) -> None:
        cursor = self.textCursor()
        pos = cursor.position()
        doc = self.document()
        if pos <= 0 or pos > doc.characterCount():
            return
        char = doc.characterAt(pos - 1)
        pairs = {")": "(", "]": "[", "}": "{"}
        open_char = pairs.get(char)
        if not open_char:
            return

        # 简单向前搜索匹配的左括号（忽略字符串和注释）
        depth = 1
        i = pos - 2
        while i >= 0:
            c = doc.characterAt(i)
            if c == char:
                depth += 1
            elif c == open_char:
                depth -= 1
                if depth == 0:
                    self._last_match_pos = i
                    self._highlight_bracket(i)
                    return
            i -= 1

    def _highlight_bracket(self, pos: int) -> None:
        cursor = QTextCursor(self.document())
        cursor.setPosition(pos)
        cursor.movePosition(QTextCursor.MoveOperation.NextCharacter, QTextCursor.MoveMode.KeepAnchor)

        selection = QTextEdit.ExtraSelection()
        selection.format.setBackground(QColor("#51504f"))
        selection.cursor = cursor

        # 保留当前行高亮
        extra = self.extraSelections()
        extra.append(selection)
        self.setExtraSelections(extra)

        # 使用 QTimer 清除高亮（需要导入 QTimer）
        try:
            from PyQt6.QtCore import QTimer
            QTimer.singleShot(500, self._highlight_current_line)
        except Exception:
            pass

    # ------------------------------------------------------------------
    # 公共方法
    # ------------------------------------------------------------------
    def set_text(self, text: str) -> None:
        self.setPlainText(text)
        self._update_block_structure()

    def get_text(self) -> str:
        return self.toPlainText()

    def get_line_text(self, line: int) -> str:
        block = self.document().findBlockByNumber(line)
        return block.text() if block.isValid() else ""

    def go_to_line(self, line: int) -> None:
        if 0 <= line < self.document().blockCount():
            block = self.document().findBlockByNumber(line)
            cursor = QTextCursor(block)
            self.setTextCursor(cursor)
            self.centerCursor()


# ---------------------------------------------------------------------------
# 简单的自测入口
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    import sys

    app = QApplication(sys.argv)

    editor = CodeEditor()
    editor.setWindowTitle("Code Editor Demo")
    editor.resize(900, 600)

    demo_script = '''// 这是一个示例脚本
Sub Main
    Dim x = 10
    Dim y = 20
    
    If x > 5 Then
        TracePrint "x is greater than 5"
        For i = 1 To 10
            MoveTo 100 + i, 200
            Delay 100
        Next
    ElseIf x == 5 Then
        TracePrint "x equals 5"
    Else
        TracePrint "x is less than 5"
    EndIf
    
    While y < 100
        y = y + 1
        Delay 10
    Wend
    
    Call MyFunction(x, y)
    
    MessageBox "Done"
EndSub

Function MyFunction(a, b)
    Dim result = a + b
    Return result
EndFunction
'''
    editor.set_text(demo_script)
    editor.show()
    sys.exit(app.exec())
