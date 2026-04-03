"""FOFA MCP 配置管理"""

import os
import sys

FOFA_EMAIL: str = os.environ.get("FOFA_EMAIL", "")
FOFA_KEY: str = os.environ.get("FOFA_KEY", "")
FOFA_BASE_URL: str = "https://fofa.info/api/v1"

# 默认搜索字段
DEFAULT_FIELDS: str = "ip,port,title,domain,protocol,host"

# VIP 专属字段（权限不足时自动剔除）
VIP_FIELDS: set[str] = {
    "fid", "cloud_name", "is_cloud", "is_fraud", "is_honeypot",
}

# FOFA 支持的全部查询字段
VALID_QUERY_FIELDS: set[str] = {
    "ip", "port", "domain", "host", "os", "server", "title", "header",
    "body", "cert", "cert.subject", "cert.issuer", "cert.subject.cn",
    "cert.issuer.cn", "cert.subject.org", "cert.issuer.org",
    "protocol", "banner", "country", "region", "city", "org",
    "icp", "product", "sdk_hash", "cname", "cname_domain",
    "icon_hash", "type", "status_code", "jarm",
    "after", "before", "base_protocol",
    "is_cloud", "is_domain", "is_ipv6", "is_fraud", "is_honeypot",
    "cloud_name", "as_number", "as_organization", "fid",
}

# FOFA 支持的返回字段
VALID_RETURN_FIELDS: set[str] = {
    "ip", "port", "host", "domain", "title", "protocol", "server",
    "banner", "header", "cert", "body", "country", "country_name",
    "region", "city", "as_number", "as_organization", "org",
    "icp", "os", "product", "cname", "cname_domain", "icon_hash",
    "type", "status_code", "jarm", "fid", "cloud_name",
    "is_cloud", "is_domain", "is_ipv6", "is_fraud", "is_honeypot",
    "sdk_hash", "base_protocol", "link", "lastupdatetime",
}


def validate_config() -> None:
    """启动时校验必要配置"""
    if not FOFA_EMAIL or not FOFA_KEY:
        print(
            "错误: 请设置环境变量 FOFA_EMAIL 和 FOFA_KEY",
            file=sys.stderr,
        )
        sys.exit(1)
