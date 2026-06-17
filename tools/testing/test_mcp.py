# -*- coding: utf-8 -*-
"""MCP客户端测试脚本"""
import json
import subprocess
import sys

def test_mcp():
    # 启动code-graph-mcp进程
    proc = subprocess.Popen(
        ['code-graph-mcp', '--project-root', '.'],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE
    )

    # 发送initialize请求
    init_request = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "initialize",
        "params": {
            "protocolVersion": "2024-11-05",
            "capabilities": {},
            "clientInfo": {"name": "test", "version": "1.0.0"}
        }
    }
    proc.stdin.write((json.dumps(init_request) + '\n').encode('utf-8'))
    proc.stdin.flush()

    # 接收响应
    init_response = proc.stdout.readline().decode('utf-8')
    init_result = json.loads(init_response)
    print("=== Server Info ===")
    print(f"Name: {init_result['result']['serverInfo']['name']}")
    print(f"Version: {init_result['result']['serverInfo']['version']}")

    # 发送tools/list请求
    tools_request = {
        "jsonrpc": "2.0",
        "id": 2,
        "method": "tools/list",
        "params": {}
    }
    proc.stdin.write((json.dumps(tools_request) + '\n').encode('utf-8'))
    proc.stdin.flush()

    # 接收响应
    tools_response = proc.stdout.readline().decode('utf-8')
    tools_result = json.loads(tools_response)
    
    print("\n=== Available Tools ===")
    if 'result' in tools_result and 'tools' in tools_result['result']:
        tools = tools_result['result']['tools']
        print(f"Total: {len(tools)} tools\n")
        for tool in tools:
            name = tool.get('name', 'unknown')
            desc = tool.get('description', 'No description')
            # 截取前80个字符
            if len(desc) > 80:
                desc = desc[:80] + "..."
            print(f"  - {name}")
            print(f"    {desc}")
            print()
    else:
        print(json.dumps(tools_result, indent=2))

    # 关闭进程
    proc.stdin.close()
    proc.wait()

if __name__ == "__main__":
    test_mcp()
