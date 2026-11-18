from contextlib import contextmanager
from datetime import datetime

from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()


@contextmanager
def transaccion(read_only=False):
    """Context manager para garantizar transacciones ACID atómicas en MariaDB.
    - Inicia, confirma (commit) y revierte (rollback) de forma consistente.
    - Si ocurre cualquier excepción: revierte todos los cambios (rollback) y re-lanza el error.
    - Si read_only=True: finaliza con rollback para liberar bloqueos/snapshots y no dejar conexiones sucias.
    - Si es de escritura y no hay errores: ejecuta commit().
    """
    try:
        yield db.session
        if read_only:
            db.session.rollback()
        else:
            db.session.commit()
    except Exception:
        db.session.rollback()
        raise


class Usuario(db.Model):
    __tablename__ = "usuarios"

    ClaveEmpleado = db.Column(db.String(10), primary_key=True)
    Username = db.Column(db.String(50), unique=True, nullable=False)
    Nombre1 = db.Column(db.String(30), nullable=False)
    Nombre2 = db.Column(db.String(30))
    ApellidoP = db.Column(db.String(30), nullable=False)
    ApellidoM = db.Column(db.String(30))
    Telefono = db.Column(db.String(15), nullable=False)
    Email = db.Column(db.String(100))

    ventas = db.relationship("Venta", backref="empleado", lazy=True)

    @property
    def nombre_completo(self):
        partes = [self.Nombre1, self.Nombre2, self.ApellidoP, self.ApellidoM]
        return " ".join(p for p in partes if p)

    @property
    def Rol(self):
        return getattr(self, "_rol", "gestor")

    @property
    def is_admin(self):
        return self.Rol == "admin"

    def check_password(self, plain_password):
        return True

    def set_password(self, plain_password):
        pass


class Producto(db.Model):
    __tablename__ = "productos"

    SKU = db.Column(db.String(10), primary_key=True)
    Nombre = db.Column(db.String(100), nullable=False)
    Precio = db.Column(db.Numeric(10, 2), nullable=False)
    Marca = db.Column(db.String(15), nullable=False)

    inventario = db.relationship(
        "Inventario", backref="producto", uselist=False, lazy=True
    )


class Inventario(db.Model):
    __tablename__ = "inventario"

    SKU = db.Column(db.String(10), db.ForeignKey("productos.SKU"), primary_key=True)
    Cantidad = db.Column(db.Integer, nullable=False, default=0)


class Venta(db.Model):
    __tablename__ = "ventas"

    ClaveVenta = db.Column(db.String(10), primary_key=True)
    FechaHora = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    ClaveEmpleado = db.Column(
        db.String(10), db.ForeignKey("usuarios.ClaveEmpleado"), nullable=False
    )
    MetodoPago = db.Column(db.String(10), nullable=False, default="Efectivo")

    detalles = db.relationship("DetalleVenta", backref="venta", lazy=True)

    @property
    def total(self):
        return sum(d.Cantidad * d.producto.Precio for d in self.detalles)


class DetalleVenta(db.Model):
    __tablename__ = "detalleventa"

    ClaveVenta = db.Column(
        db.String(10), db.ForeignKey("ventas.ClaveVenta"), primary_key=True
    )
    SKU = db.Column(db.String(10), db.ForeignKey("productos.SKU"), primary_key=True)
    Cantidad = db.Column(db.Integer, nullable=False)

    producto = db.relationship("Producto", lazy=True)
