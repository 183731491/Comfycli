#!/bin/bash
# 等指定集数的成品落盘后，自动停掉诛仙续跑（保证不留半集在跑）
# 用法: tools/batch/stop_after.sh 023 [S1-S2]   # 默认阶段 S1-S2
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT" || exit 1
EP="${1:?用法: stop_after.sh <集号如 023> [阶段 S1-S2|S3]}"
STAGE="${2:-S1-S2}"
TARGET="G:/data/诛仙_60fps/${STAGE}/${EP}_60fps.mkv"
ALT="G:/data/诛仙_60fps/${STAGE}/${EP}_60fps.mp4"
LOG="${LOGDIR:-$ROOT/work}/stop_after_${EP}.log"

echo "[$(date '+%F %H:%M:%S')] 守卫启动：等 ${TARGET} 落盘后停止续跑" >> "$LOG"
while :; do
  if [ -f "$TARGET" ] || [ -f "$ALT" ]; then
    echo "[$(date '+%F %H:%M:%S')] ${EP} 已完成（$(ls -lh "$TARGET" "$ALT" 2>/dev/null | awk '{print $5}' | head -1)），停止续跑" >> "$LOG"
    # 只杀续跑脚本本身，不碰其它 comfycli / bash
    MSYS_NO_PATHCONV=1 powershell -NoProfile -Command "Get-CimInstance Win32_Process | Where-Object { \$_.Name -eq 'bash.exe' -and \$_.CommandLine -match 'run_zhuxian_60fps\.sh eps' } | ForEach-Object { Stop-Process -Id \$_.ProcessId -Force -ErrorAction SilentlyContinue }" >>"$LOG" 2>&1
    sleep 8
    # 收尾：万一还有本集的 comfycli 残留进程（正常情况下已退出）
    MSYS_NO_PATHCONV=1 powershell -NoProfile -Command "Get-CimInstance Win32_Process | Where-Object { \$_.CommandLine -match 'comfycli\.vfi|comfycli\.upscale' } | ForEach-Object { Stop-Process -Id \$_.ProcessId -Force -ErrorAction SilentlyContinue }" >>"$LOG" 2>&1
    echo "[$(date '+%F %H:%M:%S')] 已停止（可随时用 run_zhuxian_60fps.sh eps 继续）" >> "$LOG"
    exit 0
  fi
  sleep 3
done
