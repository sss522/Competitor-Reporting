import random
import httpx
from typing import Any
from pathlib import Path
from collections import deque
from urllib.parse import urlparse

from src.config import Paths


class ProxyPool:
    def __init__(self, path: Path | str):
        self.path = path if isinstance(path, Path) else Path(path)
        if not self.path.exists():
            self.proxy_list = deque[str]()
            return
        with open(self.path, "r") as f:
            self.proxy_list = deque(
                line
                for raw in f.readlines()
                if (line := raw.strip()) and not line.startswith("#")
            )
        random.shuffle(self.proxy_list)

    def _parse(self, row: str) -> tuple[str, dict[str, Any]]:
        if "://" not in row:
            parts = row.split(":")
            if len(parts) != 4:
                raise ValueError("代理格式错误，应为 schema://username:password@ip:port")
            ip, port, username, password = parts
            row = f"http://{username}:{password}@{ip}:{port}"

        url = urlparse(row)
        if not url.scheme or not url.hostname or not url.port:
            raise ValueError("代理格式错误，应为 schema://username:password@ip:port")

        proxy_type = "socks5" if url.scheme == "socks5h" else url.scheme
        return row, {
            "ip": url.hostname,
            "port": url.port,
            "username": url.username,
            "password": url.password,
            "proxy_type": proxy_type,
        }

    @staticmethod
    def _mask(row: str) -> str:
        if "://" not in row:
            parts = row.split(":")
            if len(parts) == 4:
                ip, port, username, _ = parts
                return f"http://{username}:***@{ip}:{port}"
            return row

        url = urlparse(row)
        if not url.hostname:
            return row
        auth = ""
        if url.username:
            auth = f"{url.username}:***@"
        return f"{url.scheme}://{auth}{url.hostname}:{url.port}"

    @property
    def url(self):
        if len(self.proxy_list) == 0:
            return None
        row: str = self.proxy_list.popleft()
        self.proxy_list.append(row)
        proxy_url, _ = self._parse(row)
        return proxy_url

    def get(self) -> dict[str, Any] | None:
        if len(self.proxy_list) == 0:
            return None
        row = self.proxy_list.popleft()
        self.proxy_list.append(row)
        _, proxy = self._parse(row)
        return proxy

    async def test_and_get(self, times=5) -> dict[str, Any] | None:
        if len(self.proxy_list) == 0:
            return None
        for _ in range(times):
            row = self.proxy_list.popleft()
            self.proxy_list.append(row)
            try:
                proxy_url, proxy_config = self._parse(row)
                proxy = httpx.Proxy(proxy_url)
                async with httpx.AsyncClient(proxy=proxy, timeout=10) as client:
                    res = await client.get("https://www.google.com/generate_204")
                    if res.status_code != 204:
                        raise Exception("代理无效")

                return proxy_config
            except Exception as exc:
                print(f"代理测试失败: {self._mask(row)} -> {exc.__class__.__name__}: {exc}")

        raise Exception(f"未获取到可用的代理，重试{times}次")


proxy_pool = ProxyPool(Paths.PROXIES)
