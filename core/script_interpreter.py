# -*- coding: utf-8 -*-
"""
脚本命令解释器模块
对标按键精灵的脚本命令体系，支持类 VBScript/QScript 风格的脚本语言。
提供词法分析、语法分析（AST）、执行器、变量环境等完整解释器架构。
"""

import re
import time
import threading
import enum
from typing import List, Dict, Optional, Any, Callable, Tuple
from dataclasses import dataclass, field

# ---------------------------------------------------------------------------
# 依赖模块 —— 优雅降级
# ---------------------------------------------------------------------------
try:
    import pyautogui
    PYAUTOGUI_AVAILABLE = True
except ImportError:
    PYAUTOGUI_AVAILABLE = False

try:
    from PIL import Image, ImageGrab
    PIL_AVAILABLE = True
except ImportError:
    PIL_AVAILABLE = False

# 尝试导入同项目的 automation 模块（Action 数据类）
try:
    from .automation import Action
    ACTION_CLASS_AVAILABLE = True
except ImportError:
    ACTION_CLASS_AVAILABLE = False
    Action = None  # type: ignore[assignment,misc]

# 尝试导入同项目的 image_finder 模块
try:
    from .image_finder import ImageFinder, get_image_finder
    IMAGE_FINDER_AVAILABLE = True
except ImportError:
    IMAGE_FINDER_AVAILABLE = False
    ImageFinder = None  # type: ignore[assignment,misc]
    get_image_finder = None  # type: ignore[assignment,misc]


# ===========================================================================
# 词法分析
# ===========================================================================

class TokenType(enum.Enum):
    """Token 类型枚举"""
    # 关键字
    KEYWORD = "KEYWORD"
    # 标识符（变量名 / 子程序名）
    IDENTIFIER = "IDENTIFIER"
    # 数字字面量（整数 / 浮点数）
    NUMBER = "NUMBER"
    # 字符串字面量
    STRING = "STRING"
    # 运算符
    PLUS = "PLUS"          # +
    MINUS = "MINUS"        # -
    STAR = "STAR"          # *
    SLASH = "SLASH"        # /
    EQ = "EQ"              # =
    NEQ = "NEQ"            # <>
    LT = "LT"              # <
    GT = "GT"              # >
    LTE = "LTE"            # <=
    GTE = "GTE"            # >=
    LPAREN = "LPAREN"      # (
    RPAREN = "RPAREN"      # )
    COMMA = "COMMA"        # ,
    # 分隔符
    NEWLINE = "NEWLINE"
    # 注释
    COMMENT = "COMMENT"
    # 未知 / 错误
    UNKNOWN = "UNKNOWN"


# 关键字集合（不区分大小写，统一存储为大写）
KEYWORDS = {
    "KEYPRESS", "KEYDOWN", "KEYUP",
    "LEFTCLICK", "RIGHTCLICK", "MIDDLECLICK",
    "MOVETO", "MOVER", "WHEELUP", "WHEELDOWN",
    "MOUSEGETPOS",
    "FINDCOLOR", "FINDPIC", "GETCOLOR", "SNAPSHOT",
    "IF", "THEN", "ELSEIF", "ELSE", "ENDIF",
    "FOR", "TO", "STEP", "NEXT",
    "WHILE", "WEND",
    "DO", "LOOP", "UNTIL",
    "DIM", "GLOBAL",
    "DELAY",
    "TRACEPRINT",
    "SUB", "ENDSUB",
    "FUNCTION", "ENDFUNCTION",
    "CALL",
    "AND", "OR", "NOT",
    "TRUE", "FALSE",
    "REM",
    "RETURN",
}


@dataclass
class Token:
    """词法单元"""
    type: TokenType
    value: str
    line: int
    col: int


# dataclass 已在文件顶部导入


class LexerError(Exception):
    """词法分析错误"""
    pass


class Lexer:
    """词法分析器：将脚本文本解析为 Token 列表"""

    def __init__(self, source: str):
        self.source = source
        self.pos = 0
        self.line = 1
        self.col = 1
        self.tokens: List[Token] = []

    def _advance(self) -> str:
        """前进一个字符"""
        ch = self.source[self.pos] if self.pos < len(self.source) else ""
        self.pos += 1
        if ch == "\n":
            self.line += 1
            self.col = 1
        else:
            self.col += 1
        return ch

    def _peek(self) -> str:
        """查看当前字符但不前进"""
        return self.source[self.pos] if self.pos < len(self.source) else ""

    def _skip_whitespace(self):
        """跳过空白字符（不含换行）"""
        while self._peek() in (" ", "\t", "\r"):
            self._advance()

    def _skip_comment(self):
        """跳过 // 或 Rem 注释"""
        if self._peek() == "/":
            if self.pos + 1 < len(self.source) and self.source[self.pos + 1] == "/":
                # // 单行注释
                while self._peek() != "" and self._peek() != "\n":
                    self._advance()
                return True
        # Rem 注释（行首或空白后）
        if self._peek().upper() == "R":
            rest = self.source[self.pos:].split("\n", 1)[0].strip()
            if rest.upper().startswith("REM ") or rest.upper() == "REM":
                while self._peek() != "" and self._peek() != "\n":
                    self._advance()
                return True
        return False

    def _read_string(self) -> str:
        """读取字符串字面量（双引号）"""
        result = ""
        self._advance()  # 跳过开头的 "
        while self._peek() != "" and self._peek() != '"':
            if self._peek() == "\\":
                self._advance()
                ch = self._advance()
                if ch == "n":
                    result += "\n"
                elif ch == "t":
                    result += "\t"
                elif ch == "\\":
                    result += "\\"
                elif ch == '"':
                    result += '"'
                else:
                    result += ch
            else:
                result += self._advance()
        if self._peek() == '"':
            self._advance()  # 跳过结尾的 "
        else:
            raise LexerError(f"第 {self.line} 行: 字符串未闭合，缺少结束引号")
        return result

    def _read_number(self) -> str:
        """读取数字字面量"""
        result = ""
        while self._peek().isdigit() or self._peek() == ".":
            result += self._advance()
        return result

    def _read_identifier(self) -> str:
        """读取标识符 / 关键字"""
        result = ""
        while self._peek() != "" and (self._peek().isalnum() or self._peek() == "_"):
            result += self._advance()
        return result

    def tokenize(self) -> List[Token]:
        """执行词法分析，返回 Token 列表"""
        self.tokens = []
        while self.pos < len(self.source):
            start_col = self.col
            start_line = self.line

            # 跳过空白
            self._skip_whitespace()

            # 换行
            if self._peek() == "\n":
                self._advance()
                self.tokens.append(Token(TokenType.NEWLINE, "\n", start_line, start_col))
                continue

            # 注释
            if self._skip_comment():
                continue

            # 空文件或尾部空白
            if self.pos >= len(self.source):
                break

            ch = self._peek()

            # 字符串
            if ch == '"':
                value = self._read_string()
                self.tokens.append(Token(TokenType.STRING, value, start_line, start_col))
                continue

            # 数字
            if ch.isdigit():
                value = self._read_number()
                self.tokens.append(Token(TokenType.NUMBER, value, start_line, start_col))
                continue

            # 标识符 / 关键字
            if ch.isalpha() or ch == "_":
                value = self._read_identifier()
                upper = value.upper()
                if upper in KEYWORDS:
                    self.tokens.append(Token(TokenType.KEYWORD, upper, start_line, start_col))
                else:
                    self.tokens.append(Token(TokenType.IDENTIFIER, value, start_line, start_col))
                continue

            # 运算符 / 分隔符
            self._advance()
            if ch == "+":
                self.tokens.append(Token(TokenType.PLUS, "+", start_line, start_col))
            elif ch == "-":
                self.tokens.append(Token(TokenType.MINUS, "-", start_line, start_col))
            elif ch == "*":
                self.tokens.append(Token(TokenType.STAR, "*", start_line, start_col))
            elif ch == "/":
                self.tokens.append(Token(TokenType.SLASH, "/", start_line, start_col))
            elif ch == "=":
                self.tokens.append(Token(TokenType.EQ, "=", start_line, start_col))
            elif ch == "<":
                if self._peek() == ">":
                    self._advance()
                    self.tokens.append(Token(TokenType.NEQ, "<>", start_line, start_col))
                elif self._peek() == "=":
                    self._advance()
                    self.tokens.append(Token(TokenType.LTE, "<=", start_line, start_col))
                else:
                    self.tokens.append(Token(TokenType.LT, "<", start_line, start_col))
            elif ch == ">":
                if self._peek() == "=":
                    self._advance()
                    self.tokens.append(Token(TokenType.GTE, ">=", start_line, start_col))
                else:
                    self.tokens.append(Token(TokenType.GT, ">", start_line, start_col))
            elif ch == "(":
                self.tokens.append(Token(TokenType.LPAREN, "(", start_line, start_col))
            elif ch == ")":
                self.tokens.append(Token(TokenType.RPAREN, ")", start_line, start_col))
            elif ch == ",":
                self.tokens.append(Token(TokenType.COMMA, ",", start_line, start_col))
            else:
                self.tokens.append(Token(TokenType.UNKNOWN, ch, start_line, start_col))

        return self.tokens


