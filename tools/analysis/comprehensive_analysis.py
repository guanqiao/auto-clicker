# -*- coding: utf-8 -*-
"""MCP综合代码分析"""
import json
import subprocess

def call_tool(proc, tool_name, arguments=None):
    """调用MCP工具"""
    if arguments is None:
        arguments = {}
    
    proc.stdin.write((json.dumps({
        "jsonrpc": "2.0", "id": 99, "method": "tools/call",
        "params": {"name": tool_name, "arguments": arguments}
    }) + '\n').encode('utf-8'))
    proc.stdin.flush()
    
    response = proc.stdout.readline().decode('utf-8')
    return json.loads(response)

def main():
    proc = subprocess.Popen(
        ['code-graph-mcp', '--project-root', '.'],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE
    )

    # Initialize
    proc.stdin.write((json.dumps({
        "jsonrpc": "2.0", "id": 1, "method": "initialize",
        "params": {"protocolVersion": "2024-11-05", "capabilities": {}, "clientInfo": {"name": "analysis", "version": "1.0.0"}}
    }) + '\n').encode('utf-8'))
    proc.stdin.flush()
    proc.stdout.readline()

    proc.stdin.write((json.dumps({
        "jsonrpc": "2.0", "method": "notifications/initialized", "params": {}
    }) + '\n').encode('utf-8'))
    proc.stdin.flush()

    print("=" * 60)
    print("AutoClicker 代码库综合分析报告")
    print("=" * 60)

    # 1. 项目统计
    print("\n## 1. 项目统计 (project_statistics)")
    print("-" * 40)
    result = call_tool(proc, "project_statistics")
    if 'result' in result and 'content' in result['result']:
        for item in result['result']['content']:
            if item.get('type') == 'text':
                print(item['text'])

    # 2. 依赖分析
    print("\n\n## 2. 模块依赖分析 (dependency_analysis)")
    print("-" * 40)
    result = call_tool(proc, "dependency_analysis")
    if 'result' in result and 'content' in result['result']:
        for item in result['result']['content']:
            if item.get('type') == 'text':
                print(item['text'])

    # 3. 复杂度分析
    print("\n\n## 3. 代码复杂度分析 (complexity_analysis)")
    print("-" * 40)
    result = call_tool(proc, "complexity_analysis", {"limit": 10})
    if 'result' in result and 'content' in result['result']:
        for item in result['result']['content']:
            if item.get('type') == 'text':
                print(item['text'])

    # 4. 查找MainWindow类
    print("\n\n## 4. 查找MainWindow类 (find_definition)")
    print("-" * 40)
    result = call_tool(proc, "find_definition", {"symbol_name": "MainWindow"})
    if 'result' in result and 'content' in result['result']:
        for item in result['result']['content']:
            if item.get('type') == 'text':
                print(item['text'][:2000] if len(item['text']) > 2000 else item['text'])

    # 5. 查找main函数引用
    print("\n\n## 5. 查找main函数引用 (find_references)")
    print("-" * 40)
    result = call_tool(proc, "find_references", {"symbol_name": "main"})
    if 'result' in result and 'content' in result['result']:
        for item in result['result']['content']:
            if item.get('type') == 'text':
                print(item['text'][:2000] if len(item['text']) > 2000 else item['text'])

    print("\n" + "=" * 60)
    print("分析完成")
    print("=" * 60)

    proc.stdin.close()
    proc.wait()

if __name__ == "__main__":
    main()
