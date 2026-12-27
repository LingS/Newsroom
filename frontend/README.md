# Newsroom Frontend

Vue 3 + Vite + TypeScript 前端，提供欢迎页、登录注册、任务记录、发起任务、任务详情、稿件工作台和资料库。

## 本地运行

```powershell
cd frontend
npm.cmd install
npm.cmd run dev
```

默认访问 `http://localhost:5173`。后端应先在 `backend` 目录启动，前端通过 Vite 代理访问 `/api/news`。

## 构建

```powershell
npm.cmd run build
```

## 主要路由

- `/`：系统入口页
- `/login`、`/register`：登录与注册
- `/tasks`：历史任务列表
- `/tasks/new`：发起采编任务
- `/tasks/:taskId`：任务详情
- `/tasks/:taskId/article`：稿件工作台
- `/materials`：资料库

## 导出说明

- 稿件工作台支持 Markdown（`.md`）、纯文本（`.txt`）、Word 文档（`.docx`）和稿件 ZIP 打包导出。
- 任务详情页的“导出交付材料”使用独立的交付导出接口，导出服务端生成的交付材料包；它不等同于稿件工作台的稿件导出。

认证令牌只保存在当前页面内存中，服务端会话通过 HttpOnly Cookie 恢复。
