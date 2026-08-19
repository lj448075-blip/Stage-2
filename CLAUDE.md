# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## 项目概述

**文契风控** — 面向个人用户和小微企业的全自动智能合同审核平台。用户上传合同文件后，系统自动完成文本解析 → 风险识别 → 法条匹配 → 整改建议 → 审核报告的全流程，并提供合同模板库、版本对比、AI 法律咨询、数据看板、管理员后台等一站式功能。

> 需求文档：`docs/PRD-文契风控-产品需求文档.md`

**当前进度：阶段 0 完成（脚手架 + 数据库设计 + Docker 环境），阶段 1 完成（用户认证全流程）。下一阶段为阶段 2（合同上传与解析）。**

## 常用命令

所有命令在仓库根目录执行。

```bash
# 启动全部服务（postgres, redis, backend, frontend, nginx）
docker compose up -d

# 仅启动/重建后端
docker compose up -d --build backend

# 仅启动/重建前端
docker compose up -d --build frontend

# 查看日志
docker compose logs -f backend
docker compose logs -f frontend

# 数据库迁移
docker compose exec backend alembic upgrade head          # 执行迁移
docker compose exec backend alembic revision --autogenerate -m "描述"  # 生成迁移
docker compose exec backend alembic downgrade -1          # 回滚一步

# 进入容器 shell
docker compose exec backend /bin/bash
docker compose exec frontend /bin/sh

# 停止全部服务
docker compose down
```

**前端开发（本地运行，不使用 Docker）：**

```bash
cd frontend
npm install            # 安装依赖（首次）
npm run dev            # 启动 Vite 开发服务器 → http://localhost:5173
npm run build          # 类型检查 + 生产构建
```

**后端开发（本地运行，不使用 Docker）：** 确保 PostgreSQL 和 Redis 可用，修改 `.env` 中 `POSTGRES_HOST=localhost` 和 `REDIS_HOST=localhost`，然后：

```bash
cd backend
pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

访问：API 文档 `http://localhost:8000/api/docs`（DEBUG 模式下可用），Nginx 统一入口 `http://localhost:8080`。

## 技术栈

| 层级 | 技术 |
| :--- | :--- |
| 前端框架 | Vue 3 (Composition API + `<script setup>`) + Vite + TypeScript |
| UI 组件库 | Element Plus |
| 状态管理 | Pinia |
| 图表 | ECharts + vue-echarts |
| 文本 Diff | diff-match-patch |
| 后端框架 | FastAPI (Python ≥ 3.12) + Uvicorn |
| ORM | SQLAlchemy 2.0 (async) + Alembic |
| 数据库 | PostgreSQL 15 |
| 缓存 | Redis 7 |
| 认证 | PyJWT — Access Token 2h + Refresh Token 7d，支持密码重置专用 token (24h) |
| AI 引擎 | Dify 工作流 (审核) + Dify Chat API (法律咨询, SSE 流式) |
| OCR | PaddleOCR（封装层隔离，后续可替换商用 OCR） |
| 支付 | 支付宝沙箱 API |
| PDF 生成 | WeasyPrint (HTML → PDF) |
| 文档解析 | python-docx + PyMuPDF |
| 部署 | Docker Compose + Nginx 反向代理 |

## 架构约定

- **前后端分离**：前端 `frontend/src/`，后端 `backend/app/`
- **API 版本化**：路由统一在 `/api/v1/` 下
- **分层模式**：Router (`app/api/v1/`) → Service (`app/services/`) → Model (`app/models/`)
- **Service 依赖注入**：Service 对象在路由函数中按需创建，接收 `AsyncSession` 作为构造参数（如 `AuthService(db)`），不通过 FastAPI `Depends` 注入 service
- **第三方服务隔离**：Dify、支付宝、PaddleOCR、文件存储均通过 `app/services/` 下的封装层调用
- **配置与代码分离**：敏感信息通过 `.env` → `app/core/config.py` (Pydantic Settings) 注入

### 统一响应格式

所有 `/api/` 路径的 JSON 响应由 `response_envelope` 中间件自动包装：

```json
{"code": 0, "message": "ok", "data": <原始响应体>}
```

