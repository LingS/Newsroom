# 多智能体新闻编辑部

四人协作项目（A 前端 / B 记者与编辑 Agent 及稿件版本 / C 后端骨架与工作流 / D 资料库、检索与核查），
分工与任务编号见 `docs/2代码与需求规格说明书分工安排.docx`，开发约定见 `AGENTS.md`。

本文件夹是集成后的完整工程：后端已包含 B、C、D 全部交付（主仓 `choppeer6/Newsroom` main 分支），
前端为 A 负责部分。

## 目录结构

| 路径 | 内容 |
| --- | --- |
| `backend/` | FastAPI 后端：Agent 编排（LangGraph）、任务工作流、稿件版本、事实核查与专项检查、资料库检索、注册登录与权限隔离、接口测试 |
| `frontend/` | Vue 3 + Vite + TypeScript 前端：欢迎页、登录注册、任务记录、发起任务、任务详情、稿件工作台、资料库 |
| `docs/` | 需求规格说明书、设计规格说明书、调研报告、测试报告与各成员分工安排（Word） |
| `preview/` | 界面视觉预览（SVG 背景与任务工作区历史记录预览） |
| `*.png` | 总体流程图与预期实现图，开发时以此为准 |

## 后端启动（Windows）

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

接口文档：http://127.0.0.1:8000/docs

配置固定从 `backend/.env` 读取，与后端启动时的当前目录无关，字段含义见 `backend/.env.example`。
首次启动会自动建表（`users`、`auth_sessions` 等）并使用 `backend/newspaper.db`。

## 前端启动

```powershell
cd frontend
npm install
npm run dev
```

打开 **http://localhost:5173**。不要用 `127.0.0.1:5173`：后端 `CORS_ORIGINS` 只放行 `http://localhost:5173`，
登录恢复 Cookie 是 `SameSite=Strict`，换主机名会导致登录失效或来源校验失败。

## 账号与权限

- 系统没有预置账号，**必须先注册**（用户名 3–64 位字母数字或 `. _ -`，密码 8–128 位）。
- 管理员不通过接口提权，需数据库维护者手工把 `users.role` 改为 `admin`。
- 任务按 `user_id` 隔离：普通用户只能看到并操作自己的任务，访问他人任务返回 404；
  管理员可查看全部，但不能修改他人任务（403）。资料库为团队共享。

## 接口约定

- 前缀 `/api/news`，统一响应 `{code, message, data, request_id}`，`code = 0` 表示成功。
- 业务请求带 `Authorization: Bearer <access_token>`，登录有效期 8 小时。
- 校验失败 `code = 1001`（`data.errors` 内含字段级原因），未登录 `1002`，重名 409，限流 429。

## 测试

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -q
```

## 注意

- `backend/.env` 含真实的 LLM 与搜索密钥，已被 `.gitignore` 忽略，**禁止提交**。
- `*.db`、`node_modules/`、`dist/`、`__pycache__/`、`.venv/` 均不提交。
