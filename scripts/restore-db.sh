#!/bin/bash
# =============================================================================
#  文契风控 - 数据库恢复脚本
#  使用方法：
#    本地恢复: bash scripts/restore-db.sh
#    指定文件: bash scripts/restore-db.sh ./backups/wenqi_db_20240101_120000.sql.gz
# =============================================================================

set -e

BACKUP_DIR="./backups"
TIMESTAMP=$(date +%Y%m%d_%H%M%S)

# 获取要恢复的备份文件
if [ -n "$1" ]; then
    BACKUP_FILE="$1"
else
    BACKUP_FILE="${BACKUP_DIR}/wenqi_db_latest.sql.gz"
fi

if [ ! -f "$BACKUP_FILE" ]; then
    echo "❌ 错误：备份文件不存在: $BACKUP_FILE"
    echo ""
    echo "可用备份文件："
    ls -lh "${BACKUP_DIR}"/*.sql.gz 2>/dev/null || echo "  没有找到备份文件"
    exit 1
fi

echo "=========================================="
echo "  数据库恢复"
echo "  备份文件: $BACKUP_FILE"
echo "  时间: $(date '+%Y-%m-%d %H:%M:%S')"
echo "=========================================="
echo ""

# 警告
echo "⚠️  警告：此操作将覆盖现有数据库！"
echo ""
read -p "确认继续？(y/N): " confirm
if [ "$confirm" != "y" ] && [ "$confirm" != "Y" ]; then
    echo "已取消"
    exit 0
fi

echo ""
echo "[1/3] 停止后端服务..."
docker compose stop backend

echo ""
echo "[2/3] 清空现有数据库..."
docker exec wenqi-postgres psql -U wenqi -d postgres -c "DROP DATABASE IF EXISTS wenqi_fengkong;"
docker exec wenqi-postgres psql -U wenqi -d postgres -c "CREATE DATABASE wenqi_fengkong;"

echo ""
echo "[3/3] 恢复数据库..."
gunzip -c "$BACKUP_FILE" | docker exec -i wenqi-postgres psql -U wenqi -d wenqi_fengkong

echo ""
echo "=========================================="
echo "  ✅ 数据库恢复完成！"
echo ""
echo "  下一步："
echo "  1. 重新启动服务: docker compose up -d"
echo "  2. 执行迁移: docker exec wenqi-backend alembic upgrade head"
echo "=========================================="