# ===========================================================================
# 语法分析 —— AST 节点定义
# ===========================================================================

class ASTNodeType(enum.Enum):
    """AST 节点类型"""
    # 程序根节点
    PROGRAM = "PROGRAM"
    # 键鼠命令
    KEY_PRESS = "KEY_PRESS"
    KEY_DOWN = "KEY_DOWN"
    KEY_UP = "KEY_UP"
    LEFT_CLICK = "LEFT_CLICK"
    RIGHT_CLICK = "RIGHT_CLICK"
    MIDDLE_CLICK = "MIDDLE_CLICK"
    MOVE_TO = "MOVE_TO"
    MOVE_R = "MOVE_R"
    WHEEL_UP = "WHEEL_UP"
    WHEEL_DOWN = "WHEEL_DOWN"
    MOUSE_GET_POS = "MOUSE_GET_POS"
    # 屏幕命令
    FIND_COLOR = "FIND_COLOR"
    FIND_PIC = "FIND_PIC"
    GET_COLOR = "GET_COLOR"
    SNAPSHOT = "SNAPSHOT"
    # 延时
    DELAY = "DELAY"
    # 输出
    TRACE_PRINT = "TRACE_PRINT"
    # 变量
    DIM = "DIM"
    GLOBAL_DECL = "GLOBAL_DECL"
    ASSIGN = "ASSIGN"
    # 条件
    IF = "IF"
    # 循环
    FOR = "FOR"
    WHILE = "WHILE"
    DO_LOOP = "DO_LOOP"
    # 子程序
    SUB = "SUB"
    FUNCTION = "FUNCTION"
    CALL = "CALL"
    RETURN = "RETURN"
    # 表达式
    BINARY_EXPR = "BINARY_EXPR"
    UNARY_EXPR = "UNARY_EXPR"
    NUMBER_LITERAL = "NUMBER_LITERAL"
    STRING_LITERAL = "STRING_LITERAL"
    BOOL_LITERAL = "BOOL_LITERAL"
    VARIABLE = "VARIABLE"
    # 注释
    COMMENT = "COMMENT"


@dataclass
class ASTNode:
    """AST 节点"""
    type: ASTNodeType
    line: int = 0
    children: List["ASTNode"] = field(default_factory=list)
    # 通用属性字典
    attrs: Dict[str, Any] = field(default_factory=dict)


class ParseError(Exception):
    """语法分析错误"""
    pass


