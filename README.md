# 文契风控

文契风控是一个面向个人用户和小微企业的智能合同审核平台。用户上传合同文件后，系统会完成合同文本解析、风险识别、法条匹配、整改建议和审核报告生成，并提供合同模板库、版本管理、AI 法律咨询、个人数据看板和管理员后台等功能。

## 功能概览

- 用户认证：注册、登录、刷新令牌、密码重置、个人资料管理。
- 合同管理：合同上传、解析、列表、详情、版本管理、软删除与恢复。
- 智能审核：通过 Dify 工作流生成风险项、法律依据、修改建议和整体评估。
- 审核报告：展示审核结果，并支持 PDF 报告生成。
- 模板库：内置合同模板，支持浏览、预览和基于模板发起审核。
- 订阅支付：套餐选择、订单管理、支付宝支付回调、自然月额度控制。
- AI 法律咨询：支持 SSE 流式回复，可关联合同上下文进行多轮对话。
- 数据看板：展示用户合同、风险、审核和使用统计。
- 管理后台：管理用户、合同、模板、订单和平台概览数据。

## 技术栈

| 层级 | 技术 |
| --- | --- |
| 前端 | Vue 3、Vite、TypeScript、Element Plus、Pinia、Vue Router |
| 可视化 | ECharts、vue-echarts |
| 富文本 / 文本处理 | Tiptap、diff-match-patch、vue-pdf-embed |
| 后端 | FastAPI、Uvicorn、SQLAlchemy 2.0 async、Alembic |
| 数据存储 | PostgreSQL 15、Redis 7 |
| 文档解析 | python-docx、PyMuPDF，扫描件/图片可接入 PaddleOCR |
| AI 服务 | Dify Workflow / Chat API |
| 支付 | 支付宝开放平台 / 沙箱 |
| PDF | WeasyPrint |
| 部署 | Docker Compose、Nginx 反向代理 |

## 目录结构

```text
.
├── backend/                 # FastAPI 后端服务
│   ├── app/
│   │   ├── api/v1/          # API 路由
│   │   ├── core/            # 配置、数据库、Redis、安全、异常
│   │   ├── middleware/      # 限流等中间件
│   │   ├── models/          # SQLAlchemy ORM 模型
│   │   ├── schemas/         # Pydantic Schema
│   │   ├── services/        # 业务服务和第三方服务封装
│   │   └── tasks/           # 后台异步任务
│   ├── alembic/             # 数据库迁移
│   └── requirements.txt
├── frontend/                # Vue 前端应用
│   ├── src/
│   │   ├── api/             # Axios 实例和模块化 API
│   │   ├── components/      # 公共组件和业务组件
│   │   ├── composables/     # 组合式函数
│   │   ├── layouts/         # 前台/后台布局
│   │   ├── router/          # 路由和权限守卫
│   │   ├── stores/          # Pinia 状态管理
│   │   ├── types/           # TypeScript 类型
│   │   └── views/           # 页面
│   └── package.json
├── nginx/                   # Nginx 反向代理配置
├── deploy/                  # 服务器部署脚本和说明
├── docs/                    # 数据库迁移、Dify 工作流等文档
├── scripts/                 # 数据库备份与恢复脚本
├── docker-compose.yml
├── docker-compose.prod.yml
└── .env.example
```

## 快速启动

### 1. 准备环境变量

复制环境变量模板：

```bash
cp .env.example .env
```

至少需要检查并修改：

- `POSTGRES_PASSWORD`：数据库密码。
- `JWT_SECRET_KEY`：JWT 签名密钥，建议使用 `python -c "import secrets; print(secrets.token_hex(32))"` 生成。
- `FRONTEND_URL`、`CORS_ORIGINS`、`EXTERNAL_BASE_URL`：按本地或部署地址配置。
- `DIFY_API_KEY`：不配置时，相关 AI 能力会按服务实现回退到模拟或空配置逻辑。
- `ALIPAY_*`：需要真实支付或沙箱支付时配置。

### 2. 使用 Docker 启动全栈服务

```bash
docker compose up -d --build
```

启动后访问：

- 前端入口：http://localhost:8080
- 健康检查：http://localhost:8080/api/health
- API 文档：http://localhost:8080/api/docs（需后端 DEBUG 模式开启）

常用命令：

```bash
docker compose ps
docker compose logs -f backend
docker compose logs -f frontend
docker compose down
```

### 3. 数据库迁移

