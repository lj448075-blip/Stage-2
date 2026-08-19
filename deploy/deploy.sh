#!/bin/bash
# =============================================================================
#  文契风控 - 项目部署脚本
#  使用方法：bash deploy.sh
#  支持：首次部署 / 更新部署 / 停止 / 查看状态
# =============================================================================

set -e

# ---- 配置 ----
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"
COMPOSE_CMD="docker compose"

# 如果 docker compose 不可用，回退到 docker-compose
if ! $COMPOSE_CMD version &> /dev/null; then
    if command -v docker-compose &> /dev/null; then
        COMPOSE_CMD="docker-compose"
    else
        echo "❌ 错误：未找到 Docker Compose，请先运行 init-server.sh"
        exit 1
    fi
fi

# 颜色输出
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

print_ok()   { echo -e "${GREEN}  ✅ $1${NC}"; }
print_warn() { echo -e "${YELLOW}  ⚠️  $1${NC}"; }
print_err()  { echo -e "${RED}  ❌ $1${NC}"; }

# ---- 帮助信息 ----
show_help() {
    echo "用法: bash deploy.sh [命令]"
    echo ""
    echo "命令:"
    echo "  deploy    首次部署或重新部署（默认）"
    echo "  update    更新代码并重新构建（保留数据）"
    echo "  start     启动服务"
    echo "  stop      停止服务"
    echo "  restart   重启服务"
    echo "  status    查看服务状态"
    echo "  logs      查看日志"
    echo "  backup    备份数据库"
    echo "  clean     清理旧镜像和容器"
    echo ""
}

# ---- 前置检查 ----
check_env() {
    echo "📋 前置检查..."
    echo ""

    # 检查 .env 文件
    if [ ! -f "$PROJECT_DIR/.env" ]; then
        print_err ".env 文件不存在！"
        echo ""
        echo "  请先创建 .env 文件："
        echo "    cp $PROJECT_DIR/.env.example $PROJECT_DIR/.env"
        echo "    vi $PROJECT_DIR/.env"
        echo ""
        exit 1
    fi
    print_ok ".env 文件存在"

    # 检查关键配置
    source "$PROJECT_DIR/.env" 2>/dev/null || true

    if [ "$POSTGRES_PASSWORD" = "please_change_this_to_strong_password" ] || [ -z "$POSTGRES_PASSWORD" ]; then
        print_warn "数据库密码未修改，请编辑 .env 设置强密码"
    fi

    if [ "$JWT_SECRET_KEY" = "please_change_this_to_a_strong_random_secret_key" ] || [ -z "$JWT_SECRET_KEY" ]; then
        print_warn "JWT 密钥未修改，请编辑 .env 设置随机密钥"
        echo "  生成方式: python3 -c \"import secrets; print(secrets.token_hex(32))\""
    fi

    # 检查 Docker
    if ! command -v docker &> /dev/null; then
        print_err "Docker 未安装，请先运行 init-server.sh"
        exit 1
    fi
    print_ok "Docker $(docker --version | awk '{print $3}' | tr -d ',')"

    # 检查 Docker 服务
    if ! docker info &> /dev/null; then
        print_err "Docker 服务未运行，正在启动..."
        systemctl start docker
        sleep 2
    fi
    print_ok "Docker 服务运行中"

    # 检查 Docker Compose
    if ! $COMPOSE_CMD version &> /dev/null; then
        print_err "Docker Compose 未安装，请先运行 init-server.sh"
        exit 1
    fi
    print_ok "Docker Compose $($COMPOSE_CMD version --short 2>/dev/null || echo 'installed')"

    echo ""
}

# ---- 首次部署 ----
do_deploy() {
    check_env

    echo "=========================================="
    echo "  🚀 开始部署文契风控"
    echo "  $(date '+%Y-%m-%d %H:%M:%S')"
    echo "=========================================="
    echo ""

    cd "$PROJECT_DIR"

    # 确保上传目录存在
    mkdir -p uploads

    # 构建并启动（开发模式，先 HTTP）
    echo "[1/3] 构建 Docker 镜像..."
    $COMPOSE_CMD build --no-cache 2>&1 | tail -5
    print_ok "镜像构建完成"

    echo ""
    echo "[2/3] 启动服务..."
    $COMPOSE_CMD up -d
    print_ok "服务已启动"

    echo ""
    echo "[3/3] 等待数据库就绪并执行迁移..."
    # 等待后端容器启动并完成数据库迁移（start.sh 中已包含 alembic upgrade head）
    sleep 10
    $COMPOSE_CMD exec backend alembic upgrade head 2>/dev/null || \
        echo "  ℹ️  迁移已在容器启动时自动执行"
    print_ok "数据库迁移完成"

    echo ""
    show_status
    echo ""
    echo "=========================================="
    echo "  🎉 部署完成！"
    echo ""
    echo "  访问地址: http://<服务器公网IP>:8080"
    echo "  API 文档:  http://<服务器公网IP>:8080/api/docs"
    echo ""
    echo "  常用命令:"
    echo "    查看日志: docker compose logs -f"
    echo "    查看状态: bash deploy/deploy.sh status"
    echo "    停止服务: bash deploy/deploy.sh stop"
    echo "=========================================="
}

