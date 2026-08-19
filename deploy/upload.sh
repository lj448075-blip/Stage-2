#!/bin/bash
# =============================================================================
#  文契风控 - 本地打包 + 上传到服务器
#  在本地 Windows (PowerShell) 或 WSL/Git Bash 中运行
#  使用方法：bash deploy/upload.sh <服务器公网IP> [SSH端口] [用户名]
#  示例：    bash deploy/upload.sh YOUR_SERVER_IP 22 root
# =============================================================================

set -e

SERVER_IP="${1:?用法: bash deploy/upload.sh <服务器公网IP> [SSH端口] [用户名]}"
SSH_PORT="${2:-22}"
SSH_USER="${3:-root}"
REMOTE_DIR="/opt/wenqi"
TIMESTAMP=$(date '+%Y%m%d_%H%M%S')
ARCHIVE_NAME="wenqi-deploy-${TIMESTAMP}.tar.gz"

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"

echo "=========================================="
echo "  文契风控 - 打包上传"
echo "  $(date '+%Y-%m-%d %H:%M:%S')"
echo "=========================================="
echo ""

cd "$PROJECT_DIR"

# ---- 1. 打包项目文件 ----
echo "[1/3] 打包项目文件..."
echo "  排除: node_modules, .git, __pycache__, uploads, .env, dist..."

tar -czf "/tmp/$ARCHIVE_NAME" \
    --exclude='node_modules' \
    --exclude='.git' \
    --exclude='__pycache__' \
    --exclude='uploads' \
    --exclude='.env' \
    --exclude='frontend/dist' \
    --exclude='.claude' \
    --exclude='*.pyc' \
    --exclude='.venv' \
    --exclude='venv' \
    --exclude='backups' \
    --exclude='.vscode' \
    backend/ \
    frontend/ \
    nginx/ \
    docs/ \
    deploy/ \
    docker-compose.yml \
    docker-compose.prod.yml \
    .env.example \
    .gitignore \
    backup-db.sh \
    CLAUDE.md \
    README.md

FILE_SIZE=$(du -h "/tmp/$ARCHIVE_NAME" | cut -f1)
echo "  ✅ 打包完成: $ARCHIVE_NAME ($FILE_SIZE)"

# ---- 2. 上传到服务器 ----
echo ""
echo "[2/3] 上传到服务器 ${SSH_USER}@${SERVER_IP}:${SSH_PORT}..."

# 检查 ssh 命令是否可用
if ! command -v ssh &> /dev/null; then
    echo "  ❌ ssh 命令不可用，请使用手动上传方式"
    echo ""
    echo "  手动上传步骤："
    echo "  1. 使用 scp / sftp / 阿里云控制台 上传 /tmp/$ARCHIVE_NAME 到服务器"
    echo "  2. 在服务器上执行："
    echo "     mkdir -p $REMOTE_DIR"
    echo "     tar -xzf $ARCHIVE_NAME -C $REMOTE_DIR --strip-components=1"
    echo "     cd $REMOTE_DIR"
    echo "     cp .env.example .env && vi .env"
    echo "     bash deploy/init-server.sh"
    echo "     bash deploy/deploy.sh"
    exit 1
fi

# 上传文件
scp -P "$SSH_PORT" "/tmp/$ARCHIVE_NAME" "${SSH_USER}@${SERVER_IP}:/tmp/$ARCHIVE_NAME"
echo "  ✅ 文件已上传"

# ---- 3. 在服务器上解压 ----
echo ""
echo "[3/3] 在服务器上解压..."
ssh -p "$SSH_PORT" "${SSH_USER}@${SERVER_IP}" << REMOTE_SCRIPT
set -e
echo "  创建目录 $REMOTE_DIR..."
mkdir -p $REMOTE_DIR
echo "  解压文件..."
tar -xzf /tmp/$ARCHIVE_NAME -C $REMOTE_DIR --strip-components=1
echo "  清理临时文件..."
rm -f /tmp/$ARCHIVE_NAME
echo "  ✅ 解压完成"
echo ""
echo "  文件列表："
ls -la $REMOTE_DIR/
REMOTE_SCRIPT

echo ""
echo "=========================================="
echo "  ✅ 上传完成！"
echo ""
echo "  下一步，SSH 登录服务器后执行："
echo "  ----------------------------------------"
echo "  ssh ${SSH_USER}@${SERVER_IP}"
echo "  cd $REMOTE_DIR"
echo "  cp .env.example .env"
echo "  vi .env                              # 编辑配置"
echo "  bash deploy/init-server.sh           # 初始化环境（首次）"
echo "  bash deploy/deploy.sh                # 部署启动"
echo "  ----------------------------------------"
echo ""
echo "  后续更新只需："
echo "  bash deploy/upload.sh ${SERVER_IP} ${SSH_PORT} ${SSH_USER}"
echo "  # 然后在服务器执行: bash deploy/deploy.sh update"
echo "=========================================="
echo ""

# 清理本地临时文件
rm -f "/tmp/$ARCHIVE_NAME"