```bash
docker compose exec backend alembic upgrade head
```

生成新迁移：

```bash
docker compose exec backend alembic revision --autogenerate -m "描述"
```

## 本地开发

### 前端

```bash
cd frontend
npm install
npm run dev
```

默认开发地址为 http://localhost:5173。开发模式下，Vite 会将 `/api` 请求代理到后端。

构建检查：

```bash
npm run build
```

### 后端

本地运行后端前，需要确保 PostgreSQL 和 Redis 可用，并将 `.env` 中的 `POSTGRES_HOST`、`REDIS_HOST` 改为本地可访问地址。

```bash
cd backend
pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

后端健康检查：

```bash
curl http://localhost:8000/api/health
```

## 后端架构约定

- API 路由统一挂载在 `/api/v1` 下，健康检查位于 `/api/health`。
- 采用 Router → Service → Model 的分层结构。
- Service 在路由函数中按需创建，并接收 `AsyncSession`，例如 `AuthService(db)`。
- 第三方服务通过 `app/services/` 封装，避免路由层直接调用外部系统。
- 配置统一由 `.env` 注入到 `app/core/config.py`。
- 所有模型使用 32 位 `uuid4().hex` 字符串作为主键。
- `/api/` 下 JSON 成功响应会被中间件包装为：

```json
{"code": 0, "message": "ok", "data": {}}
```

异常响应保持统一结构：

```json
{"code": 400, "message": "错误信息", "data": null}
```

## 前端架构约定

- API 请求集中在 `frontend/src/api/`，Axios 实例位于 `frontend/src/api/request.ts`。
- Axios 请求拦截器自动附加 `Authorization: Bearer <token>`。
- 响应拦截器会自动解包后端统一响应中的 `data` 字段。
- 401 响应会触发 refresh token 换取新 access token，并重放队列中的请求。
- 路由通过 `meta.requiresAuth`、`meta.requiresAdmin`、`meta.guest` 控制访问权限。
- 登录态由 Pinia auth store 维护，首次加载时通过 `loadProfile()` 恢复会话。

## 主要 API 模块

| 前缀 | 模块 |
| --- | --- |
| `/api/v1/auth` | 注册、登录、刷新令牌、密码重置 |
| `/api/v1/users` | 用户资料 |
| `/api/v1/contracts` | 合同上传、解析、管理、版本和文件访问 |
| `/api/v1/reviews` | 合同审核和审核结果 |
| `/api/v1/templates` | 合同模板 |
| `/api/v1/orders` | 订单与支付宝支付 |
| `/api/v1/subscriptions` | 订阅和额度 |
| `/api/v1/ai-chat` | AI 法律咨询 |
| `/api/v1/analytics` | 数据看板 |
| `/api/v1/admin` | 管理员后台 |

## 部署

部署脚本和服务器操作说明位于 `deploy/`：

- `deploy/DEPLOY.md`：阿里云 ECS 部署指南。
- `deploy/upload.sh`：打包并上传项目到服务器。
- `deploy/init-server.sh`：初始化服务器环境。
- `deploy/deploy.sh`：部署、更新、查看日志、备份和清理。

生产模式可使用：

```bash
docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d --build
```

生产环境会通过 Nginx 统一暴露 80 端口，不直接暴露 PostgreSQL、Redis 和后端端口。

## 备份与恢复

项目提供数据库备份与恢复脚本：

```bash
bash scripts/backup-db.sh
bash scripts/restore-db.sh <备份文件>
```

备份文件默认存放在 `backups/` 目录。

## 开发注意事项

- 不要提交真实 `.env`、私钥、支付宝密钥、Dify API Key 或数据库密码。
- 合同原始文件需要通过认证接口访问，不应直接暴露静态目录。
- 修改数据库模型后，需要同步生成并检查 Alembic 迁移。
- 修改后端响应结构时，需要同步检查前端 Axios 解包逻辑。
- 修改认证逻辑时，需要重点验证 access token、refresh token 和并发刷新队列。
- 修改上传、OCR、Dify、支付等外部集成时，建议保留模拟或降级路径，方便本地开发和演示。

## 相关文档

- `CLAUDE.md`：项目协作约定、架构细节和阶段说明。
- `docs/database-migration.md`：数据库迁移说明。
- `docs/dify-ai-contract-review-workflow.yml`：Dify 合同审核工作流配置。
- `deploy/DEPLOY.md`：服务器部署指南。