class Parser:
    """语法分析器：将 Token 列表解析为 AST"""

    def __init__(self, tokens: List[Token]):
        self.tokens = tokens
        self.pos = 0

    def _current(self) -> Optional[Token]:
        """当前 Token"""
        if self.pos < len(self.tokens):
            return self.tokens[self.pos]
        return None

    def _peek(self) -> Optional[Token]:
        """向前看一个 Token"""
        idx = self.pos
        # 跳过 NEWLINE
        while idx < len(self.tokens) and self.tokens[idx].type == TokenType.NEWLINE:
            idx += 1
        if idx < len(self.tokens):
            return self.tokens[idx]
        return None

    def _advance(self) -> Optional[Token]:
        """前进并返回当前 Token"""
        tok = self._current()
        if tok is not None:
            self.pos += 1
        return tok

    def _skip_newlines(self):
        """跳过连续的 NEWLINE"""
        while self._current() and self._current().type == TokenType.NEWLINE:
            self._advance()

    def _expect(self, token_type: TokenType, value: str = None) -> Token:
        """期望下一个 Token 为指定类型（和值）"""
        tok = self._current()
        if tok is None:
            expected = value if value else token_type.value
            raise ParseError(f"意外的文件结束，期望 '{expected}'")
        if tok.type != token_type:
            raise ParseError(
                f"第 {tok.line} 行: 语法错误，期望 {token_type.value}，"
                f"但得到 {tok.type.value} ('{tok.value}')"
            )
        if value is not None and tok.value.upper() != value.upper():
            raise ParseError(
                f"第 {tok.line} 行: 语法错误，期望 '{value}'，"
                f"但得到 '{tok.value}'"
            )
        return self._advance()

    def _expect_keyword(self, keyword: str) -> Token:
        """期望下一个 Token 为指定关键字"""
        return self._expect(TokenType.KEYWORD, keyword)

    def _match_keyword(self, keyword: str) -> bool:
        """检查下一个非 NEWLINE Token 是否为指定关键字"""
        tok = self._peek()
        return tok is not None and tok.type == TokenType.KEYWORD and tok.value.upper() == keyword.upper()

    def _match_token_type(self, token_type: TokenType) -> bool:
        """检查下一个非 NEWLINE Token 是否为指定类型"""
        tok = self._peek()
        return tok is not None and tok.type == token_type

    # ------------------------------------------------------------------
    # 顶层解析
    # ------------------------------------------------------------------

    def parse(self) -> ASTNode:
        """解析整个程序"""
        children: List[ASTNode] = []
        self._skip_newlines()
        while self._current() is not None:
            stmt = self._parse_statement()
            if stmt is not None:
                children.append(stmt)
            self._skip_newlines()
        return ASTNode(type=ASTNodeType.PROGRAM, children=children)

    # ------------------------------------------------------------------
    # 语句解析
    # ------------------------------------------------------------------

    def _parse_statement(self) -> Optional[ASTNode]:
        """解析单条语句"""
        tok = self._peek()
        if tok is None:
            return None

        if tok.type == TokenType.KEYWORD:
            kw = tok.value
            # 键鼠命令
            if kw in ("KEYPRESS", "KEYDOWN", "KEYUP"):
                return self._parse_key_command()
            if kw in ("LEFTCLICK", "RIGHTCLICK", "MIDDLECLICK"):
                return self._parse_click_command()
            if kw == "MOVETO":
                return self._parse_moveto_command()
            if kw == "MOVER":
                return self._parse_mover_command()
            if kw in ("WHEELUP", "WHEELDOWN"):
                return self._parse_wheel_command()
            if kw == "MOUSEGETPOS":
                return self._parse_mousegetpos_command()
            # 屏幕命令
            if kw == "FINDCOLOR":
                return self._parse_findcolor_command()
            if kw == "FINDPIC":
                return self._parse_findpic_command()
            if kw == "GETCOLOR":
                return self._parse_getcolor_command()
            if kw == "SNAPSHOT":
                return self._parse_snapshot_command()
            # 延时
            if kw == "DELAY":
                return self._parse_delay_command()
            # 输出
            if kw == "TRACEPRINT":
                return self._parse_traceprint_command()
            # 变量声明
            if kw == "DIM":
                return self._parse_dim_command()
            if kw == "GLOBAL":
                return self._parse_global_command()
            # 条件
            if kw == "IF":
                return self._parse_if_statement()
            # 循环
            if kw == "FOR":
                return self._parse_for_statement()
            if kw == "WHILE":
                return self._parse_while_statement()
            if kw == "DO":
                return self._parse_do_loop_statement()
            # 子程序
            if kw == "SUB":
                return self._parse_sub_definition()
            if kw == "FUNCTION":
                return self._parse_function_definition()
            if kw == "CALL":
                return self._parse_call_statement()
            if kw == "RETURN":
                return self._parse_return_statement()

        # 赋值语句: identifier = expression
        if tok.type == TokenType.IDENTIFIER:
            return self._parse_assignment_or_call()

        # 注释行（已被词法器跳过，此处不会出现）
        # 未知 token，跳过
        self._advance()
        return None

    # ------------------------------------------------------------------
    # 键鼠命令
    # ------------------------------------------------------------------

    def _parse_key_command(self) -> ASTNode:
        """解析 KeyPress / KeyDown / KeyUp"""
        tok = self._advance()  # 关键字
        kw = tok.value
        node_type = {
            "KEYPRESS": ASTNodeType.KEY_PRESS,
            "KEYDOWN": ASTNodeType.KEY_DOWN,
            "KEYUP": ASTNodeType.KEY_UP,
        }[kw]
        args = self._parse_arg_list()
        return ASTNode(type=node_type, line=tok.line, attrs={"args": args})

    def _parse_click_command(self) -> ASTNode:
        """解析 LeftClick / RightClick / MiddleClick"""
        tok = self._advance()
        kw = tok.value
        node_type = {
            "LEFTCLICK": ASTNodeType.LEFT_CLICK,
            "RIGHTCLICK": ASTNodeType.RIGHT_CLICK,
            "MIDDLECLICK": ASTNodeType.MIDDLE_CLICK,
        }[kw]
        args = self._parse_arg_list()
        return ASTNode(type=node_type, line=tok.line, attrs={"args": args})

    def _parse_moveto_command(self) -> ASTNode:
        """解析 MoveTo x, y"""
        tok = self._advance()
        args = self._parse_arg_list()
        return ASTNode(type=ASTNodeType.MOVE_TO, line=tok.line, attrs={"args": args})

    def _parse_mover_command(self) -> ASTNode:
        """解析 MoveR dx, dy"""
        tok = self._advance()
        args = self._parse_arg_list()
        return ASTNode(type=ASTNodeType.MOVE_R, line=tok.line, attrs={"args": args})

    def _parse_wheel_command(self) -> ASTNode:
        """解析 WheelUp / WheelDown [amount]"""
        tok = self._advance()
        kw = tok.value
        node_type = ASTNodeType.WHEEL_UP if kw == "WHEELUP" else ASTNodeType.WHEEL_DOWN
        args = self._parse_arg_list()
        return ASTNode(type=node_type, line=tok.line, attrs={"args": args})

    def _parse_mousegetpos_command(self) -> ASTNode:
        """解析 MouseGetPos xVar, yVar"""
        tok = self._advance()
        args = self._parse_arg_list()
        return ASTNode(type=ASTNodeType.MOUSE_GET_POS, line=tok.line, attrs={"args": args})

    # ------------------------------------------------------------------
    # 屏幕命令
    # ------------------------------------------------------------------

    def _parse_findcolor_command(self) -> ASTNode:
        """解析 FindColor x1, y1, x2, y2, color, varX, varY[, similarity]"""
        tok = self._advance()
        args = self._parse_arg_list()
        return ASTNode(type=ASTNodeType.FIND_COLOR, line=tok.line, attrs={"args": args})

    def _parse_findpic_command(self) -> ASTNode:
        """解析 FindPic x1, y1, x2, y2, "pic_path", varX, varY[, similarity]"""
        tok = self._advance()
        args = self._parse_arg_list()
        return ASTNode(type=ASTNodeType.FIND_PIC, line=tok.line, attrs={"args": args})

    def _parse_getcolor_command(self) -> ASTNode:
        """解析 GetColor x, y, var"""
        tok = self._advance()
        args = self._parse_arg_list()
        return ASTNode(type=ASTNodeType.GET_COLOR, line=tok.line, attrs={"args": args})

    def _parse_snapshot_command(self) -> ASTNode:
        """解析 SnapShot [x1, y1, x2, y2, save_path]"""
        tok = self._advance()
        args = self._parse_arg_list()
        return ASTNode(type=ASTNodeType.SNAPSHOT, line=tok.line, attrs={"args": args})

    # ------------------------------------------------------------------
    # 延时 / 输出
    # ------------------------------------------------------------------

    def _parse_delay_command(self) -> ASTNode:
        """解析 Delay milliseconds"""
        tok = self._advance()
        args = self._parse_arg_list()
        return ASTNode(type=ASTNodeType.DELAY, line=tok.line, attrs={"args": args})

    def _parse_traceprint_command(self) -> ASTNode:
        """解析 TracePrint expr"""
        tok = self._advance()
        args = self._parse_arg_list()
        return ASTNode(type=ASTNodeType.TRACE_PRINT, line=tok.line, attrs={"args": args})

    # ------------------------------------------------------------------
    # 变量声明
    # ------------------------------------------------------------------

    def _parse_dim_command(self) -> ASTNode:
        """解析 Dim var1, var2, ..."""
        tok = self._advance()
        names: List[str] = []
        while True:
            self._skip_newlines()
            t = self._peek()
            if t is None or t.type != TokenType.IDENTIFIER:
                break
            names.append(self._advance().value)
            self._skip_newlines()
            if self._match_token_type(TokenType.COMMA):
                self._advance()
            else:
                break
        return ASTNode(type=ASTNodeType.DIM, line=tok.line, attrs={"names": names})

    def _parse_global_command(self) -> ASTNode:
        """解析 Global var1, var2, ..."""
        tok = self._advance()
        names: List[str] = []
        while True:
            self._skip_newlines()
            t = self._peek()
            if t is None or t.type != TokenType.IDENTIFIER:
                break
            names.append(self._advance().value)
            self._skip_newlines()
            if self._match_token_type(TokenType.COMMA):
                self._advance()
            else:
                break
        return ASTNode(type=ASTNodeType.GLOBAL_DECL, line=tok.line, attrs={"names": names})

    # ------------------------------------------------------------------
    # 赋值语句
    # ------------------------------------------------------------------

    def _parse_assignment_or_call(self) -> ASTNode:
        """解析赋值语句或函数调用"""
        name_tok = self._advance()
        name = name_tok.value
        self._skip_newlines()

        # 检查是否是赋值
        if self._match_token_type(TokenType.EQ):
            self._advance()  # 跳过 =
            expr = self._parse_expression()
            return ASTNode(
                type=ASTNodeType.ASSIGN,
                line=name_tok.line,
                attrs={"name": name},
                children=[expr],
            )

        # 否则当作无参调用（不常见但允许）
        return ASTNode(
            type=ASTNodeType.CALL,
            line=name_tok.line,
            attrs={"name": name, "args": []},
        )

    # ------------------------------------------------------------------
    # 条件语句
    # ------------------------------------------------------------------

    def _parse_if_statement(self) -> ASTNode:
        """解析 If...ElseIf...Else...EndIf"""
        tok = self._advance()  # IF
        condition = self._parse_expression()
        # 消费可选的 Then 关键字
        if self._match_keyword("THEN"):
            self._advance()
        self._skip_newlines()

        then_body: List[ASTNode] = []
        elseif_branches: List[Tuple[ASTNode, List[ASTNode]]] = []
        else_body: List[ASTNode] = []

        # 解析 Then 块
        while self._current() is not None:
            if self._match_keyword("ELSEIF"):
                break
            if self._match_keyword("ELSE"):
                break
            if self._match_keyword("ENDIF"):
                break
            stmt = self._parse_statement()
            if stmt is not None:
                then_body.append(stmt)
            self._skip_newlines()

        # ElseIf 分支
        while self._match_keyword("ELSEIF"):
            self._advance()  # ELSEIF
            ei_cond = self._parse_expression()
            self._skip_newlines()
            ei_body: List[ASTNode] = []
            while self._current() is not None:
                if self._match_keyword("ELSEIF"):
                    break
                if self._match_keyword("ELSE"):
                    break
                if self._match_keyword("ENDIF"):
                    break
                stmt = self._parse_statement()
                if stmt is not None:
                    ei_body.append(stmt)
                self._skip_newlines()
            elseif_branches.append((ei_cond, ei_body))

        # Else 分支
        if self._match_keyword("ELSE"):
            self._advance()  # ELSE
            self._skip_newlines()
            while self._current() is not None:
                if self._match_keyword("ENDIF"):
                    break
                stmt = self._parse_statement()
                if stmt is not None:
                    else_body.append(stmt)
                self._skip_newlines()

        # EndIf
        if self._match_keyword("ENDIF"):
            self._advance()

        node = ASTNode(
            type=ASTNodeType.IF,
            line=tok.line,
            children=[condition],
            attrs={
                "then_body": then_body,
                "elseif_branches": elseif_branches,
                "else_body": else_body,
            },
        )
        return node

    # ------------------------------------------------------------------
    # 循环语句
    # ------------------------------------------------------------------

    def _parse_for_statement(self) -> ASTNode:
        """解析 For var = start To end [Step step] ... Next"""
        tok = self._advance()  # FOR
        # 变量名
        var_tok = self._expect(TokenType.IDENTIFIER)
        var_name = var_tok.value
        self._expect(TokenType.EQ)
        start_expr = self._parse_expression()
        self._expect_keyword("TO")
        end_expr = self._parse_expression()

        step_expr: Optional[ASTNode] = None
        if self._match_keyword("STEP"):
            self._advance()
            step_expr = self._parse_expression()

        self._skip_newlines()

        body: List[ASTNode] = []
        while self._current() is not None:
            if self._match_keyword("NEXT"):
                break
            stmt = self._parse_statement()
            if stmt is not None:
                body.append(stmt)
            self._skip_newlines()

        if self._match_keyword("NEXT"):
            self._advance()

        children = [start_expr, end_expr]
        if step_expr:
            children.append(step_expr)

        return ASTNode(
            type=ASTNodeType.FOR,
            line=tok.line,
            children=children,
            attrs={"var": var_name, "body": body},
        )

    def _parse_while_statement(self) -> ASTNode:
        """解析 While condition ... Wend"""
        tok = self._advance()  # WHILE
        condition = self._parse_expression()
        self._skip_newlines()

        body: List[ASTNode] = []
        while self._current() is not None:
            if self._match_keyword("WEND"):
                break
            stmt = self._parse_statement()
            if stmt is not None:
                body.append(stmt)
            self._skip_newlines()

        if self._match_keyword("WEND"):
            self._advance()

        return ASTNode(
            type=ASTNodeType.WHILE,
            line=tok.line,
            children=[condition],
            attrs={"body": body},
        )

    def _parse_do_loop_statement(self) -> ASTNode:
        """解析 Do [While|Until condition] ... Loop [While|Until condition]"""
        tok = self._advance()  # DO
        self._skip_newlines()

        pre_condition: Optional[ASTNode] = None
        pre_type: Optional[str] = None  # "WHILE" or "UNTIL"

        if self._match_keyword("WHILE"):
            pre_type = "WHILE"
            self._advance()
            pre_condition = self._parse_expression()
        elif self._match_keyword("UNTIL"):
            pre_type = "UNTIL"
            self._advance()
            pre_condition = self._parse_expression()

        self._skip_newlines()

        body: List[ASTNode] = []
        while self._current() is not None:
            if self._match_keyword("LOOP"):
                break
            stmt = self._parse_statement()
            if stmt is not None:
                body.append(stmt)
            self._skip_newlines()

        if self._match_keyword("LOOP"):
            self._advance()

        post_condition: Optional[ASTNode] = None
        post_type: Optional[str] = None
        if self._match_keyword("WHILE"):
            post_type = "WHILE"
            self._advance()
            post_condition = self._parse_expression()
        elif self._match_keyword("UNTIL"):
            post_type = "UNTIL"
            self._advance()
            post_condition = self._parse_expression()

        return ASTNode(
            type=ASTNodeType.DO_LOOP,
            line=tok.line,
            children=[pre_condition] if pre_condition else [],
            attrs={
                "body": body,
                "pre_type": pre_type,
                "post_type": post_type,
                "post_condition": post_condition,
            },
        )

    # ------------------------------------------------------------------
    # 子程序 / 函数定义
    # ------------------------------------------------------------------

    def _parse_sub_definition(self) -> ASTNode:
        """解析 Sub name ... EndSub"""
        tok = self._advance()  # SUB
        name_tok = self._expect(TokenType.IDENTIFIER)
        params: List[str] = []
        if self._match_token_type(TokenType.LPAREN):
            self._advance()
            while not self._match_token_type(TokenType.RPAREN):
                self._skip_newlines()
                if self._match_token_type(TokenType.RPAREN):
                    break
                p_tok = self._expect(TokenType.IDENTIFIER)
                params.append(p_tok.value)
                self._skip_newlines()
                if self._match_token_type(TokenType.COMMA):
                    self._advance()
            self._expect(TokenType.RPAREN)

        self._skip_newlines()
        body: List[ASTNode] = []
        while self._current() is not None:
            if self._match_keyword("ENDSUB"):
                break
            stmt = self._parse_statement()
            if stmt is not None:
                body.append(stmt)
            self._skip_newlines()

        if self._match_keyword("ENDSUB"):
            self._advance()

        return ASTNode(
            type=ASTNodeType.SUB,
            line=tok.line,
            attrs={"name": name_tok.value, "params": params, "body": body},
        )

    def _parse_function_definition(self) -> ASTNode:
        """解析 Function name(params) ... EndFunction"""
        tok = self._advance()  # FUNCTION
        name_tok = self._expect(TokenType.IDENTIFIER)
        params: List[str] = []
        if self._match_token_type(TokenType.LPAREN):
            self._advance()
            while not self._match_token_type(TokenType.RPAREN):
                self._skip_newlines()
                if self._match_token_type(TokenType.RPAREN):
                    break
                p_tok = self._expect(TokenType.IDENTIFIER)
                params.append(p_tok.value)
                self._skip_newlines()
                if self._match_token_type(TokenType.COMMA):
                    self._advance()
            self._expect(TokenType.RPAREN)

        self._skip_newlines()
        body: List[ASTNode] = []
        while self._current() is not None:
            if self._match_keyword("ENDFUNCTION"):
                break
            stmt = self._parse_statement()
            if stmt is not None:
                body.append(stmt)
            self._skip_newlines()

        if self._match_keyword("ENDFUNCTION"):
            self._advance()

        return ASTNode(
            type=ASTNodeType.FUNCTION,
            line=tok.line,
            attrs={"name": name_tok.value, "params": params, "body": body},
        )

    def _parse_call_statement(self) -> ASTNode:
        """解析 Call name(args)"""
        tok = self._advance()  # CALL
        name_tok = self._expect(TokenType.IDENTIFIER)
        args: List[ASTNode] = []
        if self._match_token_type(TokenType.LPAREN):
            self._advance()
            while not self._match_token_type(TokenType.RPAREN):
                self._skip_newlines()
                if self._match_token_type(TokenType.RPAREN):
                    break
                args.append(self._parse_expression())
                self._skip_newlines()
                if self._match_token_type(TokenType.COMMA):
                    self._advance()
            self._expect(TokenType.RPAREN)
        return ASTNode(
            type=ASTNodeType.CALL,
            line=tok.line,
            attrs={"name": name_tok.value, "args": args},
        )

    def _parse_return_statement(self) -> ASTNode:
        """解析 Return [expr]"""
        tok = self._advance()
        expr: Optional[ASTNode] = None
        # 如果下一个不是 NEWLINE 或 EOF，尝试解析表达式
        if self._peek() and self._peek().type not in (TokenType.NEWLINE,):
            expr = self._parse_expression()
        return ASTNode(
            type=ASTNodeType.RETURN,
            line=tok.line,
            children=[expr] if expr else [],
        )

    # ------------------------------------------------------------------
    # 参数列表解析（命令参数，逗号分隔的表达式或标识符）
    # ------------------------------------------------------------------

    def _parse_arg_list(self) -> List[ASTNode]:
        """解析命令参数列表（逗号分隔）"""
        args: List[ASTNode] = []
        self._skip_newlines()
        while True:
            tok = self._peek()
            if tok is None:
                break
            if tok.type == TokenType.NEWLINE:
                break
            if tok.type == TokenType.KEYWORD:
                # 遇到关键字，说明参数列表结束
                # 但某些关键字可能是参数的一部分（如 True/False/Not/And/Or）
                if tok.value in ("TRUE", "FALSE", "NOT", "AND", "OR"):
                    pass  # 允许继续
                else:
                    break
            args.append(self._parse_expression())
            self._skip_newlines()
            if self._match_token_type(TokenType.COMMA):
                self._advance()
                self._skip_newlines()
            else:
                break
        return args

    # ------------------------------------------------------------------
    # 表达式解析（递归下降，优先级从低到高）
    # ------------------------------------------------------------------

    def _parse_expression(self) -> ASTNode:
        """解析表达式（最低优先级：Or）"""
        return self._parse_or()

    def _parse_or(self) -> ASTNode:
        left = self._parse_and()
        while self._match_keyword("OR"):
            tok = self._advance()
            right = self._parse_and()
            left = ASTNode(
                type=ASTNodeType.BINARY_EXPR,
                line=tok.line,
                attrs={"op": "or"},
                children=[left, right],
            )
        return left

    def _parse_and(self) -> ASTNode:
        left = self._parse_not()
        while self._match_keyword("AND"):
            tok = self._advance()
            right = self._parse_not()
            left = ASTNode(
                type=ASTNodeType.BINARY_EXPR,
                line=tok.line,
                attrs={"op": "and"},
                children=[left, right],
            )
        return left

    def _parse_not(self) -> ASTNode:
        if self._match_keyword("NOT"):
            tok = self._advance()
            operand = self._parse_not()
            return ASTNode(
                type=ASTNodeType.UNARY_EXPR,
                line=tok.line,
                attrs={"op": "not"},
                children=[operand],
            )
        return self._parse_comparison()

    def _parse_comparison(self) -> ASTNode:
        left = self._parse_additive()
        while True:
            tok = self._peek()
            if tok is None:
                break
            if tok.type in (
                TokenType.EQ, TokenType.NEQ,
                TokenType.LT, TokenType.GT,
                TokenType.LTE, TokenType.GTE,
            ):
                self._advance()
                right = self._parse_additive()
                left = ASTNode(
                    type=ASTNodeType.BINARY_EXPR,
                    line=tok.line,
                    attrs={"op": tok.value},
                    children=[left, right],
                )
            else:
                break
        return left

    def _parse_additive(self) -> ASTNode:
        left = self._parse_multiplicative()
        while True:
            tok = self._peek()
            if tok is None:
                break
            if tok.type in (TokenType.PLUS, TokenType.MINUS):
                self._advance()
                right = self._parse_multiplicative()
                left = ASTNode(
                    type=ASTNodeType.BINARY_EXPR,
                    line=tok.line,
                    attrs={"op": tok.value},
                    children=[left, right],
                )
            else:
                break
        return left

    def _parse_multiplicative(self) -> ASTNode:
        left = self._parse_unary()
        while True:
            tok = self._peek()
            if tok is None:
                break
            if tok.type in (TokenType.STAR, TokenType.SLASH):
                self._advance()
                right = self._parse_unary()
                left = ASTNode(
                    type=ASTNodeType.BINARY_EXPR,
                    line=tok.line,
                    attrs={"op": tok.value},
                    children=[left, right],
                )
            else:
                break
        return left

    def _parse_unary(self) -> ASTNode:
        tok = self._peek()
        if tok and tok.type == TokenType.MINUS:
            self._advance()
            operand = self._parse_unary()
            return ASTNode(
                type=ASTNodeType.UNARY_EXPR,
                line=tok.line,
                attrs={"op": "-"},
                children=[operand],
            )
        return self._parse_primary()

    def _parse_primary(self) -> ASTNode:
        tok = self._peek()
        if tok is None:
            raise ParseError("意外的文件结束，期望表达式")

        # 数字
        if tok.type == TokenType.NUMBER:
            self._advance()
            return ASTNode(
                type=ASTNodeType.NUMBER_LITERAL,
                line=tok.line,
                attrs={"value": float(tok.value) if "." in tok.value else int(tok.value)},
            )

        # 字符串
        if tok.type == TokenType.STRING:
            self._advance()
            return ASTNode(
                type=ASTNodeType.STRING_LITERAL,
                line=tok.line,
                attrs={"value": tok.value},
            )

        # 布尔值
        if tok.type == TokenType.KEYWORD and tok.value in ("TRUE", "FALSE"):
            self._advance()
            return ASTNode(
                type=ASTNodeType.BOOL_LITERAL,
                line=tok.line,
                attrs={"value": tok.value == "TRUE"},
            )

        # 括号表达式
        if tok.type == TokenType.LPAREN:
            self._advance()
            expr = self._parse_expression()
            self._expect(TokenType.RPAREN)
            return expr

        # 标识符 / 变量
        if tok.type == TokenType.IDENTIFIER:
            self._advance()
            # 函数调用: name(args)
            if self._match_token_type(TokenType.LPAREN):
                self._advance()
                args: List[ASTNode] = []
                while not self._match_token_type(TokenType.RPAREN):
                    self._skip_newlines()
                    if self._match_token_type(TokenType.RPAREN):
                        break
                    args.append(self._parse_expression())
                    self._skip_newlines()
                    if self._match_token_type(TokenType.COMMA):
                        self._advance()
                self._expect(TokenType.RPAREN)
                return ASTNode(
                    type=ASTNodeType.CALL,
                    line=tok.line,
                    attrs={"name": tok.value, "args": args},
                )
            return ASTNode(
                type=ASTNodeType.VARIABLE,
                line=tok.line,
                attrs={"name": tok.value},
            )

        raise ParseError(
            f"第 {tok.line} 行: 语法错误，无法解析表达式 '{tok.value}'"
        )


