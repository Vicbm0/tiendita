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
    MetodoPago    VARCHAR(10) NOT NULL DEFAULT 'Efectivo',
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

-- Permisos del rol de Empleado (operaciones de venta, producto, inventario y ejecución de SP/FN)
GRANT SELECT, INSERT, UPDATE, EXECUTE ON tienditav2.* TO 'empleado_role';

-- =========================================================
-- Usuarios de prueba en el Gestor (MySQL)
-- =========================================================

-- Usuario Administrador de prueba (contraseña: admin123)
CREATE USER IF NOT EXISTS 'admin'@'%' IDENTIFIED BY 'admin123';
GRANT ALL PRIVILEGES ON *.* TO 'admin'@'%' WITH GRANT OPTION;
GRANT 'admin_role' TO 'admin'@'%' WITH ADMIN OPTION;
GRANT 'empleado_role' TO 'admin'@'%' WITH ADMIN OPTION;
SET DEFAULT ROLE 'admin_role' FOR 'admin'@'%';

CREATE USER IF NOT EXISTS 'admin'@'localhost' IDENTIFIED BY 'admin123';
GRANT ALL PRIVILEGES ON *.* TO 'admin'@'localhost' WITH GRANT OPTION;
GRANT 'admin_role' TO 'admin'@'localhost' WITH ADMIN OPTION;
GRANT 'empleado_role' TO 'admin'@'localhost' WITH ADMIN OPTION;
SET DEFAULT ROLE 'admin_role' FOR 'admin'@'localhost';

-- Usuario Empleado de prueba (contraseña: empleado123)
CREATE USER IF NOT EXISTS 'empleado'@'%' IDENTIFIED BY 'empleado123';
GRANT 'empleado_role' TO 'empleado'@'%';
GRANT EXECUTE ON tienditav2.* TO 'empleado'@'%';
SET DEFAULT ROLE 'empleado_role' FOR 'empleado'@'%';

CREATE USER IF NOT EXISTS 'empleado'@'localhost' IDENTIFIED BY 'empleado123';
GRANT 'empleado_role' TO 'empleado'@'localhost';
GRANT EXECUTE ON tienditav2.* TO 'empleado'@'localhost';
SET DEFAULT ROLE 'empleado_role' FOR 'empleado'@'localhost';

FLUSH PRIVILEGES;

-- =========================================================
-- Datos iniciales de Empleados
-- =========================================================
INSERT INTO usuarios (ClaveEmpleado, Username, Nombre1, Nombre2, ApellidoP, ApellidoM, Telefono, Email)
VALUES 
    ('E00001', 'admin', 'Ana', NULL, 'García', NULL, '7711234567', 'admin@tiendita.com'),
    ('E00002', 'empleado', 'Luis', NULL, 'Pérez', NULL, '7719876543', 'empleado@tiendita.com')
ON DUPLICATE KEY UPDATE Nombre1 = VALUES(Nombre1);

-- =========================================================
-- SQL Procedural: Funciones, Triggers y Stored Procedures
-- =========================================================

DELIMITER $$

-- 1. Funciones (Functions)
DROP FUNCTION IF EXISTS fn_stock$$
CREATE FUNCTION fn_stock(p_sku VARCHAR(10)) RETURNS INT
DETERMINISTIC
READS SQL DATA
BEGIN
    DECLARE v_stock INT;
    SET v_stock = 0;
    SET v_stock = (SELECT Cantidad FROM inventario WHERE SKU = p_sku);
    RETURN IFNULL(v_stock, 0);
END$$

DROP FUNCTION IF EXISTS fn_status_stock$$
CREATE FUNCTION fn_status_stock(p_sku VARCHAR(10)) RETURNS VARCHAR(20)
DETERMINISTIC
READS SQL DATA
BEGIN
    DECLARE v_stock INT;
    DECLARE v_status VARCHAR(20);
    SET v_stock = fn_stock(p_sku);

    IF v_stock <= 0 THEN
        SET v_status = 'Agotado';
    ELSEIF v_stock <= 10 THEN
        SET v_status = 'Stock Bajo';
    ELSE
        SET v_status = 'Disponible';
    END IF;

    RETURN v_status;