# ---- 更新部署 ----
do_update() {
    check_env

    echo "=========================================="
    echo "  🔄 更新部署"
    echo "  $(date '+%Y-%m-%d %H:%M:%S')"
    echo "=========================================="
    echo ""

    cd "$PROJECT_DIR"

    echo "[1/3] 拉取最新代码..."
    if [ -d ".git" ]; then
        git pull origin main || git pull
    else
        print_warn "非 Git 仓库，跳过代码拉取（请确保代码已手动更新）"
    fi

    echo ""
    echo "[2/3] 重新构建镜像..."
    $COMPOSE_CMD build 2>&1 | tail -5
    print_ok "镜像重新构建完成"

    echo ""
    echo "[3/3] 重启服务..."
    $COMPOSE_CMD up -d
    print_ok "服务已重启"

    echo ""
    echo "  ✅ 更新完成！"
}

# ---- 启动服务 ----
do_start() {
    cd "$PROJECT_DIR"
    $COMPOSE_CMD up -d
    print_ok "服务已启动"
    show_status
}

# ---- 停止服务 ----
do_stop() {
    cd "$PROJECT_DIR"
    $COMPOSE_CMD down
    print_ok "服务已停止"
}

# ---- 重启服务 ----
do_restart() {
    cd "$PROJECT_DIR"
    $COMPOSE_CMD restart
    print_ok "服务已重启"
    show_status
}

# ---- 查看状态 ----
show_status() {
    cd "$PROJECT_DIR"
    echo "📊 服务状态："
    echo "-------------------------------------------"
    $COMPOSE_CMD ps
    echo "-------------------------------------------"

    # 检查各服务健康状态
    echo ""
    echo "🔍 健康检查："
    SERVICES=("postgres" "redis" "backend" "frontend" "nginx")
    for svc in "${SERVICES[@]}"; do
        STATUS=$(docker inspect --format='{{.State.Status}}' "wenqi-$svc" 2>/dev/null || echo "not found")
        if [ "$STATUS" = "running" ]; then
            print_ok "$svc: 运行中"
        elif [ "$STATUS" = "not found" ]; then
            print_warn "$svc: 未创建"
        else
            print_err "$svc: $STATUS"
        fi
    done

    # 检查端口监听
    echo ""
    echo "🌐 端口监听："
    if ss -tlnp | grep -q ":80 "; then
        print_ok "80 端口 (HTTP) 已监听"
    else
        print_warn "80 端口未监听"
    fi
    if ss -tlnp | grep -q ":8080 "; then
        print_ok "8080 端口 (开发 Nginx) 已监听"
    fi
    if ss -tlnp | grep -q ":443 "; then
        print_ok "443 端口 (HTTPS) 已监听"
    fi
}

# ---- 查看日志 ----
do_logs() {
    cd "$PROJECT_DIR"
    $COMPOSE_CMD logs -f --tail=100
}

# ---- 备份数据库 ----
do_backup() {
    cd "$PROJECT_DIR"
    if [ -f "backup-db.sh" ]; then
        bash backup-db.sh
    else
        print_err "backup-db.sh 不存在"
    fi
}

# ---- 清理 ----
do_clean() {
    cd "$PROJECT_DIR"
    echo "🧹 清理未使用的 Docker 资源..."
    docker system prune -f
    $COMPOSE_CMD down --rmi local --volumes --remove-orphans 2>/dev/null || true
    print_ok "清理完成"
}

# ---- 主入口 ----
case "${1:-deploy}" in
    deploy)  do_deploy  ;;
    update)  do_update  ;;
    start)   do_start   ;;
    stop)    do_stop    ;;
    restart) do_restart ;;
    status)  show_status ;;
    logs)    do_logs    ;;
    backup)  do_backup  ;;
    clean)   do_clean   ;;
    -h|--help|help) show_help ;;
    *)
        echo "未知命令: $1"
        show_help
        exit 1
        ;;
esac
