"""FOFA 查询语法修正器

修正 AI 生成的常见 FOFA 语法错误，包括：
- 引号问题（单引号、中文引号）
- 运算符错误（AND/OR → &&/||, & → &&）
- 字段名拼写修正
- 值未加引号
- 多余空格
"""

import re
from config import VALID_QUERY_FIELDS


# 常见字段名拼写错误 → 正确字段名
FIELD_ALIASES: dict[str, str] = {
    "status": "status_code",
    "http_code": "status_code",
    "code": "status_code",
    "cert_subject": "cert.subject",
    "cert_issuer": "cert.issuer",
    "cert_cn": "cert.subject.cn",
    "subject_cn": "cert.subject.cn",
    "issuer_cn": "cert.issuer.cn",
    "hostname": "host",
    "address": "ip",
    "addr": "ip",
    "service": "protocol",
    "app": "product",
    "name": "title",
    "web_title": "title",
    "asn": "as_number",
    "autonomous_system": "as_organization",
    "isp": "org",
    "organization": "org",
    "province": "region",
    "subdomain": "cname",
    "fingerprint": "sdk_hash",
    "favicon": "icon_hash",
    "favicon_hash": "icon_hash",
}


def fix_quotes(query: str) -> str:
    """修正引号问题"""
    # 中文引号 → 英文双引号
    query = query.replace("\u201c", '"').replace("\u201d", '"')
    query = query.replace("\u2018", '"').replace("\u2019", '"')
    # 单引号 → 双引号（但不动已经在双引号里的单引号）
    # 匹配 field='value' 模式
    query = re.sub(r"(\w+)\s*=\s*'([^']*)'", r'\1="\2"', query)
    return query


def fix_operators(query: str) -> str:
    """修正逻辑运算符"""
    # AND/OR (大小写不敏感，前后有空格)
    query = re.sub(r"\s+AND\s+", " && ", query, flags=re.IGNORECASE)
    query = re.sub(r"\s+OR\s+", " || ", query, flags=re.IGNORECASE)
    # 单个 & → &&（排除已经是 && 的）
    query = re.sub(r"(?<!&)&(?!&)", "&&", query)
    # 单个 | → ||（排除已经是 || 的）
    query = re.sub(r"(?<!\|)\|(?!\|)", "||", query)
    return query


def fix_field_names(query: str) -> tuple[str, list[str]]:
    """修正字段名拼写错误，返回 (修正后 query, 修正记录)"""
    corrections: list[str] = []
    # 匹配 field= 或 field== 或 field!= 模式
    pattern = re.compile(r"(\b\w[\w.]*)\s*([!=]=?)")

    def replace_field(m: re.Match) -> str:
        field = m.group(1)
        op = m.group(2)
        lower = field.lower()
        if lower in FIELD_ALIASES:
            correct = FIELD_ALIASES[lower]
            corrections.append(f"{field} → {correct}")
            return f"{correct}{op}"
        if lower not in VALID_QUERY_FIELDS and field not in VALID_QUERY_FIELDS:
            # 尝试模糊匹配
            for valid in VALID_QUERY_FIELDS:
                if lower in valid or valid in lower:
                    corrections.append(f"{field} → {valid} (模糊匹配)")
                    return f"{valid}{op}"
        return m.group(0)

    fixed = pattern.sub(replace_field, query)
    return fixed, corrections


def fix_unquoted_values(query: str) -> str:
    """给未加引号的值加上双引号"""
    # 匹配 field=value 其中 value 不以 " 开头且不是纯布尔
    def add_quotes(m: re.Match) -> str:
        field = m.group(1)
        op = m.group(2)
        value = m.group(3)
        # 布尔值和纯数字不需要引号... 但 FOFA 都需要引号
        if not value.startswith('"'):
            return f'{field}{op}"{value}"'
        return m.group(0)

    return re.sub(
        r'(\b\w[\w.]*)(==?|!=)\s*([^\s"&|()][^\s&|()]*)',
        add_quotes,
        query,
    )


def fix_spacing(query: str) -> str:
    """修正多余空格"""
    # field = "value" → field="value"
    query = re.sub(r'(\w[\w.]*)\s*(==?|!=)\s*(")', r"\1\2\3", query)
    # 合并多余空格
    query = re.sub(r"  +", " ", query)
    return query.strip()


def fix_query(query: str) -> tuple[str, list[str]]:
    """
    完整的查询修正流程。

    Returns:
        (修正后的 query, 修正记录列表)
    """
    corrections: list[str] = []
    original = query

    # Step 1: 引号修正
    query = fix_quotes(query)
    if query != original:
        corrections.append("修正引号格式")

    # Step 2: 运算符修正
    before_op = query
    query = fix_operators(query)
    if query != before_op:
        corrections.append("修正逻辑运算符 (AND/OR → &&/||)")

    # Step 3: 字段名修正
    query, field_corrections = fix_field_names(query)
    corrections.extend(field_corrections)

    # Step 4: 未加引号的值
    before_quote = query
    query = fix_unquoted_values(query)
    if query != before_quote:
        corrections.append("补充缺失的引号")

    # Step 5: 空格修正
    query = fix_spacing(query)

    return query, corrections


def relax_query(query: str) -> str | None:
    """
    放宽查询条件（零结果时使用）。
    逐步移除 after/before → country → 保留核心条件。
    返回 None 表示无法继续放宽。
    """
    # 移除 before/after 条件
    relaxed = re.sub(r'\s*&&\s*(before|after)="[^"]*"', "", query)
    relaxed = re.sub(r'(before|after)="[^"]*"\s*&&\s*', "", relaxed)
    if relaxed != query:
        return relaxed.strip()

    # 移除 country 条件
    relaxed = re.sub(r'\s*&&\s*country="[^"]*"', "", query)
    relaxed = re.sub(r'country="[^"]*"\s*&&\s*', "", relaxed)
    if relaxed != query:
        return relaxed.strip()

    return None
