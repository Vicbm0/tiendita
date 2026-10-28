import os
from urllib.parse import quote_plus

# Cargar variables de entorno desde .env si existe en el directorio
_env_path = os.path.join(os.path.dirname(__file__), ".env")
if os.path.exists(_env_path):
    with open(_env_path, "r", encoding="utf-8") as _f:
        for _line in _f:
            _line = _line.strip()
            if _line and not _line.startswith("#") and "=" in _line:
                _k, _v = _line.split("=", 1)
                os.environ.setdefault(_k.strip(), _v.strip())


class Config:
    # Las credenciales están vacías por defecto; se llenan dinámicamente al hacer login.
    # Para pre-configurar el servidor, define las variables de entorno en .env
    DB_USER = os.environ.get("DB_USER", "")
    DB_PASSWORD = os.environ.get("DB_PASSWORD", "")
    DB_HOST = os.environ.get("DB_HOST", "localhost") or "localhost"
    DB_PORT = int(os.environ.get("DB_PORT", "3306"))
    DB_NAME = os.environ.get("DB_NAME", "tienditav2")

    # URI placeholder: SQLite en memoria para que Flask-SQLAlchemy inicie sin credenciales.
    # Se reemplaza en tiempo de ejecución justo después del login exitoso.
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SECRET_KEY = os.environ.get("SECRET_KEY", "cambia-esta-llave-en-produccion")

    # Umbral para marcar un producto como stock bajo en el panel de admin.
    STOCK_BAJO_UMBRAL = int(os.environ.get("STOCK_BAJO_UMBRAL", "5"))
