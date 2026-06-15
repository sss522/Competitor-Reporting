# Google 批量举报

基于 Playwright 的 Google Safe Browsing 批量举报工具，通过自动化浏览器操作向 [Google 钓鱼举报页面](https://safebrowsing.google.com/safebrowsing/report_phish/) 提交举报。

## 环境要求

- Python
- 比特浏览器

## 快速开始

Windows 下直接运行启动脚本：

```powershell
.\start.ps1
```

启动后会自动打开浏览器。

## 配置

在 `src/.env` 中设置环境变量：

| 变量 | 说明 | 默认值 |
|------|------|--------|
| `HOST` | 监听地址 | `127.0.0.1` |
| `PORT` | 监听端口 | `8000` |
| `BITBROWSER_API` | 比特浏览器API地址 | `http://127.0.0.1:54345` |

<br>

获取比特浏览器API地址的方法：
![获取比特浏览器API](./assets/ScreenShot_2026-05-28_161143_476.png)

<br>

在 `src/data/proxies.txt` 中加入代理，每行一个，格式：
```
schema://username:password@ip:port
```

## 项目结构

```
├── main.py                     # 入口，启动 uvicorn
├── pyproject.toml              # 项目配置与依赖
└── src/
    ├── __init__.py
    ├── app.py                  # FastAPI 应用，路由定义
    ├── config.py               # 配置管理（环境变量 / 路径）
    ├── database.py             # SQLite 数据库初始化与会话管理
    ├── models.py               # SQLAlchemy 数据模型（Task / TaskLog）
    ├── schema.py               # Pydantic 请求/响应模型
    ├── services.py             # 举报任务提交与执行核心逻辑
    ├── .env                    # 环境变量配置（不提交到版本控制）
    ├── .env.example            # 环境变量示例
    ├── templates/
    │   └── index.html          # Web 前端页面
    ├── static/
    │   ├── app.js              # 前端交互逻辑
    │   ├── style.css           # 样式（含暗色模式）
    │   └── wrappers.json       # 举报类别数据
    ├── data/
    │   ├── proxies.txt         # 本地代理列表（ip:port:user:pass 格式）
    │   └── data.db             # SQLite 数据库文件（运行时自动生成）
    └── utils/
        ├── __init__.py
        ├── context_manager.py  # Playwright 浏览器并发管理
        ├── iprocket.py         # IPRocket 代理 API 封装
        └── proxy_pool.py       # 本地代理池轮询
```

## API 接口

| 方法 | 路径 | 说明 |
|------|------|------|
| `GET` | `/` | 前端页面 |
| `GET` | `/api/categories` | 获取举报类别树 |
| `POST` | `/api/report` | 提交举报任务 |
| `GET` | `/api/tasks` | 任务列表（支持 `page` / `size` 分页） |
| `GET` | `/api/tasks/{id}` | 任务详情（含进度统计） |
| `GET` | `/api/tasks/{id}/logs` | 任务日志明细 |
| `POST` | `/api/tasks/{id}/cancel` | 取消任务 |

### 提交举报

```json
POST /api/report
{
  "category": "unsafe/social_engineering/bank_finance_phishing",
  "url": "https://example-phishing.com",
  "count": 5,
  "concurrency": 2,
  "details": "该网站仿冒银行页面，诱导用户输入账号密码"
}
```

## 开发

```bash
uv sync           # 安装含开发依赖
ruff check .      # 代码检查
ruff format .     # 代码格式化
ty check .        # 类型检查
```