- `code`: 0 表示成功；异常时 `code` 对应 HTTP 状态码
- 前端 Axios 响应拦截器自动解包 `data` 字段，调用方直接拿到业务数据
- 注意：204 No Content、304 等无响应体的响应不会被包装

### 前端关键模式

- **Axios 实例** (`frontend/src/api/request.ts`)：baseURL 为 `/api/v1`，请求拦截器自动附加 `Authorization: Bearer <token>`，响应拦截器处理 401 → 自动用 refresh token 换新 access token → 重放请求。并发请求在刷新期间排队
- **Pinia Store**：auth store 使用 Composition API 风格 (`defineStore` + `setup` 函数)，管理 `user`、`initialized` 状态
- **路由守卫** (`router/index.ts`)：`meta.requiresAuth` 页面需登录，`meta.guest` 页面已登录用户自动跳转 dashboard。首次加载时通过 `auth.loadProfile()` 恢复会话
- **Vite 代理**：开发模式下 `/api` 请求代理到 `http://backend:8000`

### 后端关键模式

- **UUID 主键**：所有模型使用 `uuid4().hex`（32 字符无连字符）作为主键，通过 `TimestampMixin` 统一提供 `id`、`created_at`、`updated_at`
- **异步数据库会话**：通过 `get_db()` 依赖生成器提供，自动 commit/rollback；`core/database.py` 提供 `engine` + `async_session_factory` 供后台任务独立使用
- **Redis 连接池**：`core/redis.py` 提供 `get_redis_pool()` 全局单例；`api/deps.py` 提供 `get_redis()` 依赖；后台任务可直接使用 `get_redis_pool()` 创建客户端
- **JWT**：三类 token — `access` (2h)、`refresh` (7d)、`reset` (24h)，通过 `type` 字段区分
- **异常体系**：`AppException` → `NotFoundException` / `UnauthorizedException` / `ForbiddenException`，通过 `app_exception_handler` 统一转换为 `{"code": <status>, "message": "...", "data": null}` 格式
- **统一响应信封**：`app\schemas\response.py` 定义 `ApiResponse[T]`，HTTP 中间件自动将 `/api/` 下 JSON 响应包裹为 `{"code": 0, "message": "ok", "data": <原始体>}`；前端 Axios 响应拦截器自动解包 `data` 字段
- **Email 服务**：SMTP_HOST 为空时打印到控制台（开发模式），配置后通过 aiosmtplib 发送
- **文件存储**：`StorageService` 全静态方法，合同文件按 `{UPLOAD_DIR}/contracts/{user_id[:8]}/{contract_id}/v{version}_original.{ext}` 组织，分块流式写入
- **OCR 服务**：`OCRService` 模块级单例，PaddleOCR 懒加载；按文件类型分发 — python-docx (.docx) / PyMuPDF (.pdf，扫描件自动降级到 OCR) / PaddleOCR (图片)

### 前端目录约定

```
frontend/src/
├── api/           # Axios 实例 + 按模块拆分的 API 函数
├── assets/
│   └── styles/    # 共享 CSS (auth.css 等)
├── components/    # 公共组件 (common/ + business/ + contract/)
├── composables/   # 组合式函数 (useContractUpload 等)
├── layouts/       # 布局组件
├── router/        # 路由 + 守卫
├── stores/        # Pinia stores (auth, contract, review)
├── types/         # TypeScript 类型 (contract, subscription, review)
├── utils/         # 工具函数
└── views/         # 页面 (auth/dashboard/contract/profile/template/pricing/orders/payment/ai-chat/analytics/admin)
```

### 后端目录约定

```
backend/app/
├── api/v1/        # 路由层 (auth/users/contracts/reviews/templates/orders/ai_chat/analytics/admin/subscriptions/dev_upload)
├── api/deps.py    # 公共依赖 (get_db, get_redis, get_current_user)
├── core/          # config.py, security.py, exceptions.py, database.py, redis.py
├── models/        # SQLAlchemy ORM (10 张表)
├── schemas/       # Pydantic — auth.py, contract.py, response.py, review.py, order.py, chat.py, analytics.py, template.py, subscription.py
├── services/      # auth_service.py, contract_service.py, email_service.py, ocr_service.py, storage_service.py, dify_service.py, review_service.py, pdf_service.py, template_service.py, payment_service.py, chat_service.py, analytics_service.py
├── tasks/         # 后台异步任务 (parse_task.py, review_task.py)
├── middleware/     # 预留
└── utils/
```

