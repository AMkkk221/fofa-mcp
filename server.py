"""
FOFA MCP Server — 资产搜索引擎 MCP 接口

为 Claude Code 提供 FOFA 资产搜索、主机聚合、统计分析能力。
内置 query 语法自动修正，适配 AI 生成的非标准查询。

Tools:
    - fofa_search: 资产搜索
    - fofa_host: IP/域名聚合
    - fofa_stats: 统计分析
    - fofa_user: 账户信息
"""

from fastmcp import FastMCP

from config import DEFAULT_FIELDS, validate_config
from fofa_client import FofaAPIError, FofaClient

validate_config()

mcp = FastMCP("FOFA")

client = FofaClient()


def _format_search_table(result) -> str:
    """将搜索结果格式化为 Markdown 表格"""
    lines: list[str] = []

    # 修正记录
    if result.corrections:
        lines.append("**Query 修正:**")
        for c in result.corrections:
            lines.append(f"  - {c}")
        lines.append("")

    if result.relaxed:
        lines.append(f"⚠️ 原始查询无结果，已自动放宽为: `{result.query}`\n")

    lines.append(f"**总计:** {result.total} 条资产\n")
    lines.append(f"**最终查询:** `{result.query}`\n")

    if not result.results:
        lines.append("_无结果_")
        return "\n".join(lines)

    # 表头
    headers = result.fields
    lines.append("| " + " | ".join(headers) + " |")
    lines.append("| " + " | ".join(["---"] * len(headers)) + " |")

    # 数据行
    for row in result.results:
        # 处理行数据，确保列数匹配
        cells = []
        for i in range(len(headers)):
            val = row[i] if i < len(row) else ""
            # 转义 Markdown 特殊字符
            val = str(val).replace("|", "\\|").replace("\n", " ")
            # 截断过长的值
            if len(val) > 80:
                val = val[:77] + "..."
            cells.append(val)
        lines.append("| " + " | ".join(cells) + " |")

    return "\n".join(lines)


def _format_host(result) -> str:
    """格式化主机聚合结果"""
    lines: list[str] = [
        f"## 主机信息: {result.host}\n",
        f"- **IP:** {result.ip}",
        f"- **国家:** {result.country}",
        f"- **城市:** {result.city}",
        f"- **组织:** {result.org}",
        f"- **ASN:** {result.as_number} ({result.as_organization})",
        f"- **开放端口:** {', '.join(str(p) for p in result.ports)}",
        "",
    ]

    if result.protocols:
        lines.append("### 端口/协议")
        lines.append("| 端口 | 协议 |")
        lines.append("| --- | --- |")
        for port, proto in result.protocols.items():
            lines.append(f"| {port} | {proto} |")

    if result.products:
        lines.append(f"\n### 产品指纹\n{', '.join(result.products)}")

    return "\n".join(lines)


def _format_stats(result) -> str:
    """格式化统计结果"""
    lines: list[str] = [
        f"**查询:** `{result.query}`",
        f"**总资产:** {result.total}\n",
    ]

    for field, items in result.aggs.items():
        lines.append(f"### {field}")
        lines.append("| 值 | 数量 |")
        lines.append("| --- | --- |")
        for item in items[:20]:  # Top 20
            name = item.get("name", "N/A")
            count = item.get("count", 0)
            lines.append(f"| {name} | {count} |")
        lines.append("")

    return "\n".join(lines)


def _format_user(info) -> str:
    """格式化用户信息"""
    return "\n".join([
        "## FOFA 账户信息\n",
        f"- **用户名:** {info.username}",
        f"- **邮箱:** {info.email}",
        f"- **VIP 等级:** {info.vip_level}",
        f"- **F 币:** {info.fcoin}",
        f"- **FOFA 积分:** {info.fofa_point}",
        f"- **剩余 API 查询次数:** {info.remain_api_query}",
        f"- **剩余 API 数据条数:** {info.remain_api_data}",
    ])


@mcp.tool
async def fofa_search(
    query: str,
    fields: str = DEFAULT_FIELDS,
    size: int = 100,
    page: int = 1,
    full: bool = False,
) -> str:
    """搜索 FOFA 资产。

    内置 query 语法自动修正：自动修复引号、运算符、字段名拼写等常见错误。
    零结果时自动放宽查询条件重试。

    Args:
        query: FOFA 查询语句。例如: title="admin" && port="443"
        fields: 返回字段，逗号分隔。默认 ip,port,title,domain,protocol,host
        size: 每页数量，默认 100，最大 10000
        page: 页码，默认 1
        full: 是否搜索全部数据（含历史），默认 False 仅搜索最近一年

    Returns:
        Markdown 格式的搜索结果表格
    """
    try:
        result = await client.search(
            query=query,
            fields=fields,
            size=size,
            page=page,
            full=full,
        )
        return _format_search_table(result)
    except FofaAPIError as e:
        return f"**FOFA API 错误:** [{e.code}] {e.message}"
    except Exception as e:
        return f"**请求失败:** {e}"


@mcp.tool
async def fofa_host(host: str) -> str:
    """查询 IP 或域名的聚合信息（端口、协议、指纹、地理位置等）。

    Args:
        host: 目标 IP 或域名

    Returns:
        Markdown 格式的主机聚合信息
    """
    try:
        result = await client.host(host)
        return _format_host(result)
    except FofaAPIError as e:
        return f"**FOFA API 错误:** [{e.code}] {e.message}"
    except Exception as e:
        return f"**请求失败:** {e}"


@mcp.tool
async def fofa_stats(
    query: str,
    fields: str = "title,country,port,protocol,domain",
) -> str:
    """FOFA 统计聚合 — 分析资产分布情况。

    按指定维度统计资产数量分布，适合快速了解目标暴露面。

    Args:
        query: FOFA 查询语句
        fields: 聚合维度，逗号分隔。可选: title,country,port,protocol,domain,org,city,server 等

    Returns:
        Markdown 格式的统计分布表
    """
    try:
        result = await client.stats(query=query, fields=fields)
        return _format_stats(result)
    except FofaAPIError as e:
        return f"**FOFA API 错误:** [{e.code}] {e.message}"
    except Exception as e:
        return f"**请求失败:** {e}"


@mcp.tool
async def fofa_user() -> str:
    """查询当前 FOFA 账户信息（VIP 等级、剩余配额等）。

    Returns:
        Markdown 格式的账户信息
    """
    try:
        info = await client.user_info()
        return _format_user(info)
    except FofaAPIError as e:
        return f"**FOFA API 错误:** [{e.code}] {e.message}"
    except Exception as e:
        return f"**请求失败:** {e}"


if __name__ == "__main__":
    mcp.run()
