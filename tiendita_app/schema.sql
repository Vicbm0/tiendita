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
    Username      VARCHAR(50)  NOT NULL,
    Nombre1       VARCHAR(30)  NOT NULL,
    Nombre2       VARCHAR(30),
    ApellidoP     VARCHAR(30)  NOT NULL,
    ApellidoM     VARCHAR(30),
    Telefono      VARCHAR(15)  NOT NULL,
    Email         VARCHAR(100),
    PRIMARY KEY (ClaveEmpleado),
    UNIQUE KEY UQ_Usuario_Email (Email),
    UNIQUE KEY UQ_Usuario_Username (Username)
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

-- =========================================================
-- Roles y Permisos en el Gestor (MySQL)
-- Los roles y la autenticación se gestionan directamente en MySQL
-- =========================================================

-- Creación de roles
CREATE ROLE IF NOT EXISTS 'admin_role', 'empleado_role';

-- Permisos del rol de Administrador
GRANT ALL PRIVILEGES ON *.* TO 'admin_role' WITH GRANT OPTION;

-- Permisos del rol de Empleado (operaciones de venta, producto e inventario)
GRANT SELECT, INSERT, UPDATE ON tienditav2.* TO 'empleado_role';

-- =========================================================
-- Usuarios de prueba en el Gestor (MySQL)
-- =========================================================

-- Usuario Administrador de prueba (contraseña: admin123)
CREATE USER IF NOT EXISTS 'admin'@'%' IDENTIFIED BY 'admin123';
GRANT ALL PRIVILEGES ON *.* TO 'admin'@'%' WITH GRANT OPTION;
GRANT 'admin_role' TO 'admin'@'%' WITH ADMIN OPTION;
GRANT 'empleado_role' TO 'admin'@'%' WITH ADMIN OPTION;
SET DEFAULT ROLE 'admin_role' FOR 'admin'@'%';

-- Usuario Empleado de prueba (contraseña: empleado123)
CREATE USER IF NOT EXISTS 'empleado'@'%' IDENTIFIED BY 'empleado123';
GRANT 'empleado_role' TO 'empleado'@'%';
SET DEFAULT ROLE 'empleado_role' FOR 'empleado'@'%';

FLUSH PRIVILEGES;

-- =========================================================
-- Datos iniciales de Empleados
-- =========================================================
INSERT INTO usuarios (ClaveEmpleado, Username, Nombre1, Nombre2, ApellidoP, ApellidoM, Telefono, Email)
VALUES 
    ('E00001', 'admin', 'Ana', NULL, 'García', NULL, '7711234567', 'admin@tiendita.com'),
    ('E00002', 'empleado', 'Luis', NULL, 'Pérez', NULL, '7719876543', 'empleado@tiendita.com')
ON DUPLICATE KEY UPDATE Nombre1 = VALUES(Nombre1);

