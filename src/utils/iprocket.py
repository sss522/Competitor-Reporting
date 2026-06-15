from typing import Any
import httpx

from src.config import conf


class Iprocket:
    def __init__(
        self,
        pool_size: int,
        pool_type: str = "http",
        username=conf.IPROCKET_USERNAME,
        password=conf.IPROCKET_PASSWORD,
    ):
        self.api = "https://api.iprocket.io/api"
        self.username = username
        self.password = password
        self.client: httpx.AsyncClient | None = None

        self.pool: list[dict] = []
        self.pool_size = pool_size
        self.pool_type = pool_type

    async def __aenter__(self) -> "Iprocket":
        self.client = httpx.AsyncClient(
            params={
                "username": self.username,
                "password": self.password,
            }
        )
        return self

    async def __aexit__(self, *args):
        assert self.client is not None
        await self.client.aclose()

    async def get_proxy(self, type: str | None = None) -> dict[str, Any]:
        assert self.client is not None
        if type is None:
            type = self.pool_type
        res = await self.client.get(
            self.api,
            params={
                "cc": "ROW",
                "type": "-res-",
                "ips": 1,
                "proxyType": type,
                "responseType": "json",
            },
        )
        body: dict = res.json()
        if msg := body.get("msg"):
            raise Exception(msg)
        proxy: dict = body["final"][0]
        proxy["proxy_type"] = type
        return proxy

    async def get_proxies(self, num: int | None = None, type: str | None = None):
        assert self.client is not None
        if type is None:
            type = self.pool_type
        if num is None:
            num = self.pool_size
        res = await self.client.get(
            self.api,
            params={
                "cc": "ROW",
                "type": "-res-",
                "ips": num,
                "proxyType": type,
                "responseType": "json",
            },
        )
        body: dict = res.json()
        if msg := body.get("msg"):
            raise Exception(msg)
        result = []
        for proxy in body["final"]:
            proxy["proxy_type"] = type
            result.append(proxy)
        return result

    async def pop(self) -> dict[str, Any]:
        if len(self.pool) == 0:
            self.pool.extend(await self.get_proxies())
        return self.pool.pop()


if __name__ == "__main__":
    import asyncio

    async def main():
        async with Iprocket(5, "socks5") as ip:
            print(await ip.pop())

    asyncio.run(main())
