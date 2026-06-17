# -*- coding: utf-8 -*-
"""MCP客户端测试 - 使用find_definition工具"""
import json
import subprocess

def test_find_definition():
    proc = subprocess.Popen(
        ['code-graph-mcp', '--project-root', '.'],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE
    )

    # Initialize
    proc.stdin.write((json.dumps({
        "jsonrpc": "2.0", "id": 1, "method": "initialize",
        "params": {"protocolVersion": "2024-11-05", "capabilities": {}, "clientInfo": {"name": "test", "version": "1.0.0"}}
    }) + '\n').encode('utf-8'))
    proc.stdin.flush()
    proc.stdout.readline()  # consume init response

    # 发送Initialized通知
    proc.stdin.write((json.dumps({
        "jsonrpc": "2.0", "method": "notifications/initialized",
        "params": {}
    }) + '\n').encode('utf-8'))
    proc.stdin.flush()

    # 调用find_definition工具
    find_def_request = {
        "jsonrpc": "2.0",
        "id": 3,
        "method": "tools/call",
        "params": {
            "name": "find_definition",
            "arguments": {
                "symbol_name": "MainWindow"
            }
        }
    }
    proc.stdin.write((json.dumps(find_def_request) + '\n').encode('utf-8'))
    proc.stdin.flush()

    # 接收响应
    response = proc.stdout.readline().decode('utf-8')
    result = json.loads(response)

    print("=== find_definition('MainWindow') ===")
    if 'result' in result and 'content' in result['result']:
        for item in result['result']['content']:
            if item.get('type') == 'text':
                print(item['text'])
    else:
        print(json.dumps(result, indent=2))

    proc.stdin.close()
    proc.wait()

def test_project_statistics():
    proc = subprocess.Popen(
        ['code-graph-mcp', '--project-root', '.'],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE
    )

    # Initialize
    proc.stdin.write((json.dumps({
        "jsonrpc": "2.0", "id": 1, "method": "initialize",
        "params": {"protocolVersion": "2024-11-05", "capabilities": {}, "clientInfo": {"name": "test", "version": "1.0.0"}}
    }) + '\n').encode('utf-8'))
    proc.stdin.flush()
    proc.stdout.readline()

    proc.stdin.write((json.dumps({
        "jsonrpc": "2.0", "method": "notifications/initialized", "params": {}
    }) + '\n').encode('utf-8'))
    proc.stdin.flush()

    # 调用project_statistics工具
    proc.stdin.write((json.dumps({
        "jsonrpc": "2.0", "id": 3, "method": "tools/call",
        "params": {"name": "project_statistics", "arguments": {}}
    }) + '\n').encode('utf-8'))
    proc.stdin.flush()

    response = proc.stdout.readline().decode('utf-8')
    result = json.loads(response)

    print("\n=== project_statistics ===")
    if 'result' in result and 'content' in result['result']:
        for item in result['result']['content']:
            if item.get('type') == 'text':
                print(item['text'])
    else:
        print(json.dumps(result, indent=2))

    proc.stdin.close()
    proc.wait()

if __name__ == "__main__":
    test_find_definition()
    test_project_statistics()
