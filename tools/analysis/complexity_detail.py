# -*- coding: utf-8 -*-
"""MCP综合代码分析 - 分离输出"""
import json
import subprocess

def call_tool(proc, tool_name, arguments=None):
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

    # 复杂度分析
    print("=" * 60)
    print("代码复杂度分析 (complexity_analysis)")
    print("=" * 60)
    result = call_tool(proc, "complexity_analysis", {"limit": 15})
    if 'result' in result and 'content' in result['result']:
        for item in result['result']['content']:
            if item.get('type') == 'text':
                print(item['text'])

    proc.stdin.close()
    proc.wait()

if __name__ == "__main__":
    main()
