"""Crea un usuario admin y uno empleado de prueba.

Ejecutar una sola vez después de correr schema.sql:
    python seed_usuarios.py
"""

from app import app
from models import Usuario, db

with app.app_context():
    if not Usuario.query.get("E00001"):
        admin = Usuario(
            ClaveEmpleado="E00001",
            Nombre1="Ana",
            ApellidoP="García",
            Telefono="7711234567",
            Email="admin@tiendita.com",
            Rol="admin",
        )
        admin.set_password("admin123")
        db.session.add(admin)

    if not Usuario.query.get("E00002"):
        empleado = Usuario(
            ClaveEmpleado="E00002",
            Nombre1="Luis",
            ApellidoP="Pérez",
            Telefono="7719876543",
            Email="empleado@tiendita.com",
            Rol="empleado",
        )
        empleado.set_password("empleado123")
        db.session.add(empleado)

    db.session.commit()
    print("Usuarios de prueba creados: admin@tiendita.com / empleado@tiendita.com")
