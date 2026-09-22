import os


class Config:
    # Ajustar usuario, contraseña, host y puerto según el entorno.
    DB_USER = os.environ.get("DB_USER", "root")
    DB_PASSWORD = os.environ.get("DB_PASSWORD", "1234")
    DB_HOST = os.environ.get("DB_HOST", "localhost")
    DB_PORT = os.environ.get("DB_PORT", "3306")
    DB_NAME = os.environ.get("DB_NAME", "tienditav2")

    SQLALCHEMY_DATABASE_URI = (
        f"mysql+pymysql://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{DB_NAME}"
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SECRET_KEY = os.environ.get("SECRET_KEY", "cambia-esta-llave-en-produccion")

    # Umbral para marcar un producto como stock bajo en el panel de admin.
    STOCK_BAJO_UMBRAL = int(os.environ.get("STOCK_BAJO_UMBRAL", "5"))
