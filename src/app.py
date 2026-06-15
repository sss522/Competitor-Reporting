import json
from contextlib import asynccontextmanager

from fastapi import FastAPI, BackgroundTasks, Depends, Query, HTTPException
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from .config import Paths
from .database import init_db, get_session
from .models import Task, TaskLog
from .schema import ReportRequest, TaskDetailOut, TaskListOut, TaskLogOut, TaskOut
from .services import RepoteServices


@asynccontextmanager
async def lifespan(app: FastAPI):
    Paths.DATA.mkdir(parents=True, exist_ok=True)
    await init_db()
    yield


app = FastAPI(lifespan=lifespan)

STATIC = Paths.BASE / "static"

with open(STATIC / "wrappers.json", encoding="utf-8") as f:
    categories = json.load(f)

app.mount("/static", StaticFiles(directory=str(STATIC)), name="static")


@app.get("/", response_class=HTMLResponse)
async def index():
    with open(Paths.BASE / "templates" / "index.html", encoding="utf-8") as f:
        return f.read()


@app.get("/api/categories")
async def get_categories():
    return categories


@app.post("/api/report")
async def submit_report(body: ReportRequest, background_tasks: BackgroundTasks):
    indices = []
    node = categories
    for key in body.category.split("/"):
        if key not in node:
            raise HTTPException(status_code=400, detail="举报类别不存在")
        idx = list(node.keys()).index(key)
        indices.append(idx)
        node = node[key]["children"] or {}

    task_id = await RepoteServices.submit(
        category=body.category,
        actions=indices,
        url=body.url,
        count=body.count,
        concurrency=body.concurrency,
        details=body.details,
    )

    runner = RepoteServices.runner(
        task_id=task_id,
        actions=indices,
        url=body.url,
        count=body.count,
        concurrency=body.concurrency,
        retry_count=body.retry_count,
        details=body.details,
    )
    background_tasks.add_task(RepoteServices.run_serialized, runner)

    return {"detail": "任务提交成功", "task_id": task_id}


@app.get("/api/tasks", response_model=TaskListOut)
async def list_tasks(
    page: int = Query(default=1, ge=1),
    size: int = Query(default=20, ge=1, le=100),
    session: AsyncSession = Depends(get_session),
):
    cnt = (await session.execute(select(func.count(Task.id)))).scalar()
    rows = (
        (await session.execute(
            select(Task)
            .order_by(Task.id.desc())
            .offset((page - 1) * size)
            .limit(size)
        ))
        .scalars()
        .all()
    )  # fmt: skip
    return TaskListOut(tasks=[TaskOut.model_validate(r) for r in rows], total=cnt or 0)


@app.get("/api/tasks/{task_id}", response_model=TaskDetailOut)
async def get_task(
    task_id: int,
    session: AsyncSession = Depends(get_session),
):
    result = await session.execute(
        select(Task)
        .options(selectinload(Task.logs))
        .where(Task.id == task_id)
    )  # fmt: skip
    task = result.scalar()
    if task is None:
        return JSONResponse({"detail": "任务不存在"}, status_code=404)
    return task


@app.get("/api/tasks/{task_id}/logs", response_model=list[TaskLogOut])
async def get_task_logs(
    task_id: int,
    session: AsyncSession = Depends(get_session),
):
    logs = (
        (await session.execute(
            select(TaskLog)
            .where(TaskLog.task_id == task_id)
            .order_by(TaskLog.id)
        ))
        .scalars()
        .all()
    )  # fmt: skip
    return list(logs)


@app.post("/api/tasks/{task_id}/cancel")
async def cancel_task(task_id: int):
    cancelled = await RepoteServices.cancel(task_id)
    if not cancelled:
        return JSONResponse({"detail": "任务不存在或已结束"}, status_code=400)
    return {"detail": "任务已取消"}
