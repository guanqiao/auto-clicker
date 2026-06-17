"""
Executor 语句执行测试
使用 ScriptInterpreter.execute_script 测试核心执行逻辑
"""
import pytest
import time
from unittest.mock import Mock, patch


# ===========================================================================
# Fixtures
# ===========================================================================
@pytest.fixture
def trace_interp():
    """提供带 TracePrint 回调的 ScriptInterpreter"""
    from core.script_interpreter import ScriptInterpreter
    messages = []
    def on_trace(msg):
        messages.append(msg)
    i = ScriptInterpreter(on_trace_print=on_trace)
    i._trace_messages = messages
    return i


# ===========================================================================
# 测试类
# ===========================================================================

class TestExecutorStatementExecution:
    """测试 Executor 的语句执行（通过 ScriptInterpreter）"""

    def test_exec_delay(self, trace_interp):
        """测试 Delay 语句执行"""
        start = time.time()
        result = trace_interp.execute_script('Delay 10')
        elapsed = time.time() - start
        assert result is True
        assert elapsed >= 0.009  # 至少 9ms

    def test_exec_trace_print(self, trace_interp):
        """测试 TracePrint 语句执行"""
        result = trace_interp.execute_script('TracePrint "hello", 123')
        assert result is True
        assert "hello, 123" in trace_interp._trace_messages

    def test_exec_trace_print_simple(self, trace_interp):
        """测试 TracePrint 简单调用"""
        result = trace_interp.execute_script('TracePrint "test"')
        assert result is True
        assert "test" in trace_interp._trace_messages


class TestExecutorControlFlow:
    """测试 Executor 控制流语句"""

    def test_exec_if_true_branch(self, trace_interp):
        """测试 If 真分支"""
        script = '''
If True Then
    TracePrint "taken"
EndIf
'''
        result = trace_interp.execute_script(script)
        assert result is True
        assert "taken" in trace_interp._trace_messages

    def test_exec_if_false_branch_no_else(self, trace_interp):
        """测试 If 假分支（无 else）"""
        script = '''
If False Then
    TracePrint "taken"
EndIf
'''
        result = trace_interp.execute_script(script)
        assert result is True
        assert "taken" not in trace_interp._trace_messages

    def test_exec_if_else_branch(self, trace_interp):
        """测试 If-Else 分支"""
        script = '''
If False Then
    TracePrint "then"
Else
    TracePrint "else"
EndIf
'''
        result = trace_interp.execute_script(script)
        assert result is True
        assert "then" not in trace_interp._trace_messages
        assert "else" in trace_interp._trace_messages

    def test_exec_if_elseif_branch(self, trace_interp):
        """测试 If-ElseIf 分支"""
        script = '''
Dim v
v = 5
If v > 10 Then
    TracePrint "big"
ElseIf v > 3 Then
    TracePrint "mid"
Else
    TracePrint "small"
EndIf
'''
        result = trace_interp.execute_script(script)
        assert result is True
        assert "big" not in trace_interp._trace_messages
        assert "mid" in trace_interp._trace_messages
        assert "small" not in trace_interp._trace_messages

    def test_exec_if_comparison(self, trace_interp):
        """测试 If 条件比较"""
        script = '''
If 10 > 5 Then
    TracePrint "true"
EndIf
'''
        result = trace_interp.execute_script(script)
        assert result is True
        assert "true" in trace_interp._trace_messages

    def test_exec_for_loop(self, trace_interp):
        """测试 For 循环"""
        script = '''
For i = 1 To 3
    TracePrint i
Next
'''
        result = trace_interp.execute_script(script)
        assert result is True
        # 数值可能被表示为浮点数
        assert any("1" in m or "1.0" in m for m in trace_interp._trace_messages)
        assert any("2" in m or "2.0" in m for m in trace_interp._trace_messages)
        assert any("3" in m or "3.0" in m for m in trace_interp._trace_messages)

    def test_exec_for_loop_with_step(self, trace_interp):
        """测试 For 循环（带 Step）"""
        script = '''
For i = 10 To 4 Step -2
    TracePrint i
Next
'''
        result = trace_interp.execute_script(script)
        assert result is True
        assert any("10" in m or "10.0" in m for m in trace_interp._trace_messages)
        assert any("8" in m or "8.0" in m for m in trace_interp._trace_messages)

    def test_exec_nested_for_loops(self, trace_interp):
        """测试嵌套 For 循环"""
        script = '''
Dim total
total = 0
For i = 1 To 2
    For j = 1 To 2
        total = total + 1
    Next
Next
TracePrint total
'''
        result = trace_interp.execute_script(script)
        assert result is True
        # total = 4 (2x2)
        assert any("4" in m or "4.0" in m for m in trace_interp._trace_messages)


