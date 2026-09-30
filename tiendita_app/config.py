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
    # Ajustar usuario, contraseña, host y puerto según el entorno (local o servidor externo).
    DB_USER = os.environ.get("DB_USER", "root")
    DB_PASSWORD = os.environ.get("DB_PASSWORD", "")
    # Para conectar a un servidor externo, configurar DB_HOST con la IP o dominio remoto (ej. "192.168.1.100")
    DB_HOST = os.environ.get("DB_HOST", "localhost")
    DB_PORT = int(os.environ.get("DB_PORT", "3306"))
    DB_NAME = os.environ.get("DB_NAME", "tiendita")

    _encoded_password = quote_plus(DB_PASSWORD) if DB_PASSWORD else ""
    _user_pass = f"{DB_USER}:{_encoded_password}" if _encoded_password else DB_USER

    SQLALCHEMY_DATABASE_URI = (
        f"mysql+pymysql://{_user_pass}@{DB_HOST}:{DB_PORT}/{DB_NAME}"
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SECRET_KEY = os.environ.get("SECRET_KEY", "cambia-esta-llave-en-produccion")

    # Umbral para marcar un producto como stock bajo en el panel de admin.
    STOCK_BAJO_UMBRAL = int(os.environ.get("STOCK_BAJO_UMBRAL", "5"))

