# fofa-mcp

FOFA 网络空间资产搜索引擎 MCP Server，为 Claude Code 提供资产搜索能力。

## Features

- **fofa_search** — 资产搜索，支持字段选择、分页
- **fofa_host** — IP/域名聚合信息（端口、协议、指纹、地理位置）
- **fofa_stats** — 统计聚合分析（按国家、端口、协议等维度）
- **fofa_user** — 账户信息查询
- **Query 自动修正** — 自动修复引号、运算符、字段名拼写等常见语法错误
- **零结果自动放宽** — 自动去除限制条件重试
- **权限降级** — VIP 字段不可用时自动降级

## Setup

```bash
pip install -r requirements.txt
```

在 `~/.claude.json` 的 `mcpServers` 中添加：

```json
"fofa": {
  "command": "python",
  "args": ["path/to/fofa-mcp/server.py"],
  "env": {
    "FOFA_EMAIL": "your_email",
    "FOFA_KEY": "your_api_key"
  },
  "type": "stdio"
}
```

## Requirements

- Python 3.10+
- FastMCP >= 2.0
- httpx >= 0.27