# ===========================================================================
# 执行器
# ===========================================================================

class RuntimeError_(Exception):
    """运行时错误"""
    pass


class ReturnSignal(Exception):
    """用于从子程序/函数中返回的信号"""
    def __init__(self, value: Any = None):
        self.value = value


class StopSignal(Exception):
    """用于中断脚本执行的信号"""
    pass


class Environment:
    """变量环境：支持全局变量和局部变量"""

    def __init__(self, parent: Optional["Environment"] = None):
        self.parent = parent
        self.vars: Dict[str, Any] = {}

    def get(self, name: str) -> Any:
        name_lower = name.lower()
        if name_lower in self.vars:
            return self.vars[name_lower]
        if self.parent is not None:
            return self.parent.get(name)
        return 0  # 未定义变量默认返回 0

    def set(self, name: str, value: Any):
        name_lower = name.lower()
        # 如果变量在当前作用域已声明，直接设置
        if name_lower in self.vars:
            self.vars[name_lower] = value
            return
        # 如果变量在父作用域已声明，在父作用域设置
        if self.parent is not None and self.parent.has(name):
            self.parent.set(name, value)
            return
        # 否则在当前作用域创建
        self.vars[name_lower] = value

    def declare(self, name: str, value: Any = 0):
        """声明变量（仅在当前作用域）"""
        self.vars[name.lower()] = value

    def has(self, name: str) -> bool:
        name_lower = name.lower()
        if name_lower in self.vars:
            return True
        if self.parent is not None:
            return self.parent.has(name)
        return False


