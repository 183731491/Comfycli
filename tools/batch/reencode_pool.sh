#!/bin/bash
# 并行重编码：每个 GPU 同时跑 3 个 NVENC 会话（4090 单卡最多 3 路并发编码）
# 用法: PARALLEL=6 CQ=30 ./work/reencode_pool.sh <目录1> [目录2 ...]
set -u
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT" || exit 1
PARALLEL="${PARALLEL:-6}"
CQ="${CQ:-30}"
LOG="${REENCODE_LOG:-$ROOT/work/reencode_pool.log}"
say() { echo "[$(date '+%F %H:%M:%S')] $*" | tee -a "$LOG"; }

LIST="$(mktemp)"
for d in "$@"; do
  shopt -s nullglob
  for f in "$d"/*.mkv; do
    case "$f" in *.reenc.mkv) continue;; esac
    [ -f "${f%.mkv}.crf${CQ}" ] && continue
    MAN="$ROOT/work/done_cq${CQ}_$(basename "$d").txt"
    grep -Fxq "$(basename "$f")" "$MAN" 2>/dev/null && continue
    echo "$f" >>"$LIST"
  done
done
TOTAL=$(wc -l <"$LIST")
say "===== 并行重编码开始：待转码 $TOTAL 个，并行 $PARALLEL 路，cq=$CQ ====="
[ "$TOTAL" -eq 0 ] && { say "没有待转码文件"; exit 0; }

HALF=$((PARALLEL / 2))
PIDS=()
for ((i = 0; i < PARALLEL; i++)); do
  GPU=$((i / HALF))
  (
    awk -v i="$i" -v n="$PARALLEL" 'NR % n == i' "$LIST" | while IFS= read -r f; do
      [ -z "$f" ] && continue
      REENCODE_LOG="$LOG" ./work/reencode_crf24.sh "$f" "$CQ" "$GPU"
    done
  ) &
  PIDS+=($!)
  sleep 2
done
say "已启动 $PARALLEL 个 worker（GPU0: $HALF 路，GPU1: $((PARALLEL - HALF)) 路）"
for p in "${PIDS[@]}"; do wait "$p"; done
DONE=$(grep -c "完成 .*：.* → " "$LOG" 2>/dev/null)
FAIL=$(grep -c "失败 .*：rc=" "$LOG" 2>/dev/null)
say "===== 并行重编码结束：完成 $DONE，失败 $FAIL ====="
rm -f "$LIST"