## 数据库表（10 张，已通过 Alembic 迁移定义）

| 表名 | 说明 | 关键字段 |
| :--- | :--- | :--- |
| `users` | 用户 | email (唯一), password_hash, role (user/admin), login_attempts, locked_until |
| `contracts` | 合同 | user_id (FK), type, status, parsed_text, is_deleted (软删除), deleted_at |
| `contract_versions` | 合同版本 | contract_id (FK), version, file_path |
| `review_results` | 审核结果 | contract_id (FK), status, duration_seconds, overall_assessment |
| `risk_items` | 风险条目 | review_result_id (FK), risk_level (high/medium/low), risk_type, original_text, legal_basis, suggested_clause, user_status |
| `templates` | 合同模板 | name, category, file_path, usage_count |
| `orders` | 支付订单 | user_id (FK), order_no (唯一), plan_id, amount, alipay_trade_no |
| `subscriptions` | 订阅 | user_id (FK), plan_id, monthly_quota, monthly_used, quota_refresh_at |
| `chat_sessions` | AI 对话 | user_id (FK), contract_id (FK 可选), title |
| `chat_messages` | 对话消息 | session_id (FK), role (user/assistant), content, rating |

## 当前实现状态

### 已完成（阶段 0-8）

全栈后端 API 和全部前端页面已实现，覆盖以下模块：
- 用户认证、合同上传/解析/管理、AI 审核引擎（Dify）、PDF 报告（WeasyPrint）、合同模板库（10 个预置模板）、订阅+支付+订单管理（支付宝沙箱）、AI 法律咨询（SSE 流式）、个人数据看板、管理员后台。
- 前端完整覆盖：登录/注册/密码重置、首页仪表盘、合同上传/列表/详情/审核结果、模板库浏览/预览/一键审核、套餐选择/订单管理/支付结果、AI 法律咨询（SSE 流式）、数据看板、管理员后台（概览/用户/模板/订单/合同）。

## 开发阶段

| 阶段 | 内容 | 状态 |
| :--- | :--- | :--- |
| 0 | 技术选型、项目脚手架、数据库设计、Docker Compose 环境 | ✅ 完成 |
| 1 | 用户认证（注册/登录/密码重置/个人信息） | ✅ 完成 |
| 2 | 合同上传与解析（文件上传、PaddleOCR、额度校验） | ✅ 完成 |
| 3 | AI 审核引擎（Dify 工作流对接、风险结果解析） | ✅ 完成 |
| 4 | 审核结果展示与 PDF 报告 | ✅ 完成 |
| 5 | 合同管理（列表、版本管理、Diff 对比、回收站） | ✅ 完成 |
| 6 | 模板库 + 订阅支付（支付宝沙箱、订单管理、额度控制） | ✅ 完成 |
| 7 | AI 法律咨询（多轮对话、关联合同上下文） | ✅ 完成 |
| 8 | 数据看板 + 管理员后台 | ✅ 完成 |
| 9 | 全功能测试与性能优化 | ✅ 完成 |
| 10 | 上线部署 | 待开始 |

## 关键设计决策

- **Dify 替代直接调 LLM API**：开源可自托管，可视化工作流编排，模型可切换，降低 AI 集成门槛和成本
- **PaddleOCR + 封装层**：开源免费无调用限制，封装层预留切换接口，后续可替换阿里云等商用 OCR
- **双 Token 机制**：Access Token (2h) + Refresh Token (7d)，前端 Axios 拦截器自动无感刷新，并发请求排队
- **自然月额度刷新**：每月 1 日 00:00 自动重置，不结转
- **上传前额度校验**：避免无效消耗解析资源
- **软删除 + 回收站**：合同删除后 30 天冷静期，可恢复
- **UUID hex 主键**：所有实体使用 `uuid4().hex`（32 字符，无连字符），兼顾分布式友好和 URL 简洁

<!-- superpowers-zh:begin (do not edit between these markers) -->
# Superpowers-ZH 中文增强版

本项目已安装 superpowers-zh 技能框架（20 个 skills）。

## 核心规则

