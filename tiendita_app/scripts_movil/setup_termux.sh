#!/data/data/com.termux/files/usr/bin/bash
set -e

echo "=== 1. Actualizando paquetes e instalando MariaDB + Python en Termux ==="
pkg update -y
pkg upgrade -y -o Dpkg::Options::="--force-confold"
pkg install -y mariadb python git

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
APP_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
mkdir -p "$PREFIX/tmp"

echo "=== 2. Inicializando base de datos MariaDB (si no existe) ==="
if [ ! -d "$PREFIX/var/lib/mysql/mysql" ]; then
    mariadb-install-db --auth-root-authentication-method=normal
fi

echo "=== 3. Iniciando MariaDB escuchando en toda la red (0.0.0.0:3306) ==="
if ! mariadb-admin ping --silent >/dev/null 2>&1; then
    nohup mariadbd-safe --bind-address=0.0.0.0 > "$PREFIX/tmp/mariadb.log" 2>&1 &
    for i in $(seq 1 20); do
        if mariadb-admin ping --silent >/dev/null 2>&1; then
            break
        fi
        sleep 1
    done
fi

echo "=== 4. Importando schema.sql y seed_productos.sql en tienditav2 ==="
mariadb -u root < "$APP_DIR/schema.sql"
mariadb -u root tienditav2 < "$APP_DIR/seed_productos.sql"

echo "=== 5. Instalando dependencias Python para Flask ==="
pip install --upgrade pip
pip install Flask Flask-SQLAlchemy PyMySQL Werkzeug
pip install reportlab || echo "Aviso: reportlab (exportación PDF) no se instaló; la app funcionará sin PDF."

echo ""
echo "✅ Instalación completada."
echo "Para iniciar la app y la base de datos ejecuta:"
echo "  bash scripts_movil/iniciar_termux.sh"
