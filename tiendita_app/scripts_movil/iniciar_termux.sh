#!/data/data/com.termux/files/usr/bin/bash
set -e

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
APP_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
cd "$APP_DIR"

echo "=== Verificando servidor MariaDB ==="
if ! mariadb-admin ping --silent >/dev/null 2>&1; then
    echo "Iniciando MariaDB en 0.0.0.0:3306..."
    nohup mariadbd-safe --bind-address=0.0.0.0 > "$PREFIX/tmp/mariadb.log" 2>&1 &
    for i in $(seq 1 20); do
        if mariadb-admin ping --silent >/dev/null 2>&1; then
            break
        fi
        sleep 1
    done
fi

IP_MOVIL=$(python -c "import socket; s=socket.socket(socket.AF_INET, socket.SOCK_DGRAM); s.connect(('8.8.8.8', 80)); print(s.getsockname()[0]); s.close()" 2>/dev/null || echo "127.0.0.1")

echo "========================================================"
echo " MariaDB activa en puerto 3306 (IP del móvil: $IP_MOVIL)"
echo " Credenciales de prueba: admin / admin123 | empleado / empleado123"
echo "========================================================"
echo ""

python app.py
