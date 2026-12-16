#!/usr/bin/env bash
# 結束髮廊分析系統（Django runserver）
# 用法: ./kill.sh            （預設 port 8000）
#       PORT=8080 ./kill.sh
# 支援 Linux / macOS / Windows Git Bash(MSYS/Cygwin)

cd "$(dirname "$0")" || exit 1

PORT="${PORT:-8000}"
PID_FILE=".run/server.pid"

case "$(uname -s)" in
  MINGW*|MSYS*|CYGWIN*) IS_WIN=1 ;;
  *) IS_WIN=0 ;;
esac

# 找出佔用 PORT 的 PID（Windows 回傳 Windows PID）
port_pids() {
  if [ "$IS_WIN" = 1 ]; then
    netstat -ano 2>/dev/null | tr -d '\r' \
      | awk -v p=":$PORT" '$1=="TCP" && $4=="LISTENING" && substr($2, length($2)-length(p)+1)==p {print $5}' \
      | sort -u
  elif command -v lsof >/dev/null 2>&1; then
    lsof -t -iTCP:"$PORT" -sTCP:LISTEN 2>/dev/null | sort -u
  elif command -v fuser >/dev/null 2>&1; then
    fuser "$PORT"/tcp 2>/dev/null | tr ' ' '\n' | grep -E '^[0-9]+$'
  elif command -v ss >/dev/null 2>&1; then
    ss -ltnpH "sport = :$PORT" 2>/dev/null | grep -oE 'pid=[0-9]+' | cut -d= -f2 | sort -u
  fi
}

kill_pid() {
  local pid="$1"
  [ -z "$pid" ] && return
  if [ "$IS_WIN" = 1 ]; then
    taskkill //F //T //PID "$pid" >/dev/null 2>&1 && echo "已結束 PID $pid"
  else
    # 先結束子程序（runserver 自動重載會產生子程序），再結束本身
    pkill -TERM -P "$pid" 2>/dev/null
    kill -TERM "$pid" 2>/dev/null && echo "已結束 PID $pid"
  fi
}

found=0

# 1) startup.sh 記錄的 PID
if [ -f "$PID_FILE" ]; then
  pid="$(tr -d '\r\n ' < "$PID_FILE")"
  if [ -n "$pid" ]; then
    found=1
    kill_pid "$pid"
  fi
  rm -f "$PID_FILE"
fi

# 2) 仍佔用 PORT 的程序（含手動啟動的 runserver）
for pid in $(port_pids); do
  found=1
  kill_pid "$pid"
done

# 3) 等待 PORT 釋放；非 Windows 逾時則強制結束
for _ in 1 2 3 4 5 6 7 8 9 10; do
  [ -z "$(port_pids)" ] && break
  sleep 0.5
done
if [ "$IS_WIN" = 0 ]; then
  for pid in $(port_pids); do
    kill -KILL "$pid" 2>/dev/null && echo "強制結束 PID $pid"
  done
fi

if [ -n "$(port_pids)" ]; then
  echo "警告：port $PORT 仍被佔用，請手動檢查" >&2
  exit 1
fi

[ "$found" = 0 ] && echo "沒有執行中的服務（port $PORT）"
exit 0