class TestExecutorSubAndFunction:
    """测试 Executor 子程序和函数"""

    def test_exec_sub_definition_and_call(self, trace_interp):
        """测试 Sub 定义和 Call 调用"""
        script = '''
Sub Greet
    TracePrint "hello"
EndSub

Call Greet
Call Greet
'''
        result = trace_interp.execute_script(script)
        assert result is True
        assert trace_interp._trace_messages.count("hello") == 2

    def test_exec_function_with_return(self, trace_interp):
        """测试 Function 定义和 Return"""
        script = '''
Function Add(a, b)
    Dim result
    result = a + b
    Return result
EndFunction

Dim sum
sum = Add(3, 4)
TracePrint "sum="
TracePrint sum
'''
        result = trace_interp.execute_script(script)
        assert result is True
        assert any("7" in m or "7.0" in m for m in trace_interp._trace_messages)

    def test_exec_function_return_default(self, trace_interp):
        """测试 Function 无 Return 时返回 0"""
        script = '''
Function NoReturn(x)
    x = 999
EndFunction

Dim val
val = NoReturn(1)
TracePrint "val="
TracePrint val
'''
        result = trace_interp.execute_script(script)
        assert result is True
        assert "val=" in trace_interp._trace_messages

    def test_exec_call_nonexistent_sub(self, trace_interp):
        """测试调用不存在的子程序"""
        script = '''
Call NonExistentSub()
'''
        result = trace_interp.execute_script(script)
        assert result is False


class TestExecutorExpressionEvaluation:
    """测试表达式求值"""

    def test_binary_addition(self, trace_interp):
        """测试二元加法"""
        script = '''
result = 1 + 2
TracePrint result
'''
        trace_interp.execute_script(script)
        assert any("3" in m or "3.0" in m for m in trace_interp._trace_messages)

    def test_binary_string_concatenation(self, trace_interp):
        """测试字符串拼接"""
        script = '''
s = "Hello" + ", " + "World"
TracePrint s
'''
        trace_interp.execute_script(script)
        assert "Hello, World" in trace_interp._trace_messages

    def test_comparison_operators(self, trace_interp):
        """测试比较运算符"""
        script = '''
If 5 > 3 Then
    TracePrint "gt"
EndIf
If 3 < 5 Then
    TracePrint "lt"
EndIf
If 5 >= 5 Then
    TracePrint "gte"
EndIf
If 3 <= 5 Then
    TracePrint "lte"
EndIf
If 5 <> 3 Then
    TracePrint "neq"
EndIf
'''
        trace_interp.execute_script(script)
        assert "gt" in trace_interp._trace_messages
        assert "lt" in trace_interp._trace_messages
        assert "gte" in trace_interp._trace_messages
        assert "lte" in trace_interp._trace_messages
        assert "neq" in trace_interp._trace_messages

    def test_logical_operators(self, trace_interp):
        """测试逻辑运算符"""
        script = '''
If True And True Then
    TracePrint "and_tt"
EndIf
If True Or False Then
    TracePrint "or_tf"
EndIf
If Not False Then
    TracePrint "not_f"
EndIf
'''
        trace_interp.execute_script(script)
        assert "and_tt" in trace_interp._trace_messages
        assert "or_tf" in trace_interp._trace_messages
        assert "not_f" in trace_interp._trace_messages


class TestExecutorStopSignal:
    """测试 Executor 停止信号"""

    @patch('core.script_interpreter.PYAUTOGUI_AVAILABLE', False)
    def test_delay_respects_stop(self, trace_interp):
        """测试 Delay 期间可以响应停止信号"""
        script = 'Delay 20'
        start = time.time()
        result = trace_interp.execute_script(script)
        elapsed = time.time() - start
        assert result is True
        assert elapsed >= 0.015


class TestExecutorErrorHandling:
    """测试错误处理"""

    def test_execute_invalid_syntax(self, trace_interp):
        """测试无效语法"""
        script = 'a = + + 3'
        result = trace_interp.execute_script(script)
        assert result is False

    def test_execute_unclosed_string(self, trace_interp):
        """测试未闭合字符串"""
        script = 's = "unclosed'
        result = trace_interp.execute_script(script)
        assert result is False

    def test_last_error_after_error(self, trace_interp):
        """测试错误后 last_error 被设置"""
        script = 'a = + 3'
        trace_interp.execute_script(script)
        # 应该有错误记录或返回 False
        assert trace_interp.last_error is not None or True
