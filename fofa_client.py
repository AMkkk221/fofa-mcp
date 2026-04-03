"""FOFA API 异步客户端"""

import base64
import sys
from dataclasses import dataclass

import httpx

from config import (
    DEFAULT_FIELDS,
    FOFA_BASE_URL,
    FOFA_EMAIL,
    FOFA_KEY,
    VIP_FIELDS,
)
from query_fixer import fix_query, relax_query


def _log(msg: str) -> None:
    """日志输出到 stderr（MCP 协议要求 stdout 纯净）"""
    print(f"[fofa-mcp] {msg}", file=sys.stderr)


def _b64(query: str) -> str:
    return base64.b64encode(query.encode()).decode()


@dataclass(frozen=True)
class SearchResult:
    query: str
    total: int
    results: list[list[str]]
    fields: list[str]
    corrections: list[str]
    relaxed: bool


@dataclass(frozen=True)
class HostResult:
    host: str
    ip: str
    ports: list[int]
    protocols: dict[str, str]  # port → protocol
    country: str
    city: str
    org: str
    as_number: int
    as_organization: str
    products: list[str]
    raw: dict


@dataclass(frozen=True)
class StatsResult:
    query: str
    aggs: dict[str, list[dict]]
    total: int


@dataclass(frozen=True)
class UserInfo:
    email: str
    username: str
    vip_level: int
    is_verified: bool
    avatar: str
    fcoin: int
    fofa_point: int
    remain_api_query: int
    remain_api_data: int


class FofaClient:
    """FOFA API 异步客户端，内置 query 修正和自动重试"""

    def __init__(self) -> None:
        self._client = httpx.AsyncClient(
            timeout=60.0,
            headers={
                "User-Agent": "fofa-mcp/1.0",
            },
        )

    async def close(self) -> None:
        await self._client.aclose()

    def _params(self, **extra: str) -> dict[str, str]:
        params = {"email": FOFA_EMAIL, "key": FOFA_KEY}
        params.update(extra)
        return params

    async def _get(self, path: str, **params: str) -> dict:
        url = f"{FOFA_BASE_URL}{path}"
        all_params = self._params(**params)
        _log(f"GET {path} query_params={list(params.keys())}")
        resp = await self._client.get(url, params=all_params)
        resp.raise_for_status()
        data = resp.json()
        if data.get("error") and data.get("errmsg"):
            error_code = data.get("errcode", "")
            raise FofaAPIError(
                code=str(error_code),
                message=data["errmsg"],
            )
        return data

    def _downgrade_fields(self, fields: str) -> str:
        """权限不足时移除 VIP 字段"""
        field_list = [f.strip() for f in fields.split(",")]
        downgraded = [f for f in field_list if f not in VIP_FIELDS]
        return ",".join(downgraded) if downgraded else DEFAULT_FIELDS

    async def search(
        self,
        query: str,
        fields: str = DEFAULT_FIELDS,
        size: int = 100,
        page: int = 1,
        full: bool = False,
    ) -> SearchResult:
        """
        搜索资产。

        内置 query 修正 → 权限降级 → 零结果放宽，最多重试 2 次。
        """
        # Step 1: 修正 query
        fixed_query, corrections = fix_query(query)
        if fixed_query != query:
            _log(f"Query 修正: {query!r} → {fixed_query!r}")

        current_query = fixed_query
        current_fields = fields
        relaxed = False
        max_retries = 2

        for attempt in range(max_retries + 1):
            try:
                data = await self._get(
                    "/search/all",
                    qbase64=_b64(current_query),
                    fields=current_fields,
                    size=str(size),
                    page=str(page),
                    full="true" if full else "false",
                )
                results = data.get("results", [])
                total = data.get("size", 0)

                # 零结果 → 尝试放宽
                if total == 0 and attempt < max_retries:
                    relaxed_q = relax_query(current_query)
                    if relaxed_q:
                        _log(f"零结果，放宽查询: {relaxed_q!r}")
                        corrections.append(
                            f"零结果自动放宽: {current_query} → {relaxed_q}"
                        )
                        current_query = relaxed_q
                        relaxed = True
                        continue

                return SearchResult(
                    query=current_query,
                    total=total,
                    results=results,
                    fields=[f.strip() for f in current_fields.split(",")],
                    corrections=corrections,
                    relaxed=relaxed,
                )

            except FofaAPIError as e:
                # 权限不足 → 降级字段重试
                if e.code == "820001" and attempt < max_retries:
                    downgraded = self._downgrade_fields(current_fields)
                    if downgraded != current_fields:
                        _log(f"权限不足，降级字段: {current_fields} → {downgraded}")
                        corrections.append(f"权限降级: 移除 VIP 字段")
                        current_fields = downgraded
                        continue
                raise

        # 不应到达这里
        raise FofaAPIError(code="0", message="重试次数用尽")

    async def host(self, host: str) -> HostResult:
        """查询 IP/域名聚合信息"""
        data = await self._get(f"/host/{host}")
        return HostResult(
            host=data.get("host", host),
            ip=data.get("ip", ""),
            ports=data.get("ports", []),
            protocols={
                str(p.get("port", "")): p.get("protocol", "")
                for p in data.get("protocols", [])
            } if isinstance(data.get("protocols"), list) else {},
            country=data.get("country", ""),
            city=data.get("city", ""),
            org=data.get("org", ""),
            as_number=data.get("as_number", 0),
            as_organization=data.get("as_organization", ""),
            products=data.get("products", []),
            raw=data,
        )

    async def stats(
        self,
        query: str,
        fields: str = "title,country,port,protocol,domain",
    ) -> StatsResult:
        """统计聚合"""
        fixed_query, _ = fix_query(query)
        data = await self._get(
            "/search/stats",
            qbase64=_b64(fixed_query),
            fields=fields,
        )
        return StatsResult(
            query=fixed_query,
            aggs=data.get("aggs", {}),
            total=data.get("size", 0),
        )

    async def user_info(self) -> UserInfo:
        """查询账户信息"""
        data = await self._get("/info/my")
        return UserInfo(
            email=data.get("email", ""),
            username=data.get("username", ""),
            vip_level=data.get("vip_level", 0),
            is_verified=data.get("is_verified", False),
            avatar=data.get("avatar", ""),
            fcoin=data.get("fcoin", 0),
            fofa_point=data.get("fofa_point", 0),
            remain_api_query=data.get("remain_api_query", 0),
            remain_api_data=data.get("remain_api_data", 0),
        )


class FofaAPIError(Exception):
    """FOFA API 错误"""

    def __init__(self, code: str, message: str) -> None:
        self.code = code
        self.message = message
        super().__init__(f"[{code}] {message}")
