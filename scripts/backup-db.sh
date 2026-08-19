#!/bin/bash
# =============================================================================
#  文契风控 - 数据库备份脚本
#  使用方法：
#    本地备份: bash scripts/backup-db.sh
#    远程备份: bash scripts/backup-db.sh --remote
# =============================================================================

set -e

# 配置
BACKUP_DIR="./backups"
TIMESTAMP=$(date +%Y%m%d_%H%M%S)
BACKUP_FILE="${BACKUP_DIR}/wenqi_db_${TIMESTAMP}.sql.gz"

# 创建备份目录
mkdir -p "$BACKUP_DIR"

echo "=========================================="
echo "  数据库备份"
echo "  时间: $(date '+%Y-%m-%d %H:%M:%S')"
echo "=========================================="
echo ""

# Docker 环境下的备份命令
echo "[1/2] 正在备份数据库..."
docker exec wenqi-postgres pg_dump -U wenqi -d wenqi_fengkong | gzip > "$BACKUP_FILE"

# 验证备份
if [ -f "$BACKUP_FILE" ] && [ -s "$BACKUP_FILE" ]; then
    BACKUP_SIZE=$(du -h "$BACKUP_FILE" | cut -f1)
    echo "[2/2] 备份成功！"
    echo ""
    echo "  备份文件: $BACKUP_FILE"
    echo "  文件大小: $BACKUP_SIZE"
    echo ""
    echo "  最新备份: ./backups/wenqi_db_latest.sql.gz"
    ln -sf "$(basename "$BACKUP_FILE")" "${BACKUP_DIR}/wenqi_db_latest.sql.gz"
else
    echo "  ❌ 备份失败！"
    exit 1
fi

echo "=========================================="
echo "  ✅ 备份完成"
echo "=========================================="
