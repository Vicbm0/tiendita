-- =========================================================
-- Base de datos: tienditav2
-- =========================================================

DROP DATABASE IF EXISTS tienditav2;
CREATE DATABASE tienditav2;
USE tienditav2;

CREATE TABLE productos (
    SKU     VARCHAR(10)     NOT NULL,
    Nombre  VARCHAR(100)    NOT NULL,
    Precio  DECIMAL(10,2)   NOT NULL,
    Marca   VARCHAR(15)     NOT NULL,
    PRIMARY KEY (SKU),
    CONSTRAINT CHK_Producto_Precio CHECK (Precio > 0),
    CONSTRAINT CHK_Producto_Marca CHECK (
        Marca IN ('Sabritas', 'Bimbo', 'Gamesa', 'Marinela', 'Coca-Cola', 'Lala', 'Barcel', 'OTRA')
    )
);

CREATE TABLE inventario (
    SKU      VARCHAR(10) NOT NULL,
    Cantidad INT         NOT NULL,
    PRIMARY KEY (SKU),
    CONSTRAINT FK_Inventario_Producto FOREIGN KEY (SKU) REFERENCES productos (SKU),
    CONSTRAINT CHK_Inventario_Cantidad CHECK (Cantidad >= 0)
);

CREATE TABLE usuarios (
    ClaveEmpleado VARCHAR(10)  NOT NULL,
    Nombre1       VARCHAR(30)  NOT NULL,
    Nombre2       VARCHAR(30),
    ApellidoP     VARCHAR(30)  NOT NULL,
    ApellidoM     VARCHAR(30),
    Telefono      VARCHAR(15)  NOT NULL,
    Email         VARCHAR(100),
    Contrasena    VARCHAR(255) NOT NULL,
    Rol           VARCHAR(10)  NOT NULL DEFAULT 'empleado',
    PRIMARY KEY (ClaveEmpleado),
    UNIQUE KEY UQ_Usuario_Email (Email),
    CONSTRAINT CHK_Usuario_Rol CHECK (Rol IN ('admin', 'empleado'))
);

CREATE TABLE ventas (
    ClaveVenta    VARCHAR(10) NOT NULL,
    FechaHora     DATETIME    NOT NULL,
    ClaveEmpleado VARCHAR(10) NOT NULL,
    PRIMARY KEY (ClaveVenta),
    CONSTRAINT FK_Venta_Usuario FOREIGN KEY (ClaveEmpleado) REFERENCES usuarios (ClaveEmpleado)
);

CREATE TABLE detalleventa (
    ClaveVenta VARCHAR(10) NOT NULL,
    SKU        VARCHAR(10) NOT NULL,
    Cantidad   INT         NOT NULL,
    PRIMARY KEY (ClaveVenta, SKU),
    CONSTRAINT FK_DetalleVenta_Venta FOREIGN KEY (ClaveVenta) REFERENCES ventas (ClaveVenta),
    CONSTRAINT FK_DetalleVenta_Producto FOREIGN KEY (SKU) REFERENCES productos (SKU),
    CONSTRAINT CHK_DetalleVenta_Cantidad CHECK (Cantidad > 0)
);
