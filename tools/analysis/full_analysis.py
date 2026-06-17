# -*- coding: utf-8 -*-
"""MCP完整代码库分析"""
import json
import subprocess

def analyze_codebase():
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

    # 调用analyze_codebase工具 (完整分析)
    proc.stdin.write((json.dumps({
        "jsonrpc": "2.0", "id": 3, "method": "tools/call",
        "params": {"name": "analyze_codebase", "arguments": {"rebuild_graph": True}}
    }) + '\n').encode('utf-8'))
    proc.stdin.flush()

    response = proc.stdout.readline().decode('utf-8')
    result = json.loads(response)

    if 'result' in result and 'content' in result['result']:
        for item in result['result']['content']:
            if item.get('type') == 'text':
                print(item['text'])
    else:
        print(json.dumps(result, indent=2))

    proc.stdin.close()
    proc.wait()

if __name__ == "__main__":
    analyze_codebase()
