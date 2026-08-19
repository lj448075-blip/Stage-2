#!/bin/bash
# =============================================================================
#  文契风控 - 服务器环境初始化脚本
#  在阿里云 ECS 上首次部署前运行此脚本
#  使用方法：bash init-server.sh
# =============================================================================

set -e

echo "=========================================="
echo "  文契风控 - 服务器环境初始化"
echo "  $(date '+%Y-%m-%d %H:%M:%S')"
echo "=========================================="
echo ""

# ---- 1. 系统更新 ----
echo "[1/6] 更新系统软件包..."
dnf update -y --quiet 2>/dev/null || yum update -y --quiet 2>/dev/null || echo "  ⚠️  系统更新跳过（可能需要手动处理）"
echo "  ✅ 系统更新完成"

# ---- 2. 检查并安装 Docker ----
echo ""
echo "[2/6] 检查 Docker..."
if command -v docker &> /dev/null; then
    DOCKER_VERSION=$(docker --version | awk '{print $3}' | tr -d ',')
    echo "  ✅ Docker 已安装: $DOCKER_VERSION"
else
    echo "  ⚠️  Docker 未安装，正在安装..."
    dnf install -y dnf-plugins-core
    dnf config-manager --add-repo https://download.docker.com/linux/centos/docker-ce.repo
    dnf install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
    systemctl enable docker
    systemctl start docker
    echo "  ✅ Docker 安装完成"
fi

# ---- 3. 检查 Docker Compose ----
echo ""
echo "[3/6] 检查 Docker Compose..."
if docker compose version &> /dev/null; then
    COMPOSE_VERSION=$(docker compose version --short)
    echo "  ✅ Docker Compose 已安装: $COMPOSE_VERSION"
elif command -v docker-compose &> /dev/null; then
    COMPOSE_VERSION=$(docker-compose --version | awk '{print $4}' | tr -d ',')
    echo "  ✅ Docker Compose (standalone) 已安装: $COMPOSE_VERSION"
    # 创建别名
    echo '  ℹ️  检测到 standalone 版本，后续脚本将使用 docker-compose 命令'
else
    echo "  ⚠️  Docker Compose 未安装，正在安装..."
    dnf install -y docker-compose-plugin
    echo "  ✅ Docker Compose 安装完成"
fi

# ---- 4. 配置防火墙 ----
echo ""
echo "[4/6] 配置防火墙..."
if command -v firewall-cmd &> /dev/null; then
    if systemctl is-active --quiet firewalld; then
        echo "  firewalld 正在运行，开放必要端口..."
        firewall-cmd --permanent --add-port=80/tcp    # HTTP
        firewall-cmd --permanent --add-port=443/tcp   # HTTPS
        firewall-cmd --reload
        echo "  ✅ 防火墙已开放 80/443 端口"
    else
        echo "  ℹ️  firewalld 未运行，跳过防火墙配置"
    fi
else
    echo "  ℹ️  firewalld 未安装，跳过防火墙配置"
fi

# ---- 5. 创建项目目录 ----
echo ""
echo "[5/6] 创建项目目录..."
PROJECT_DIR="/opt/wenqi"
mkdir -p "$PROJECT_DIR"
echo "  ✅ 项目目录: $PROJECT_DIR"

# ---- 6. 优化系统参数 ----
echo ""
echo "[6/6] 优化系统参数..."
# 增加文件描述符限制
if ! grep -q "fs.file-max" /etc/sysctl.conf 2>/dev/null; then
    cat >> /etc/sysctl.conf << 'EOF'
# Docker / 应用优化
fs.file-max = 65535
net.core.somaxconn = 4096
net.ipv4.tcp_max_syn_backlog = 4096
EOF
    sysctl -p > /dev/null 2>&1
    echo "  ✅ 系统参数已优化"
else
    echo "  ℹ️  系统参数已存在，跳过"
fi

# ---- 完成 ----
echo ""
echo "=========================================="
echo "  ✅ 服务器环境初始化完成！"
echo ""
echo "  下一步："
echo "  1. 将项目文件上传到 $PROJECT_DIR/"
echo "  2. cd $PROJECT_DIR"
echo "  3. cp .env.example .env  &&  vi .env   # 编辑配置"
echo "  4. bash deploy.sh                         # 部署启动"
echo "=========================================="
echo ""
