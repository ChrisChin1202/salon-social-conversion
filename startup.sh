#!/usr/bin/env bash
# 啟動髮廊分析系統（Django runserver，背景執行）
# 用法: ./startup.sh                    （預設 127.0.0.1:8000）
#       HOST=0.0.0.0 PORT=8080 ./startup.sh
# 啟動前會先執行 kill.sh，結束舊的服務。
# 日誌: logs/server.log   PID: .run/server.pid

cd "$(dirname "$0")" || exit 1

HOST="${HOST:-127.0.0.1}"
PORT="${PORT:-8000}"
export PORT

# 1) 先結束舊服務
bash ./kill.sh || { echo "kill.sh 失敗，中止啟動" >&2; exit 1; }

# 2) 找 Python：專案 venv（Windows: Scripts/、Linux: bin/）優先
if   [ -x ".venv/Scripts/python.exe" ]; then PY=".venv/Scripts/python.exe"
elif [ -x ".venv/bin/python" ];   then PY=".venv/bin/python"
elif [ -x "Scripts/python.exe" ]; then PY="Scripts/python.exe"
elif [ -x "bin/python" ];         then PY="bin/python"
elif command -v python3 >/dev/null 2>&1; then PY="python3"
elif command -v python  >/dev/null 2>&1; then PY="python"
else echo "找不到 Python" >&2; exit 1
fi
echo "Python: $PY"

# 3) 第一次使用：建立資料庫、匯入資料、訓練模型
if [ ! -f "db.sqlite3" ]; then
  echo "建立資料庫並匯入資料..."
  "$PY" manage.py migrate --noinput || exit 1
  "$PY" manage.py import_posts || exit 1
else
  "$PY" manage.py migrate --noinput >/dev/null || exit 1
fi
if [ ! -f "artifacts/metrics.json" ]; then
  echo "訓練模型（約 40 秒）..."
  "$PY" manage.py train_models || exit 1
fi

# 4) 背景啟動
mkdir -p logs .run
nohup "$PY" manage.py runserver "$HOST:$PORT" > logs/server.log 2>&1 &
pid=$!
# Windows Git Bash 的 $! 是 MSYS PID，改存 Windows PID 給 kill.sh 用
if [ -r "/proc/$pid/winpid" ]; then pid="$(cat "/proc/$pid/winpid")"; fi
echo "$pid" > .run/server.pid

# 5) 等待服務可連線（最多 20 秒）
for _ in $(seq 1 40); do
  if "$PY" -c "import socket,sys; s=socket.socket(); s.settimeout(0.5); sys.exit(s.connect_ex(('127.0.0.1', $PORT)))" 2>/dev/null; then
    echo "已啟動：http://127.0.0.1:$PORT/   (PID $pid，日誌 logs/server.log)"
    echo "結束服務：./kill.sh"
    exit 0
  fi
  sleep 0.5
done

echo "啟動逾時，請查看 logs/server.log：" >&2
tail -n 20 logs/server.log >&2
exit 1