END$$

DROP FUNCTION IF EXISTS fn_total_venta$$
CREATE FUNCTION fn_total_venta(p_clave_venta VARCHAR(10)) RETURNS DECIMAL(10,2)
DETERMINISTIC
READS SQL DATA
BEGIN
    DECLARE v_total DECIMAL(10,2);
    SET v_total = 0.00;
    SET v_total = (
        SELECT IFNULL(SUM(d.Cantidad * p.Precio), 0.00)
        FROM detalleventa d
        INNER JOIN productos p ON d.SKU = p.SKU
        WHERE d.ClaveVenta = p_clave_venta
    );
    RETURN v_total;
END$$

-- 2. Disparadores (Triggers)
DROP TRIGGER IF EXISTS tr_DescontarInventario$$
CREATE TRIGGER tr_DescontarInventario
AFTER INSERT ON detalleventa
FOR EACH ROW
BEGIN
    UPDATE inventario
    SET Cantidad = Cantidad - NEW.Cantidad
    WHERE SKU = NEW.SKU;
END$$

DROP TRIGGER IF EXISTS tr_ActualizarInventario$$
CREATE TRIGGER tr_ActualizarInventario
AFTER UPDATE ON detalleventa
FOR EACH ROW
BEGIN
    UPDATE inventario
    SET Cantidad = Cantidad + OLD.Cantidad - NEW.Cantidad
    WHERE SKU = NEW.SKU;
END$$

DROP TRIGGER IF EXISTS tr_DevolverInventario$$
CREATE TRIGGER tr_DevolverInventario
AFTER DELETE ON detalleventa
FOR EACH ROW
BEGIN
    UPDATE inventario
    SET Cantidad = Cantidad + OLD.Cantidad
    WHERE SKU = OLD.SKU;
END$$

-- 3. Procedimientos Almacenados (Stored Procedures)
DROP PROCEDURE IF EXISTS sp_RegistrarDetalleVenta$$
CREATE PROCEDURE sp_RegistrarDetalleVenta(
    IN p_clave_venta VARCHAR(10),
    IN p_sku VARCHAR(10),
    IN p_cantidad INT
)
BEGIN
    DECLARE v_stock INT;
    DECLARE v_status VARCHAR(20);

    SET v_stock = fn_stock(p_sku);
    SET v_status = fn_status_stock(p_sku);

    IF (v_stock >= p_cantidad) AND (v_status != 'Agotado') THEN
        IF EXISTS (SELECT 1 FROM detalleventa WHERE ClaveVenta = p_clave_venta AND SKU = p_sku) THEN
            UPDATE detalleventa
            SET Cantidad = Cantidad + p_cantidad
            WHERE ClaveVenta = p_clave_venta AND SKU = p_sku;
        ELSE
            INSERT INTO detalleventa (ClaveVenta, SKU, Cantidad)
            VALUES (p_clave_venta, p_sku, p_cantidad);
        END IF;
    ELSE
        SIGNAL SQLSTATE '45000'
        SET MESSAGE_TEXT = 'Stock insuficiente para realizar la venta del producto';
    END IF;
END$$

DROP PROCEDURE IF EXISTS sp_ReabastecerInventario$$
CREATE PROCEDURE sp_ReabastecerInventario(
    IN p_sku VARCHAR(10),
    IN p_cantidad INT
)
BEGIN
    IF p_cantidad <= 0 THEN
        SIGNAL SQLSTATE '45000'
        SET MESSAGE_TEXT = 'La cantidad a reabastecer debe ser mayor a cero';
    END IF;

    IF EXISTS (SELECT 1 FROM inventario WHERE SKU = p_sku) THEN
        UPDATE inventario
        SET Cantidad = Cantidad + p_cantidad
        WHERE SKU = p_sku;
    ELSE
        INSERT INTO inventario (SKU, Cantidad)
        VALUES (p_sku, p_cantidad);
    END IF;
END$$

DELIMITER ;

