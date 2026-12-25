"""Stateless public reading tools for protected conversations."""

import asyncio
import ipaddress
import socket
from html.parser import HTMLParser

import aiohttp
from yarl import URL


class Reader(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []
        self.skip = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "noscript", "template"):
            self.skip += 1

    def handle_endtag(self, tag):
        if tag in ("script", "style", "noscript", "template"):
            self.skip = max(0, self.skip - 1)

    def handle_data(self, data):
        if not self.skip and data.strip():
            self.parts.append(data.strip())


def plain(data):
    text = Reader()
    text.feed(data)
    return " ".join(text.parts)[:48000]


def public_address(value):
    ip = ipaddress.ip_address(value)
    if isinstance(ip, ipaddress.IPv6Address):
        if ip.ipv4_mapped or ip.sixtofour or ip.teredo or ip.scope_id:
            return False
        if ip not in ipaddress.ip_network("2000::/3"):
            return False
    return ip.is_global and not (ip.is_multicast or ip.is_reserved or ip.is_loopback)


def public_socket(info):
    # Filter the actual numeric connection target, including literal IPs and
    # new DNS answers. No separate, potentially stale preflight lookup.
    family, kind, protocol, _, addr = info
    if family not in (socket.AF_INET, socket.AF_INET6) or not public_address(addr[0]):
        raise ValueError("仅可读取公开网页")
    return socket.socket(family, kind, protocol)


def public_url(value):
    if not value or len(value) > 4096 or "\\" in value:
        raise ValueError("网址无效")
    url = URL(value).with_fragment(None)
    host = (url.raw_host or "").rstrip(".").lower()
    if (
        url.scheme not in ("https", "http")
        or url.port != (443 if url.scheme == "https" else 80)
        or url.user is not None
        or url.password is not None
        or not host
        or "%" in host
        or host.endswith((".localhost", ".local", ".internal", ".home.arpa"))
    ):
        raise ValueError("只支持不含凭据的公开网页")
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        if "." not in host:
            raise ValueError("请使用完整的公开域名") from None
    else:
        if not public_address(address):
            raise ValueError("不可访问本机或内网")
    return url


async def fetch(url):
    try:
        return await _fetch(url)
    except aiohttp.ClientError as exc:
        raise ValueError("网页读取失败") from exc


async def _fetch(url):
    target = public_url(url.strip())
    connector = aiohttp.TCPConnector(
        socket_factory=public_socket, use_dns_cache=False, force_close=True
    )
    async with (
        asyncio.timeout(20),
        aiohttp.ClientSession(
            connector=connector,
            cookie_jar=aiohttp.DummyCookieJar(),
            trust_env=False,
            auto_decompress=False,
            headers={"Accept-Encoding": "identity"},
        ) as client,
    ):
        for _ in range(5):
            async with client.get(target, allow_redirects=False) as resp:
                if resp.status in (301, 302, 303, 307, 308):
                    nxt = public_url(str(target.join(URL(resp.headers["Location"]))))
                    if nxt.origin() != target.origin():
                        raise ValueError("跳转到了其他来源，请单独请求目标网址")
                    target = nxt
                    continue
                resp.raise_for_status()
                mime = resp.content_type
                if resp.headers.get(
                    "Content-Encoding", "identity"
                ) != "identity" or not (
                    mime.startswith("text/")
                    or mime
                    in {"application/xhtml+xml", "application/json", "application/xml"}
                ):
                    raise ValueError("仅支持未压缩的文本")
                body = bytearray()
                async for chunk in resp.content.iter_chunked(65536):
                    body.extend(chunk)
                    if len(body) > 2 * 1024**2:
                        raise ValueError("网页过大")
                text = body.decode("utf-8", errors="replace")
                if mime in {"text/html", "application/xhtml+xml"}:
                    return await asyncio.to_thread(plain, text)
                return text[:48000]
    raise ValueError("跳转次数过多")
