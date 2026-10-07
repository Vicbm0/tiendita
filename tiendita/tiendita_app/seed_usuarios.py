"""Crea roles, permisos y usuarios de prueba directamente en el gestor MySQL,
además de registrar sus perfiles en la tabla de empleados.

Ejecutar:
    python seed_usuarios.py
"""

from sqlalchemy import text
from app import app
from models import Usuario, db

with app.app_context():
    # 1. Registrar empleados en la tabla usuarios (sin contraseña ni rol, ya que van al gestor)
    if not Usuario.query.get("E00001"):
        admin = Usuario(
            ClaveEmpleado="E00001",
            Nombre1="Ana",
            ApellidoP="García",
            Telefono="7711234567",
            Email="admin@tiendita.com",
        )
        db.session.add(admin)

    if not Usuario.query.get("E00002"):
        empleado = Usuario(
            ClaveEmpleado="E00002",
            Nombre1="Luis",
            ApellidoP="Pérez",
            Telefono="7719876543",
            Email="empleado@tiendita.com",
        )
        db.session.add(empleado)

    db.session.commit()

    # 2. Configurar roles y usuarios directamente en el gestor MySQL
    db_name = app.config.get("DB_NAME", "tiendita")

    # Creación de roles
    for role_name in ["admin_role", "empleado_role"]:
        try:
            db.session.execute(text(f"CREATE ROLE IF NOT EXISTS '{role_name}';"))
            db.session.commit()
        except Exception:
            db.session.rollback()

    try:
        db.session.execute(text(f"GRANT ALL PRIVILEGES ON *.* TO 'admin_role' WITH GRANT OPTION;"))
        db.session.execute(text(f"GRANT SELECT, INSERT, UPDATE ON `{db_name}`.* TO 'empleado_role';"))
        db.session.commit()
    except Exception:
        db.session.rollback()

    # Usuarios de prueba para host comodín '%' y 'localhost'
    usuarios_cfg = [
        ("admin", "admin123", "admin_role"),
        ("E00001", "admin123", "admin_role"),
        ("empleado", "empleado123", "empleado_role"),
        ("E00002", "empleado123", "empleado_role"),
    ]

    for user_n, pwd, role_n in usuarios_cfg:
        privs = "ALL PRIVILEGES" if role_n == "admin_role" else "SELECT, INSERT, UPDATE"
        for host_n in ["%", "localhost"]:
            try:
                db.session.execute(text(f"CREATE USER IF NOT EXISTS '{user_n}'@'{host_n}' IDENTIFIED BY :pwd"), {"pwd": pwd})
                db.session.execute(text(f"SET PASSWORD FOR '{user_n}'@'{host_n}' = PASSWORD(:pwd)"), {"pwd": pwd})
                admin_opt = " WITH ADMIN OPTION" if role_n == "admin_role" else ""
                db.session.execute(text(f"GRANT '{role_n}' TO '{user_n}'@'{host_n}'{admin_opt}"))
                db.session.execute(text(f"GRANT {privs} ON `{db_name}`.* TO '{user_n}'@'{host_n}'"))
                db.session.commit()
            except Exception:
                db.session.rollback()

            # Asignar rol por defecto (MariaDB / MySQL)
            try:
                db.session.execute(text(f"SET DEFAULT ROLE `{role_n}` FOR `{user_n}`@'{host_n}'"))
                db.session.commit()
            except Exception:
                db.session.rollback()
                try:
                    db.session.execute(text(f"SET DEFAULT ROLE `{role_n}` TO `{user_n}`@'{host_n}'"))
                    db.session.commit()
                except Exception:
                    db.session.rollback()

    try:
        db.session.execute(text("FLUSH PRIVILEGES;"))
        db.session.commit()
    except Exception:
        db.session.rollback()

    print("Configuración de roles y usuarios en el gestor completada exitosamente.")
    print("Credenciales de prueba:")
    print("  - Admin:    usuario 'admin' o 'E00001' / contraseña 'admin123'")
    print("  - Empleado: usuario 'empleado' o 'E00002' / contraseña 'empleado123'")

