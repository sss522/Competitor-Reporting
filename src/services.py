from src.utils.iprocket import Iprocket
import asyncio
import datetime
import random
from playwright.async_api import BrowserContext, ElementHandle
from sqlalchemy import delete
from cursory import generate_trajectory

from src.database import session_factory
from src.models import Task, TaskLog
from src.utils.bitbrowser import BitbrowserManager
from src.utils.proxy_pool import proxy_pool


class RepoteServices:
    _cancel_events: dict[int, asyncio.Event] = {}
    _runner_lock: asyncio.Lock | None = None

    @classmethod
    def _get_runner_lock(cls) -> asyncio.Lock:
        if cls._runner_lock is None:
            cls._runner_lock = asyncio.Lock()
        return cls._runner_lock

    @classmethod
    async def run_serialized(cls, runner):
        async with cls._get_runner_lock():
            await runner()

    @classmethod
    async def cancel(cls, task_id: int) -> bool:
        """取消任务。若任务尚未开始则直接标记为 cancelled，否则触发取消信号。"""
        async with session_factory() as session:
            task = await session.get(Task, task_id)
            if task is None or task.is_finished:
                return False
            if task.status == "queued":
                event = cls._cancel_events.get(task_id)
                if event:
                    event.set()
                task.status = "cancelled"
                task.completed_at = datetime.datetime.now()
                await session.commit()
                return True
        event = cls._cancel_events.get(task_id)
        if event:
            event.set()
            return True
        return False

    @staticmethod
    async def submit(
        category: str,
        actions: list[int],
        url: str,
        count: int,
        concurrency: int,
        details: str = "",
    ) -> int:
        """在数据库中创建任务记录，返回 task_id。"""
        async with session_factory() as session:
            task = Task(
                category=category,
                url=url,
                total_count=count,
                concurrency=concurrency,
                details=details,
                status="queued",
            )
            session.add(task)
            await session.commit()
            await session.refresh(task)
            return task.id

    @classmethod
    def runner(
        cls,
        task_id: int,
        actions: list[int],
        url: str,
        count: int,
        concurrency: int,
        retry_count: int,
        details: str,
    ):
        """返回一个协程，执行举报任务并将进度和日志写入数据库。"""

        async def run():
            cancel_event = asyncio.Event()
            cls._cancel_events[task_id] = cancel_event
            try:
                async with session_factory() as session:
                    task = await session.get(Task, task_id)
                    if task is None or task.is_finished:
                        return
                    task.status = "running"
                    task.started_at = datetime.datetime.now()
                    await session.commit()

                async with BitbrowserManager(
                    max_concurrency=concurrency,
                    proxy_pool=proxy_pool,
                ) as manager:
                    aggregated: dict[tuple[bool, str], int] = {}
                    success = 0
                    failure = 0
                    result_lock = asyncio.Lock()

                    async def record_result(ok: bool, msg: str):
                        nonlocal success, failure

                        async with result_lock:
                            if ok:
                                success += 1
                            else:
                                failure += 1

                            key = (ok, msg)
                            aggregated[key] = aggregated.get(key, 0) + 1

                            async with session_factory() as s:
                                await s.execute(delete(TaskLog).where(TaskLog.task_id == task_id))
                                for (ok, msg), cnt in aggregated.items():
                                    s.add(TaskLog(task_id=task_id, success=ok, message=msg, count=cnt))
                                task = await s.get(Task, task_id)
                                if task is not None:
                                    task.success_count = success
                                    task.failure_count = failure
                                await s.commit()

                    async def record_worker_error(exc: Exception):
                        msg = str(exc) or exc.__class__.__name__
                        await record_result(False, f"browser worker error: {msg}")

                    async def job(context: BrowserContext):
                        ok = False
                        msg = ""
                        try:
                            page = context.pages[0] if context.pages else await context.new_page()

                            for attempt in range(retry_count + 1):
                                try:
                                    await page.goto(
                                        "https://safebrowsing.google.com/safebrowsing/report_phish/",
                                        referer="https://www.google.com/",
                                    )
                                    await page.evaluate(
                                        "window.mousePos=[0,0];addEventListener('mousemove',e=>{window.mousePos=[e.x,e.y]})"
                                    )

                                    async def mouse_pos() -> tuple[float, float]:
                                        x, y = await page.evaluate("window.mousePos")
                                        return x, y

                                    async def randxy() -> tuple[float, float]:
                                        x, y = await page.evaluate("[Math.random()*innerWidth,Math.random()*innerHeight]")
                                        return x, y

                                    async def click(ele: ElementHandle, frequency: int = 60, timeout: float | None = None):
                                        await ele.scroll_into_view_if_needed(timeout=timeout)
                                        await ele.wait_for_element_state("visible", timeout=timeout)
                                        box = await ele.bounding_box()
                                        assert box is not None

                                        start = await mouse_pos()
                                        end = (
                                            box["x"] + box["width"] * random.uniform(0.1, 0.9),
                                            box["y"] + box["height"] * random.uniform(0.1, 0.9),
                                        )
                                        trajectory, timings = generate_trajectory(start, end, frequency)
                                        intervals = [b - a for a, b in zip(timings, timings[1:])]
                                        for point, delay in zip(trajectory[1:], intervals):
                                            await page.mouse.move(*point)
                                            await asyncio.sleep(delay / 1000)
                                        await page.mouse.click(*end)

                                    async def wait_for_elements(
                                        selector: str,
                                        min_count: int,
                                        label: str,
                                        timeout: float = 10,
                                    ) -> list[ElementHandle]:
                                        deadline = asyncio.get_running_loop().time() + timeout
                                        last_count = 0
                                        while asyncio.get_running_loop().time() < deadline:
                                            handles = await page.query_selector_all(selector)
                                            visible_handles = []
                                            for handle in handles:
                                                try:
                                                    if await handle.is_visible():
                                                        visible_handles.append(handle)
                                                except Exception:
                                                    pass
                                            last_count = len(visible_handles)
                                            if last_count >= min_count:
                                                return visible_handles
                                            await asyncio.sleep(0.1)
                                        raise Exception(f"{label}，当前找到 {last_count} 个")

                                    await page.mouse.move(*await randxy())

                                    for i, select in enumerate(actions):
                                        wrappers = await wait_for_elements(
                                            ".mat-mdc-text-field-wrapper",
                                            i + 1,
                                            f"未找到第 {i + 1} 级类别下拉框",
                                        )
                                        await click(wrappers[i])

                                        options = await wait_for_elements(
                                            "mat-option",
                                            select + 1,
                                            f"第 {i + 1} 级类别选项不存在",
                                        )
                                        await click(options[select])

                                    input_el = await page.query_selector("input:visible")
                                    textarea_el = await page.query_selector("textarea:visible")
                                    button_el = await page.query_selector("button:visible")
                                    if input_el is None:
                                        raise Exception("未找到网址输入框")
                                    if textarea_el is None:
                                        raise Exception("未找到详情输入框")
                                    if button_el is None:
                                        raise Exception("未找到提交按钮")
                                    await click(input_el)
                                    await page.keyboard.type(url)
                                    if details:
                                        await click(textarea_el)
                                        await page.keyboard.type(details)
                                    await click(button_el)
                                    await asyncio.sleep(5)

                                    result = page.locator("mat-card .success, mat-card .failure").first
                                    await result.wait_for(state="visible")
                                    if await page.locator("mat-card .success").count() > 0:
                                        ok = True
                                        msg = ""
                                        break
                                    if await page.locator("mat-card .failure").count() > 0:
                                        msg = f"检测到失败提示，已重试 {attempt} 次"
                                        if attempt < retry_count:
                                            continue
                                        break
                                    msg = "未检测到成功或失败提示"
                                    break
                                except Exception as exc:
                                    msg = str(exc) or exc.__class__.__name__
                                    if attempt < retry_count:
                                        continue
                                    msg = f"执行异常，已重试 {attempt} 次：{msg}"
                        except Exception as exc:
                            msg = str(exc) or exc.__class__.__name__

                        await record_result(ok, msg)

                    cancelled = await manager.run_task(job, count, cancel_event, record_worker_error)

                async with session_factory() as session:
                    task = await session.get(Task, task_id)
                    if task is not None:
                        task.status = "cancelled" if cancelled else "completed"
                        task.completed_at = datetime.datetime.now()
                    await session.commit()
            finally:
                cls._cancel_events.pop(task_id, None)

        return run
