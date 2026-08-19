# 数据库迁移指南

## 场景说明

从服务器迁移数据库到本地，包含以下步骤：
1. 在服务器上备份数据库
2. 将备份文件下载到本地
3. 在本地恢复数据库

## 方法一：使用命令行（推荐）

### 第一步：在服务器上备份数据库

SSH 连接到服务器，然后执行：

```bash
# 创建备份
docker exec wenqi-postgres pg_dump -U wenqi -d wenqi_fengkong | gzip > ~/wenqi_db_backup.sql.gz

# 查看备份文件
ls -lh ~/wenqi_db_backup.sql.gz
```

### 第二步：将备份文件下载到本地

在本地 PowerShell 执行：

```powershell
# 使用 scp 下载（需要服务器 SSH 端口开放）
scp user@your-server-ip:~/wenqi_db_backup.sql.gz .\backups\

# 或者如果服务器有 Web 服务，也可以用 wget/curl 下载
```

### 第三步：在本地恢复数据库

```powershell
# 先停止后端服务
docker compose stop backend

# 清空现有数据库
docker exec wenqi-postgres psql -U wenqi -d postgres -c "DROP DATABASE IF EXISTS wenqi_fengkong;"
docker exec wenqi-postgres psql -U wenqi -d postgres -c "CREATE DATABASE wenqi_fengkong;"

# 恢复数据
gunzip -c .\backups\wenqi_db_backup.sql.gz | docker exec -i wenqi-postgres psql -U wenqi -d wenqi_fengkong

# 重新启动服务
docker compose up -d

# 执行数据库迁移（确保表结构是最新的）
docker exec wenqi-backend alembic upgrade head
```

## 方法二：使用数据库连接工具

如果服务器开放了 PostgreSQL 端口（5432），可以使用以下工具：

### 工具推荐

1. **pgAdmin** (免费) - https://www.pgadmin.org/
2. **DBeaver** (免费) - https://dbeaver.io/
3. **Navicat** (商业) - https://www.navicat.com/

### 连接步骤

#### 服务器端配置

确保 PostgreSQL 监听外网访问：

```bash
# 查看 PostgreSQL 配置
docker exec wenqi-postgres cat /etc/postgresql/postgresql.conf | grep listen_addresses

# 通常需要修改 postgresql.conf：
# listen_addresses = '*'

# 修改 pg_hba.conf 允许外部访问：
# host all all 0.0.0.0/0 md5
```

#### 本地连接

1. 下载并安装 pgAdmin 或 DBeaver
2. 新建连接：
   - Host: 服务器公网 IP
   - Port: 5432
   - Database: wenqi_fengkong
   - Username: wenqi
   - Password: wenqi_secret（或 .env 中的密码）
3. 右键点击数据库 → Backup → 保存为 .sql.gz 文件
4. 在本地数据库执行 Restore

## 方法三：通过 API 导出（如果服务器还在运行）

如果服务器上的服务还在运行，可以通过后端 API 导出数据：

```powershell
# 导出用户数据（需要管理员权限）
Invoke-RestMethod -Uri "http://your-server:8080/api/v1/admin/users" -Headers @{
    "Authorization" = "Bearer YOUR_ADMIN_TOKEN"
} -OutFile "users_export.json"
```

但这种方法只导出 JSON，无法直接恢复为数据库。

## 注意事项

### ⚠️ 数据安全

1. 备份文件包含所有用户数据，**请勿公开泄露**
2. 备份文件中的密码哈希可以直接使用，无需重新加密
3. 建议备份后立即删除服务器上的备份文件

### ⚠️ 密码问题

- 从服务器导入的用户密码**保持不变**
- 但 JWT_SECRET_KEY 在本地是新的，可能导致之前的 token 失效
- 用户需要重新登录

### ⚠️ 外部 URL 问题

恢复后，以下配置可能需要更新：

```bash
# .env 文件
EXTERNAL_BASE_URL=http://localhost:8080
ALIPAY_NOTIFY_URL=http://localhost:8080/api/v1/orders/alipay/notify
```

## 快速命令参考

```powershell
# 备份命令（服务器上执行）
docker exec wenqi-postgres pg_dump -U wenqi -d wenqi_fengkong | gzip > ~/backup_$(date +%Y%m%d).sql.gz

# 恢复命令（本地执行）
docker compose stop backend
docker exec wenqi-postgres psql -U wenqi -d postgres -c "DROP DATABASE IF EXISTS wenqi_fengkong;"
docker exec wenqi-postgres psql -U wenqi -d postgres -c "CREATE DATABASE wenqi_fengkong;"
gunzip -c .\backups\backup_20240101.sql.gz | docker exec -i wenqi-postgres psql -U wenqi -d wenqi_fengkong
docker compose up -d
docker exec wenqi-backend alembic upgrade head
```
