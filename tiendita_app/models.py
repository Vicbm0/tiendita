from datetime import datetime

from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import check_password_hash, generate_password_hash

db = SQLAlchemy()


class Usuario(db.Model):
    __tablename__ = "usuarios"

    ClaveEmpleado = db.Column(db.String(10), primary_key=True)
    Nombre1 = db.Column(db.String(30), nullable=False)
    Nombre2 = db.Column(db.String(30))
    ApellidoP = db.Column(db.String(30), nullable=False)
    ApellidoM = db.Column(db.String(30))
    Telefono = db.Column(db.String(15), nullable=False)
    Email = db.Column(db.String(100))
    Contrasena = db.Column(db.String(255), nullable=False)
    Rol = db.Column(db.String(10), nullable=False, default="empleado")

    ventas = db.relationship("Venta", backref="empleado", lazy=True)

    def set_password(self, plain_password):
        self.Contrasena = generate_password_hash(plain_password)

    def check_password(self, plain_password):
        return check_password_hash(self.Contrasena, plain_password)

    @property
    def nombre_completo(self):
        partes = [self.Nombre1, self.Nombre2, self.ApellidoP, self.ApellidoM]
        return " ".join(p for p in partes if p)

    @property
    def is_admin(self):
        return self.Rol == "admin"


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