class Executor:
    """AST 执行器"""

    def __init__(
        self,
        on_trace_print: Optional[Callable[[str], None]] = None,
        image_finder=None,
    ):
        self.global_env = Environment()
        self.current_env = self.global_env
        self.subroutines: Dict[str, ASTNode] = {}
        self.functions: Dict[str, ASTNode] = {}
        self.on_trace_print = on_trace_print
        self.image_finder = image_finder
        self._stop_requested = False

    def request_stop(self):
        """请求停止执行"""
        self._stop_requested = True

    def _check_stop(self):
        """检查是否需要停止"""
        if self._stop_requested:
            raise StopSignal()

    def execute(self, node: ASTNode):
        """执行 AST 节点"""
        self._check_stop()
        method = getattr(self, f"_exec_{node.type.value.lower()}", None)
        if method is None:
            raise RuntimeError_(f"第 {node.line} 行: 未知的语句类型 '{node.type.value}'")
        return method(node)

    # ------------------------------------------------------------------
    # 程序
    # ------------------------------------------------------------------

    def _exec_program(self, node: ASTNode):
        """执行程序（先收集子程序/函数定义，再执行主体）"""
        # 第一遍：收集子程序和函数定义
        for child in node.children:
            if child.type == ASTNodeType.SUB:
                self.subroutines[child.attrs["name"].lower()] = child
            elif child.type == ASTNodeType.FUNCTION:
                self.functions[child.attrs["name"].lower()] = child

        # 第二遍：执行非定义语句
        for child in node.children:
            if child.type in (ASTNodeType.SUB, ASTNodeType.FUNCTION):
                continue
            self.execute(child)

    # ------------------------------------------------------------------
    # 键鼠命令
    # ------------------------------------------------------------------

    def _exec_key_press(self, node: ASTNode):
        args = [self._eval_expr(a) for a in node.attrs["args"]]
        key = str(args[0]) if args else ""
        count = int(args[1]) if len(args) > 1 else 1
        if not PYAUTOGUI_AVAILABLE:
            return
        for _ in range(count):
            pyautogui.press(key)

    def _exec_key_down(self, node: ASTNode):
        args = [self._eval_expr(a) for a in node.attrs["args"]]
        key = str(args[0]) if args else ""
        if PYAUTOGUI_AVAILABLE:
            pyautogui.keyDown(key)

    def _exec_key_up(self, node: ASTNode):
        args = [self._eval_expr(a) for a in node.attrs["args"]]
        key = str(args[0]) if args else ""
        if PYAUTOGUI_AVAILABLE:
            pyautogui.keyUp(key)

    def _exec_left_click(self, node: ASTNode):
        args = [self._eval_expr(a) for a in node.attrs["args"]]
        if args:
            x, y = int(args[0]), int(args[1])
            clicks = int(args[2]) if len(args) > 2 else 1
            if PYAUTOGUI_AVAILABLE:
                pyautogui.click(x, y, clicks=clicks, button="left")
        else:
            if PYAUTOGUI_AVAILABLE:
                pyautogui.click(button="left")

    def _exec_right_click(self, node: ASTNode):
        args = [self._eval_expr(a) for a in node.attrs["args"]]
        if args:
            x, y = int(args[0]), int(args[1])
            clicks = int(args[2]) if len(args) > 2 else 1
            if PYAUTOGUI_AVAILABLE:
                pyautogui.click(x, y, clicks=clicks, button="right")
        else:
            if PYAUTOGUI_AVAILABLE:
                pyautogui.click(button="right")

    def _exec_middle_click(self, node: ASTNode):
        args = [self._eval_expr(a) for a in node.attrs["args"]]
        if args:
            x, y = int(args[0]), int(args[1])
            if PYAUTOGUI_AVAILABLE:
                pyautogui.click(x, y, button="middle")
        else:
            if PYAUTOGUI_AVAILABLE:
                pyautogui.click(button="middle")

    def _exec_move_to(self, node: ASTNode):
        args = [self._eval_expr(a) for a in node.attrs["args"]]
        x, y = int(args[0]), int(args[1])
        if PYAUTOGUI_AVAILABLE:
            pyautogui.moveTo(x, y)

    def _exec_move_r(self, node: ASTNode):
        args = [self._eval_expr(a) for a in node.attrs["args"]]
        dx, dy = int(args[0]), int(args[1])
        if PYAUTOGUI_AVAILABLE:
            pyautogui.moveRel(dx, dy)

    def _exec_wheel_up(self, node: ASTNode):
        args = [self._eval_expr(a) for a in node.attrs["args"]]
        amount = int(args[0]) if args else 3
        if PYAUTOGUI_AVAILABLE:
            pyautogui.scroll(amount)

    def _exec_wheel_down(self, node: ASTNode):
        args = [self._eval_expr(a) for a in node.attrs["args"]]
        amount = int(args[0]) if args else 3
        if PYAUTOGUI_AVAILABLE:
            pyautogui.scroll(-amount)

    def _exec_mouse_get_pos(self, node: ASTNode):
        args_nodes = node.attrs["args"]
        if PYAUTOGUI_AVAILABLE:
            x, y = pyautogui.position()
        else:
            x, y = 0, 0
        if len(args_nodes) >= 1:
            var_name = self._eval_expr(args_nodes[0])
            if isinstance(var_name, str):
                self.current_env.set(var_name, x)
        if len(args_nodes) >= 2:
            var_name = self._eval_expr(args_nodes[1])
            if isinstance(var_name, str):
                self.current_env.set(var_name, y)

    # ------------------------------------------------------------------
    # 屏幕命令
    # ------------------------------------------------------------------

    def _exec_find_color(self, node: ASTNode):
        """FindColor x1, y1, x2, y2, color, varX, varY[, similarity]"""
        args = [self._eval_expr(a) for a in node.attrs["args"]]
        if len(args) < 7:
            raise RuntimeError_(f"第 {node.line} 行: FindColor 参数不足，至少需要 7 个参数")
        x1, y1, x2, y2 = int(args[0]), int(args[1]), int(args[2]), int(args[3])
        color_str = str(args[4])
        var_x_name = str(args[5])
        var_y_name = str(args[6])
        similarity = float(args[7]) if len(args) > 7 else 0.9

        # 解析颜色字符串 (如 "FFFFFF" 或 "FF0000")
        try:
            color_str = color_str.lstrip("#")
            if len(color_str) == 6:
                r = int(color_str[0:2], 16)
                g = int(color_str[2:4], 16)
                b = int(color_str[4:6], 16)
                target_color = (r, g, b)
            else:
                target_color = (0, 0, 0)
        except (ValueError, IndexError):
            target_color = (0, 0, 0)

        if not PIL_AVAILABLE:
            self.current_env.set(var_x_name, -1)
            self.current_env.set(var_y_name, -1)
            return

        try:
            screenshot = ImageGrab.grab(bbox=(x1, y1, x2, y2))
            pixels = screenshot.load()
            width, height = screenshot.size
            found = False
            for py in range(height):
                for px in range(width):
                    pixel = pixels[px, py]
                    if isinstance(pixel, int):
                        continue
                    pr, pg, pb = pixel[:3]
                    # 简单的相似度比较
                    if (abs(pr - target_color[0]) <= int((1 - similarity) * 255) and
                            abs(pg - target_color[1]) <= int((1 - similarity) * 255) and
                            abs(pb - target_color[2]) <= int((1 - similarity) * 255)):
                        self.current_env.set(var_x_name, x1 + px)
                        self.current_env.set(var_y_name, y1 + py)
                        found = True
                        break
                if found:
                    break
            if not found:
                self.current_env.set(var_x_name, -1)
                self.current_env.set(var_y_name, -1)
        except Exception as e:
            raise RuntimeError_(f"第 {node.line} 行: FindColor 执行失败: {e}")

    def _exec_find_pic(self, node: ASTNode):
        """FindPic x1, y1, x2, y2, "pic_path", varX, varY[, similarity]"""
        args = [self._eval_expr(a) for a in node.attrs["args"]]
        if len(args) < 7:
            raise RuntimeError_(f"第 {node.line} 行: FindPic 参数不足，至少需要 7 个参数")
        pic_path = str(args[4])
        var_x_name = str(args[5])
        var_y_name = str(args[6])
        similarity = float(args[7]) if len(args) > 7 else 0.8

        if self.image_finder and hasattr(self.image_finder, "find_image"):
            result = self.image_finder.find_image(pic_path, confidence=similarity)
            if result.found:
                self.current_env.set(var_x_name, result.x)
                self.current_env.set(var_y_name, result.y)
            else:
                self.current_env.set(var_x_name, -1)
                self.current_env.set(var_y_name, -1)
        elif PYAUTOGUI_AVAILABLE:
            try:
                location = pyautogui.locateOnScreen(
                    pic_path, confidence=similarity, grayscale=True
                )
                if location:
                    center = pyautogui.center(location)
                    self.current_env.set(var_x_name, center.x)
                    self.current_env.set(var_y_name, center.y)
                else:
                    self.current_env.set(var_x_name, -1)
                    self.current_env.set(var_y_name, -1)
            except Exception:
                self.current_env.set(var_x_name, -1)
                self.current_env.set(var_y_name, -1)
        else:
            self.current_env.set(var_x_name, -1)
            self.current_env.set(var_y_name, -1)

    def _exec_get_color(self, node: ASTNode):
        """GetColor x, y, var"""
        args = [self._eval_expr(a) for a in node.attrs["args"]]
        if len(args) < 3:
            raise RuntimeError_(f"第 {node.line} 行: GetColor 参数不足")
        x, y = int(args[0]), int(args[1])
        var_name = str(args[2])

        if PYAUTOGUI_AVAILABLE:
            try:
                r, g, b = pyautogui.pixel(x, y)
                color_val = f"{r:02X}{g:02X}{b:02X}"
            except Exception:
                color_val = "000000"
        else:
            color_val = "000000"
        self.current_env.set(var_name, color_val)

    def _exec_snapshot(self, node: ASTNode):
        """SnapShot [x1, y1, x2, y2, save_path]"""
        args = [self._eval_expr(a) for a in node.attrs["args"]]
        region = None
        save_path = None
        if len(args) >= 4:
            region = (int(args[0]), int(args[1]), int(args[2]), int(args[3]))
        if len(args) >= 5:
            save_path = str(args[4])

        if PIL_AVAILABLE:
            try:
                img = ImageGrab.grab(bbox=region)
                if save_path:
                    img.save(save_path)
            except Exception as e:
                raise RuntimeError_(f"第 {node.line} 行: SnapShot 执行失败: {e}")

    # ------------------------------------------------------------------
    # 延时 / 输出
    # ------------------------------------------------------------------

    def _exec_delay(self, node: ASTNode):
        args = [self._eval_expr(a) for a in node.attrs["args"]]
        ms = int(args[0]) if args else 0
        # 在延时期间也检查停止信号
        step = min(ms, 50)
        elapsed = 0
        while elapsed < ms:
            self._check_stop()
            time.sleep(step / 1000.0)
            elapsed += step

    def _exec_trace_print(self, node: ASTNode):
        args = [self._eval_expr(a) for a in node.attrs["args"]]
        msg = ", ".join(str(a) for a in args)
        if self.on_trace_print:
            self.on_trace_print(msg)
        else:
            print(f"[TracePrint] {msg}")

    # ------------------------------------------------------------------
    # 变量声明
    # ------------------------------------------------------------------

    def _exec_dim(self, node: ASTNode):
        for name in node.attrs["names"]:
            self.current_env.declare(name, 0)

    def _exec_global_decl(self, node: ASTNode):
        for name in node.attrs["names"]:
            self.global_env.declare(name, 0)

    def _exec_assign(self, node: ASTNode):
        name = node.attrs["name"]
        value = self._eval_expr(node.children[0])
        self.current_env.set(name, value)

    # ------------------------------------------------------------------
    # 条件语句
    # ------------------------------------------------------------------

    def _exec_if(self, node: ASTNode):
        condition = self._eval_expr(node.children[0])
        if self._is_truthy(condition):
            self._exec_block(node.attrs["then_body"])
            return

        for ei_cond, ei_body in node.attrs["elseif_branches"]:
            if self._is_truthy(self._eval_expr(ei_cond)):
                self._exec_block(ei_body)
                return

        if node.attrs["else_body"]:
            self._exec_block(node.attrs["else_body"])

    # ------------------------------------------------------------------
    # 循环语句
    # ------------------------------------------------------------------

    def _exec_for(self, node: ASTNode):
        var_name = node.attrs["var"]
        start_val = self._eval_expr(node.children[0])
        end_val = self._eval_expr(node.children[1])
        step_val = self._eval_expr(node.children[2]) if len(node.children) > 2 else 1

        start_val = int(start_val)
        end_val = int(end_val)
        step_val = int(step_val)

        if step_val > 0:
            i = start_val
            while i <= end_val:
                self._check_stop()
                self.current_env.set(var_name, i)
                try:
                    self._exec_block(node.attrs["body"])
                except ReturnSignal:
                    raise
                i += step_val
        elif step_val < 0:
            i = start_val
            while i >= end_val:
                self._check_stop()
                self.current_env.set(var_name, i)
                try:
                    self._exec_block(node.attrs["body"])
                except ReturnSignal:
                    raise
                i += step_val

    def _exec_while(self, node: ASTNode):
        while self._is_truthy(self._eval_expr(node.children[0])):
            self._check_stop()
            try:
                self._exec_block(node.attrs["body"])
            except ReturnSignal:
                raise

    def _exec_do_loop(self, node: ASTNode):
        pre_type = node.attrs["pre_type"]
        post_type = node.attrs["post_type"]
        post_condition = node.attrs["post_condition"]

        if pre_type == "WHILE":
            while self._is_truthy(self._eval_expr(node.children[0])):
                self._check_stop()
                try:
                    self._exec_block(node.attrs["body"])
                except ReturnSignal:
                    raise
        elif pre_type == "UNTIL":
            while not self._is_truthy(self._eval_expr(node.children[0])):
                self._check_stop()
                try:
                    self._exec_block(node.attrs["body"])
                except ReturnSignal:
                    raise
        else:
            # Do ... Loop (无前置条件)
            while True:
                self._check_stop()
                try:
                    self._exec_block(node.attrs["body"])
                except ReturnSignal:
                    raise
                # 后置条件
                if post_type == "WHILE" and post_condition:
                    if not self._is_truthy(self._eval_expr(post_condition)):
                        break
                elif post_type == "UNTIL" and post_condition:
                    if self._is_truthy(self._eval_expr(post_condition)):
                        break
                else:
                    break  # Do...Loop 无条件会无限循环，此处安全退出

    # ------------------------------------------------------------------
    # 子程序 / 函数
    # ------------------------------------------------------------------

    def _exec_sub(self, node: ASTNode):
        """子程序定义 —— 在 _exec_program 中已收集，此处不应被调用"""
        pass

    def _exec_function(self, node: ASTNode):
        """函数定义 —— 在 _exec_program 中已收集，此处不应被调用"""
        pass

    def _exec_call(self, node: ASTNode):
        """执行子程序调用"""
        name = node.attrs["name"].lower()
        args = [self._eval_expr(a) for a in node.attrs.get("args", [])]

        # 先查子程序
        if name in self.subroutines:
            sub_node = self.subroutines[name]
            params = sub_node.attrs["params"]
            # 创建新的局部环境
            local_env = Environment(parent=self.global_env)
            for i, param in enumerate(params):
                val = args[i] if i < len(args) else 0
                local_env.declare(param, val)
            old_env = self.current_env
            self.current_env = local_env
            try:
                self._exec_block(sub_node.attrs["body"])
            finally:
                self.current_env = old_env
            return

        # 再查函数
        if name in self.functions:
            func_node = self.functions[name]
            params = func_node.attrs["params"]
            local_env = Environment(parent=self.global_env)
            for i, param in enumerate(params):
                val = args[i] if i < len(args) else 0
                local_env.declare(param, val)
            old_env = self.current_env
            self.current_env = local_env
            try:
                self._exec_block(func_node.attrs["body"])
            except ReturnSignal as ret:
                return ret.value
            finally:
                self.current_env = old_env
            return 0

        # 内置函数
        builtin_result = self._call_builtin(name, args, node.line)
        if builtin_result is not None:
            return builtin_result

        # 未找到子程序/函数
        raise RuntimeError_(f"第 {node.line} 行: 未定义的子程序或函数 '{name}'")

    def _call_builtin(self, name: str, args: list, line: int) -> Optional[Any]:
        """调用内置函数，返回结果或 None（表示不是内置函数）"""
        try:
            if name == "cstr":
                return str(args[0]) if args else ""
            if name == "cint" or name == "clng":
                return int(float(args[0])) if args else 0
            if name == "cdbl" or name == "csng":
                return float(args[0]) if args else 0.0
            if name == "abs":
                return abs(self._numeric(args[0])) if args else 0
            if name == "int":
                return int(self._numeric(args[0])) if args else 0
            if name == "rnd" or name == "random":
                import random
                max_val = int(args[0]) if args else 1
                return random.randint(0, max(1, max_val))
            if name == "len":
                return len(str(args[0])) if args else 0
            if name == "left":
                s = str(args[0]) if args else ""
                n = int(args[1]) if len(args) > 1 else 1
                return s[:n]
            if name == "right":
                s = str(args[0]) if args else ""
                n = int(args[1]) if len(args) > 1 else 1
                return s[-n:] if n > 0 else ""
            if name == "mid":
                s = str(args[0]) if args else ""
                start = int(args[1]) - 1 if len(args) > 1 else 0  # 1-based
                length = int(args[2]) if len(args) > 2 else len(s)
                return s[start:start + length]
            if name == "lcase" or name == "lower":
                return str(args[0]).lower() if args else ""
            if name == "ucase" or name == "upper":
                return str(args[0]).upper() if args else ""
            if name == "trim":
                return str(args[0]).strip() if args else ""
            if name == "instr":
                haystack = str(args[0]) if args else ""
                needle = str(args[1]) if len(args) > 1 else ""
                start = int(args[2]) - 1 if len(args) > 2 else 0  # 1-based
                idx = haystack.find(needle, start)
                return idx + 1 if idx >= 0 else 0  # 返回 1-based 索引，0 表示未找到
            if name == "chr":
                return chr(int(args[0])) if args else ""
            if name == "asc":
                s = str(args[0]) if args else ""
                return ord(s[0]) if s else 0
            if name == "hex":
                return hex(int(args[0]))[2:].upper() if args else "0"
            if name == "sqrt":
                import math
                return math.sqrt(self._numeric(args[0])) if args else 0
            if name == "max":
                if len(args) >= 2:
                    return max(self._numeric(args[0]), self._numeric(args[1]))
                return 0
            if name == "min":
                if len(args) >= 2:
                    return min(self._numeric(args[0]), self._numeric(args[1]))
                return 0
        except (ValueError, IndexError, TypeError):
            pass
        return None  # 不是内置函数或执行失败

    def _exec_return(self, node: ASTNode):
        value = None
        if node.children:
            value = self._eval_expr(node.children[0])
        raise ReturnSignal(value)

    # ------------------------------------------------------------------
    # 表达式求值
    # ------------------------------------------------------------------

    def _eval_expr(self, node: ASTNode) -> Any:
        t = node.type
        if t == ASTNodeType.NUMBER_LITERAL:
            return node.attrs["value"]
        if t == ASTNodeType.STRING_LITERAL:
            return node.attrs["value"]
        if t == ASTNodeType.BOOL_LITERAL:
            return node.attrs["value"]
        if t == ASTNodeType.VARIABLE:
            return self.current_env.get(node.attrs["name"])
        if t == ASTNodeType.BINARY_EXPR:
            return self._eval_binary(node)
        if t == ASTNodeType.UNARY_EXPR:
            return self._eval_unary(node)
        if t == ASTNodeType.CALL:
            return self._exec_call(node)
        raise RuntimeError_(f"第 {node.line} 行: 无法求值的表达式类型 '{t.value}'")

    def _eval_binary(self, node: ASTNode) -> Any:
        op = node.attrs["op"]
        left = self._eval_expr(node.children[0])
        right = self._eval_expr(node.children[1])

        if op == "+":
            # 字符串拼接 或 数值加法
            if isinstance(left, str) or isinstance(right, str):
                return str(left) + str(right)
            return self._numeric(left) + self._numeric(right)
        if op == "-":
            return self._numeric(left) - self._numeric(right)
        if op == "*":
            return self._numeric(left) * self._numeric(right)
        if op == "/":
            r = self._numeric(right)
            if r == 0:
                raise RuntimeError_(f"第 {node.line} 行: 除零错误")
            return self._numeric(left) / r
        if op == "=":
            return left == right
        if op == "<>":
            return left != right
        if op == "<":
            return self._numeric(left) < self._numeric(right)
        if op == ">":
            return self._numeric(left) > self._numeric(right)
        if op == "<=":
            return self._numeric(left) <= self._numeric(right)
        if op == ">=":
            return self._numeric(left) >= self._numeric(right)
        if op.lower() == "and":
            return self._is_truthy(left) and self._is_truthy(right)
        if op.lower() == "or":
            return self._is_truthy(left) or self._is_truthy(right)
        raise RuntimeError_(f"第 {node.line} 行: 未知的运算符 '{op}'")

    def _eval_unary(self, node: ASTNode) -> Any:
        op = node.attrs["op"]
        val = self._eval_expr(node.children[0])
        if op == "-":
            return -self._numeric(val)
        if op.lower() == "not":
            return not self._is_truthy(val)
        raise RuntimeError_(f"第 {node.line} 行: 未知的一元运算符 '{op}'")

    # ------------------------------------------------------------------
    # 辅助方法
    # ------------------------------------------------------------------

    def _exec_block(self, statements: List[ASTNode]):
        """执行语句块"""
        for stmt in statements:
            self.execute(stmt)

    @staticmethod
    def _is_truthy(value: Any) -> bool:
        if isinstance(value, bool):
            return value
        if isinstance(value, (int, float)):
            return value != 0
        if isinstance(value, str):
            return len(value) > 0
        return bool(value)

    @staticmethod
    def _numeric(value: Any) -> float:
        if isinstance(value, (int, float)):
            return float(value)
        if isinstance(value, str):
            try:
                return float(value)
            except ValueError:
                return 0.0
        return 0.0


