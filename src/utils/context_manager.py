import asyncio
import traceback
from collections.abc import Callable, Coroutine
from typing import Any

from playwright.async_api import Browser, BrowserContext
from playwright.async_api._context_manager import PlaywrightContextManager
from playwright_stealth.context_managers import AsyncWrappingContextManager

from .proxy_pool import ProxyPool


class ContextManager:
    def __init__(
        self,
        ctx: PlaywrightContextManager | AsyncWrappingContextManager,
        *,
        max_concurrency: int = 10,
        proxy_pool: ProxyPool | None = None,
        **browser_options,
    ):
        self.ctx = ctx
        self.max_concurrency = max_concurrency
        self.proxy_pool = proxy_pool

        self._browser: Browser | None = None
        self._browser_options = browser_options
        self._queue = asyncio.Queue[Callable[[Browser | BrowserContext], Coroutine]](max_concurrency)
        self._workers = []

    async def __aenter__(self) -> "ContextManager":
        options: dict[str, Any] = {
            "headless": False,
            "channel": "chrome",
        }
        options.update(self._browser_options)
        self._browser = await (await self.ctx.__aenter__()).chromium.launch(**options)
        self._workers = [asyncio.create_task(self._worker()) for _ in range(self.max_concurrency)]
        return self

    async def __aexit__(self, *exc):
        for worker in self._workers:
            worker.cancel()
        if self._workers:
            await asyncio.gather(*self._workers, return_exceptions=True)
        await self.ctx.__aexit__(*exc)

    async def _worker(self):
        assert self._browser is not None
        try:
            while True:
                func = await self._queue.get()
                context = None
                proxy = None
                try:
                    if self.proxy_pool:
                        proxy = self.proxy_pool.get()
                    context = await self._browser.new_context(proxy=proxy)
                    await func(context)
                except Exception:
                    print("\033[31m%s\033[0m" % traceback.format_exc(chain=False), end="")
                finally:
                    if context:
                        await context.close()
                    self._queue.task_done()
        except asyncio.CancelledError:
            pass

    async def run_task(
        self,
        func: Callable[[Browser | BrowserContext], Coroutine],
        times: int,
        cancel_event: asyncio.Event | None = None,
    ) -> bool:
        """提交任务到队列并等待完成。返回 True 表示被取消。"""
        cancelled = False
        for _ in range(times):
            if cancel_event and cancel_event.is_set():
                cancelled = True
                break
            await self._queue.put(func)

        if not cancelled:
            while True:
                if cancel_event and cancel_event.is_set():
                    cancelled = True
                    break
                try:
                    await asyncio.wait_for(self._queue.join(), timeout=1.0)
                    break
                except asyncio.TimeoutError:
                    continue

        if cancelled:
            while not self._queue.empty():
                try:
                    self._queue.get_nowait()
                    self._queue.task_done()
                except asyncio.QueueEmpty:
                    break

        return cancelled