1. **收到任务时，先检查是否有匹配的 skill** — 哪怕只有 1% 的可能性也要检查
2. **设计先于编码** — 收到功能需求时，先用 brainstorming skill 做需求分析
3. **测试先于实现** — 写代码前先写测试（TDD）
4. **验证先于完成** — 声称完成前必须运行验证命令

## 可用 Skills

Skills 位于 `.claude/skills/` 目录，每个 skill 有独立的 `SKILL.md` 文件。

- **brainstorming**: 在任何创造性工作之前必须使用此技能——创建功能、构建组件、添加功能或修改行为。在实现之前先探索用户意图、需求和设计。
- **chinese-code-review**: 中文 review 沟通参考——话术模板、分级标注（必须修复/建议修改/仅供参考）、国内团队常见反模式应对。仅在用户显式 /chinese-code-review 时调用，不要根据上下文自动触发。
- **chinese-commit-conventions**: 中文 commit 与 changelog 配置参考——Conventional Commits 中文适配、commitlint/husky/commitizen 中文模板、conventional-changelog 中文配置。仅在用户显式 /chinese-commit-conventions 时调用，不要根据上下文自动触发。
- **chinese-documentation**: 中文文档排版参考——中英文空格、全半角标点、术语保留、链接格式、中文文案排版指北约定。仅在用户显式 /chinese-documentation 时调用，不要根据上下文自动触发。
- **chinese-git-workflow**: 国内 Git 平台配置参考——Gitee、Coding.net、极狐 GitLab、CNB 的 SSH/HTTPS/凭据/CI 接入差异与镜像同步配置。仅在用户显式 /chinese-git-workflow 时调用，不要根据上下文自动触发。
- **dispatching-parallel-agents**: 当面对 2 个以上可以独立进行、无共享状态或顺序依赖的任务时使用
- **executing-plans**: 当你有一份书面实现计划需要在单独的会话中执行，并设有审查检查点时使用
- **finishing-a-development-branch**: 当实现完成、所有测试通过、需要决定如何集成工作时使用——通过提供合并、PR 或清理等结构化选项来引导开发工作的收尾
- **mcp-builder**: MCP 服务器构建方法论 — 系统化构建生产级 MCP 工具，让 AI 助手连接外部能力
- **receiving-code-review**: 收到代码审查反馈后、实施建议之前使用，尤其当反馈不明确或技术上有疑问时——需要技术严谨性和验证，而非敷衍附和或盲目执行
- **requesting-code-review**: 完成任务、实现重要功能或合并前使用，用于验证工作成果是否符合要求
- **subagent-driven-development**: 当在当前会话中执行包含独立任务的实现计划时使用
- **systematic-debugging**: 遇到任何 bug、测试失败或异常行为时使用，在提出修复方案之前执行
- **test-driven-development**: 在实现任何功能或修复 bug 时使用，在编写实现代码之前
- **using-git-worktrees**: 当需要开始与当前工作区隔离的功能开发，或在执行实现计划之前使用——通过原生工具或 git worktree 回退机制确保隔离工作区存在
- **using-superpowers**: 在开始任何对话时使用——确立如何查找和使用技能，要求在任何响应（包括澄清性问题）之前调用 Skill 工具
- **verification-before-completion**: 在宣称工作完成、已修复或测试通过之前使用，在提交或创建 PR 之前——必须运行验证命令并确认输出后才能声称成功；始终用证据支撑断言
- **workflow-runner**: 在 Claude Code / OpenClaw / Cursor 中直接运行 agency-orchestrator YAML 工作流——无需 API key，使用当前会话的 LLM 作为执行引擎。当用户提供 .yaml 工作流文件或要求多角色协作完成任务时触发。
- **writing-plans**: 当你有规格说明或需求用于多步骤任务时使用，在动手写代码之前
- **writing-skills**: 当创建新技能、编辑现有技能或在部署前验证技能是否有效时使用

## 如何使用

当任务匹配某个 skill 时，使用 `Skill` 工具加载对应 skill 并严格遵循其流程。绝不要用 Read 工具读取 SKILL.md 文件。

如果你认为哪怕只有 1% 的可能性某个 skill 适用于你正在做的事情，你必须调用该 skill 检查。
<!-- superpowers-zh:end -->