# ===========================================================================
# ScriptInterpreter —— 主解释器类
# ===========================================================================

class ScriptInterpreter:
    """
    脚本命令解释器（对标按键精灵脚本命令体系）。

    用法::

        interp = ScriptInterpreter()
        interp.on_trace_print = lambda msg: print(msg)

        # 从脚本字符串执行
        interp.execute_script('KeyPress "a"\\nDelay 1000')

        # 从 Action 列表生成脚本
        code = interp.actions_to_script(action_list)
    """

    def __init__(
        self,
        on_trace_print: Optional[Callable[[str], None]] = None,
        image_finder=None,
    ):
        """
        Args:
            on_trace_print: TracePrint 命令的回调函数
            image_finder: 可选的 ImageFinder 实例，用于找图找色
        """
        self.on_trace_print = on_trace_print
        self._image_finder = image_finder
        self._executor: Optional[Executor] = None
        self._thread: Optional[threading.Thread] = None
        self._running = False
        self._ast: Optional[ASTNode] = None
        self._source: str = ""
        self._error: Optional[str] = None

    # ------------------------------------------------------------------
    # 公共接口
    # ------------------------------------------------------------------

    def parse(self, source: str) -> ASTNode:
        """
        解析脚本文本为 AST（不执行）。

        Args:
            source: 脚本文本字符串

        Returns:
            ASTNode: 抽象语法树根节点

        Raises:
            LexerError: 词法错误
            ParseError: 语法错误
        """
        lexer = Lexer(source)
        tokens = lexer.tokenize()
        parser = Parser(tokens)
        ast = parser.parse()
        self._ast = ast
        self._source = source
        return ast

    def execute_script(self, source: str) -> bool:
        """
        解析并执行脚本文本。

        Args:
            source: 脚本文本字符串

        Returns:
            bool: 是否执行成功（未被 stop 中断）
        """
        self._error = None
        try:
            ast = self.parse(source)
        except (LexerError, ParseError) as e:
            self._error = str(e)
            return False

        return self._run_ast(ast)

    def execute_ast(self, ast: ASTNode) -> bool:
        """
        执行已解析的 AST。

        Args:
            ast: ASTNode 根节点

        Returns:
            bool: 是否执行成功
        """
        self._error = None
        return self._run_ast(ast)

    def run_async(self, source: str, callback: Optional[Callable[[bool], None]] = None):
        """
        在新线程中异步执行脚本。

        Args:
            source: 脚本文本字符串
            callback: 执行完成后的回调，参数为是否成功
        """
        if self._running:
            return

        def _thread_func():
            try:
                success = self.execute_script(source)
                if callback:
                    callback(success)
            except Exception as e:
                self._error = str(e)
                if callback:
                    callback(False)
            finally:
                self._running = False

        self._running = True
        self._thread = threading.Thread(target=_thread_func, daemon=True)
        self._thread.start()

    def stop(self):
        """中断脚本执行"""
        if self._executor:
            self._executor.request_stop()
        self._running = False

    @property
    def is_running(self) -> bool:
        """是否正在执行"""
        return self._running

    @property
    def last_error(self) -> Optional[str]:
        """最后一次执行的错误信息"""
        return self._error

    @property
    def ast(self) -> Optional[ASTNode]:
        """最近一次解析的 AST"""
        return self._ast

    # ------------------------------------------------------------------
    # Action 列表 -> 脚本代码（反向转换）
    # ------------------------------------------------------------------

    @staticmethod
    def actions_to_script(actions: list, indent: str = "    ") -> str:
        """
        将 Action 列表转换为脚本代码。

        Args:
            actions: Action 对象列表（来自 automation.ScriptRecorder）
            indent: 缩进字符串

        Returns:
            str: 生成的脚本代码
        """
        lines: List[str] = []
        last_timestamp = 0.0

        for action in actions:
            action_type = getattr(action, "action_type", None)
            params = getattr(action, "params", {})

            if action_type is None or params is None:
                continue

            timestamp = getattr(action, "timestamp", 0)

            # 计算与上一个动作之间的延迟
            delay_ms = int((timestamp - last_timestamp) * 1000)
            if delay_ms > 0:
                lines.append(f"{indent}Delay {delay_ms}")
            last_timestamp = timestamp

            if action_type == "mouse_click":
                x = params.get("x", 0)
                y = params.get("y", 0)
                button = params.get("button", "left")
                pressed = params.get("pressed", True)
                if pressed:
                    if button == "left":
                        lines.append(f"{indent}LeftClick {int(x)}, {int(y)}")
                    elif button == "right":
                        lines.append(f"{indent}RightClick {int(x)}, {int(y)}")
                    elif button == "middle":
                        lines.append(f"{indent}MiddleClick {int(x)}, {int(y)}")

            elif action_type == "mouse_move":
                x = params.get("x", 0)
                y = params.get("y", 0)
                lines.append(f"{indent}MoveTo {int(x)}, {int(y)}")

            elif action_type == "mouse_scroll":
                dy = params.get("dy", 0)
                if dy > 0:
                    lines.append(f"{indent}WheelUp {abs(dy)}")
                elif dy < 0:
                    lines.append(f"{indent}WheelDown {abs(dy)}")

            elif action_type == "key_press":
                key = params.get("key", "")
                lines.append(f'{indent}KeyPress "{key}"')

            elif action_type == "key_down":
                key = params.get("key", "")
                lines.append(f'{indent}KeyDown "{key}"')

            elif action_type == "key_up":
                key = params.get("key", "")
                lines.append(f'{indent}KeyUp "{key}"')

            elif action_type == "delay":
                seconds = params.get("seconds", 0)
                lines.append(f"{indent}Delay {int(seconds * 1000)}")

            elif action_type == "screenshot":
                lines.append(f"{indent}SnapShot")

            elif action_type == "find_image":
                path = params.get("path", "")
                lines.append(f'{indent}TracePrint "FindImage: {path}"')

        return "\n".join(lines)

    # ------------------------------------------------------------------
    # 内部方法
    # ------------------------------------------------------------------

    def _run_ast(self, ast: ASTNode) -> bool:
        """在当前线程执行 AST"""
        executor = Executor(
            on_trace_print=self.on_trace_print,
            image_finder=self._image_finder,
        )
        self._executor = executor
        try:
            executor.execute(ast)
            return True
        except StopSignal:
            return True  # 被用户停止，不算错误
        except ReturnSignal:
            return True  # 顶层 Return
        except RuntimeError_ as e:
            self._error = str(e)
            return False
        except Exception as e:
            self._error = f"运行时错误: {e}"
            return False
        finally:
            self._executor = None
            self._running = False


