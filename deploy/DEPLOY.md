# 文契风控 - 阿里云部署指南

## 部署架构

```
用户浏览器
    │
    ▼
┌─────────────────────────────────┐
│  阿里云 ECS (公网 IP)           │
│                                 │
│  ┌─────────────────────────┐   │
│  │  Nginx (:8080)          │   │  ← 反向代理
│  │    / → frontend:80       │   │
│  │    /api/ → backend:8000  │   │
│  └─────────────────────────┘   │
│                                 │
│  ┌──────────┐  ┌──────────┐    │
│  │ Frontend │  │ Backend  │    │
│  │ (Nginx)  │  │ (FastAPI)│    │
│  └──────────┘  └────┬─────┘    │
│                     │          │
│  ┌──────────┐  ┌────┴─────┐    │
│  │  Redis   │  │PostgreSQL│    │
│  └──────────┘  └──────────┘    │
└─────────────────────────────────┘
```

## 快速部署（3 步）

### 方式一：使用上传脚本（推荐，需要本地有 SSH）

在本地终端执行（Git Bash / WSL）：

```bash
# 1. 打包并上传到服务器
bash deploy/upload.sh <服务器公网IP>

# 2. SSH 登录服务器
ssh root@<服务器公网IP>

# 3. 在服务器上执行
cd /opt/wenqi
cp .env.example .env
vi .env                              # 编辑配置（见下方说明）
bash deploy/init-server.sh           # 首次初始化环境
bash deploy/deploy.sh                # 部署启动
```

### 方式二：手动上传

1. **本地打包**（排除 node_modules 等大文件）：
   ```bash
   tar -czf wenqi-deploy.tar.gz \
     --exclude='node_modules' --exclude='.git' --exclude='__pycache__' \
     --exclude='uploads' --exclude='.env' --exclude='frontend/dist' \
     --exclude='.claude' --exclude='.venv' --exclude='backups' \
     backend/ frontend/ nginx/ docs/ deploy/ \
     docker-compose.yml docker-compose.prod.yml .env.example \
     backup-db.sh CLAUDE.md README.md
   ```

2. **上传到服务器**（任选一种方式）：
   - `scp wenqi-deploy.tar.gz root@<公网IP>:/tmp/`
   - 使用阿里云控制台 → ECS → 远程连接 → 上传文件
   - 使用 FileZilla / WinSCP 等 SFTP 工具

3. **在服务器上解压并部署**：
   ```bash
   mkdir -p /opt/wenqi
   tar -xzf /tmp/wenqi-deploy.tar.gz -C /opt/wenqi --strip-components=1
   cd /opt/wenqi
   cp .env.example .env
   vi .env
   bash deploy/init-server.sh
   bash deploy/deploy.sh
   ```

## .env 配置说明

编辑 `/opt/wenqi/.env`，**必须修改**以下项：

| 配置项 | 说明 | 示例 |
|--------|------|------|
| `POSTGRES_PASSWORD` | 数据库密码（强密码） | `MyDb@2026!Secure` |
| `JWT_SECRET_KEY` | JWT 签名密钥（64位随机hex） | 用命令生成见下 |
| `FRONTEND_URL` | 前端访问地址 | `http://47.xx.xx.xx:8080` |
| `CORS_ORIGINS` | 允许的跨域源 | `["http://47.xx.xx.xx:8080"]` |
| `ALIPAY_NOTIFY_URL` | 支付宝回调地址 | `http://47.xx.xx.xx:8080/api/v1/orders/alipay/notify` |
| `EXTERNAL_BASE_URL` | 外部访问地址 | `http://47.xx.xx.xx:8080` |

生成 JWT 密钥：
```bash
python3 -c "import secrets; print(secrets.token_hex(32))"
```

## 阿里云安全组配置

在阿里云控制台 → ECS → 安全组，**放行以下端口**：

| 端口 | 协议 | 用途 |
|------|------|------|
| 22 | TCP | SSH 登录 |
| 8080 | TCP | HTTP 访问（开发模式） |
| 80 | TCP | HTTP 访问（生产模式） |
| 443 | TCP | HTTPS 访问（生产模式） |

## 部署管理命令

```bash
cd /opt/wenqi

# 查看服务状态
bash deploy/deploy.sh status

# 查看日志
bash deploy/deploy.sh logs

# 重启服务
bash deploy/deploy.sh restart

# 停止服务
bash deploy/deploy.sh stop

# 更新部署（代码更新后）
bash deploy/deploy.sh update

# 备份数据库
bash deploy/deploy.sh backup

# 清理旧镜像
bash deploy/deploy.sh clean
```

## 访问地址

部署成功后：
- **前端页面**: `http://<服务器公网IP>:8080`
- **API 文档**: `http://<服务器公网IP>:8080/api/docs`

## 常见问题

### 1. 端口无法访问
- 检查阿里云安全组是否放行了 8080 端口
- 检查服务器防火墙：`firewall-cmd --list-ports`
- 检查容器状态：`docker compose ps`

### 2. 后端启动失败
- 查看日志：`docker compose logs backend`
- 常见原因：`.env` 配置错误、数据库未就绪

### 3. 前端空白页
- 检查 Nginx 日志：`docker compose logs nginx`
- 确认 frontend 容器正常运行

### 4. 数据库连接失败
- 确认 postgres 容器健康：`docker compose ps`
- 检查密码配置是否一致

## 后续：配置 HTTPS（可选）

有域名后，可启用 HTTPS：
1. 将域名 A 记录指向服务器公网 IP
2. 修改 `.env` 中所有 `http://` 为 `https://`，`YOUR_SERVER_IP` 为域名
3. 使用生产模式部署：
   ```bash
   docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d --build
   ```
4. 申请 Let's Encrypt 证书（需额外配置 certbot）
