#!/bin/bash
# MicroPulse service entrypoint.
# Pod kill chaos fires os.killpg(SIGKILL) which terminates this shell too,
# so the container stops permanently. Restart manually via: docker start <container>

echo "[K8s Sim] 🟢 Pod starting..."
python -u app.py
EXIT_CODE=$?

if [ $EXIT_CODE -eq 0 ]; then
    echo "[K8s Sim] ✅ Clean exit (code 0)."
else
    echo "[K8s Sim] 💀 Pod killed (exit code $EXIT_CODE). Container stopped."
    echo "[K8s Sim]    Restart manually: docker start <container_name>"
fi