# ===========================================================================
# 模块自测
# ===========================================================================

if __name__ == "__main__":
    # 简单的自测脚本
    test_script = """
// 这是一个测试脚本
Rem 这是另一种注释方式

Dim i, x, y
Global count

count = 0

For i = 1 To 3
    TracePrint "当前循环: " + CStr(i)
    Delay 100
    count = count + i
Next

If count > 3 Then
    TracePrint "count 大于 3"
ElseIf count = 3 Then
    TracePrint "count 等于 3"
Else
    TracePrint "count 小于 3"
EndIf

x = 0
While x < 5
    x = x + 1
Wend

TracePrint "x = " + CStr(x)
TracePrint "脚本执行完毕"
"""

    def trace_cb(msg: str):
        print(f">>> {msg}")

    interp = ScriptInterpreter(on_trace_print=trace_cb)
    print("=== 解析测试 ===")
    try:
        ast = interp.parse(test_script)
        print(f"解析成功，AST 根节点有 {len(ast.children)} 个子节点")
    except (LexerError, ParseError) as e:
        print(f"解析失败: {e}")

    print("\n=== 执行测试 ===")
    success = interp.execute_script(test_script)
    print(f"执行结果: {'成功' if success else '失败'}")
    if interp.last_error:
        print(f"错误信息: {interp.last_error}")

    # Action 反向转换测试
    print("\n=== Action 反向转换测试 ===")
    if ACTION_CLASS_AVAILABLE and Action is not None:
        test_actions = [
            Action(action_type="mouse_move", timestamp=0.0, params={"x": 100, "y": 200}),
            Action(action_type="mouse_click", timestamp=0.5, params={"x": 100, "y": 200, "button": "left", "pressed": True}),
            Action(action_type="key_press", timestamp=1.0, params={"key": "a"}),
            Action(action_type="delay", timestamp=1.5, params={"seconds": 0.5}),
        ]
        code = ScriptInterpreter.actions_to_script(test_actions)
        print("生成的脚本代码:")
        print(code)
    else:
        print("Action 类不可用，跳过反向转换测试")
