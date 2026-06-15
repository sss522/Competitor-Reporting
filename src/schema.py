import datetime
from pydantic import BaseModel, Field


class ReportRequest(BaseModel):
    category: str = Field(
        ...,
        description="举报类别 key 路径，如 unsafe/social_engineering/bank_finance_phishing",
    )
    url: str = Field(..., description="要举报的目标网址")
    count: int = Field(default=1, ge=1, le=1000, description="举报次数")
    concurrency: int = Field(default=1, ge=1, le=20, description="并发数量")
    retry_count: int = Field(default=3, ge=0, le=10, description="检测到失败提示后的重试次数")
    details: str = Field(default="", description="其他详细信息")


class TaskLogOut(BaseModel):
    id: int
    success: bool
    message: str
    count: int

    model_config = {"from_attributes": True}


class TaskOut(BaseModel):
    id: int
    category: str
    url: str
    total_count: int
    success_count: int
    failure_count: int
    concurrency: int
    details: str
    status: str
    created_at: datetime.datetime
    started_at: datetime.datetime | None
    completed_at: datetime.datetime | None

    model_config = {"from_attributes": True}


class TaskDetailOut(TaskOut):
    logs: list[TaskLogOut] = []


class TaskListOut(BaseModel):
    tasks: list[TaskOut]
    total: int
