-- Esquema de Base de Datos para "Tiendita"
-- --------------------------------------------------------

CREATE DATABASE IF NOT EXISTS tiendita;
USE tiendita;

-- 1. Tabla de Empleados
CREATE TABLE IF NOT EXISTS empleados (
    ClaveEmpleado VARCHAR(10) PRIMARY KEY,
    Usuario VARCHAR(50) UNIQUE NOT NULL,
    PasswordHash VARCHAR(255) NOT NULL,
    Rol ENUM('Admin', 'Empleado') DEFAULT 'Empleado',
    Nombre1 VARCHAR(50) NOT NULL,
    Nombre2 VARCHAR(50),
    ApellidoP VARCHAR(50) NOT NULL,
    ApellidoM VARCHAR(50),
    Telefono VARCHAR(20),
    Email VARCHAR(100),
    Activo BOOLEAN DEFAULT TRUE
);

-- 2. Tabla de Producto (Inventario)
CREATE TABLE IF NOT EXISTS producto (
    SKU VARCHAR(10) PRIMARY KEY,
    Nombre VARCHAR(100) NOT NULL,
    Precio DECIMAL(8,2) NOT NULL CHECK (Precio > 0),
    Marca VARCHAR(50),
    Stock INT NOT NULL DEFAULT 0 CHECK (Stock >= 0),
    Activo BOOLEAN DEFAULT TRUE
);

-- 3. Tabla de Ventas (Tickets generales)
CREATE TABLE IF NOT EXISTS venta (
    ClaveVenta VARCHAR(10) PRIMARY KEY,
    FechaHora DATETIME DEFAULT CURRENT_TIMESTAMP,
    ClaveEmpleado VARCHAR(10) NOT NULL,
    FOREIGN KEY (ClaveEmpleado) REFERENCES empleados(ClaveEmpleado) ON DELETE RESTRICT ON UPDATE CASCADE
);

-- 4. Tabla de Detalle de Venta (Artículos por ticket)
CREATE TABLE IF NOT EXISTS detalleventa (
    ClaveVenta VARCHAR(10),
    SKU VARCHAR(10),
    Cantidad INT NOT NULL CHECK (Cantidad > 0),
    PrecioVenta DECIMAL(8,2) NOT NULL CHECK (PrecioVenta > 0), 
    PRIMARY KEY (ClaveVenta, SKU),
    FOREIGN KEY (ClaveVenta) REFERENCES venta(ClaveVenta) ON DELETE CASCADE ON UPDATE CASCADE,
    FOREIGN KEY (SKU) REFERENCES producto(SKU) ON DELETE RESTRICT ON UPDATE CASCADE
);

-- INSERCIÓN DE UN ADMINISTRADOR POR DEFECTO
-- Clave: ADM01, Usuario: admin, Contraseña: 12345
-- Nota: La contraseña está hasheada con werkzeug.security (scrypt)
INSERT INTO empleados (ClaveEmpleado, Usuario, PasswordHash, Rol, Nombre1, ApellidoP, Activo) 
VALUES ('ADM01', 'admin', 'scrypt:32768:8:1$NLto0eTrACQGa8Q8$63f9e5f3604bcf58c90f1b803ad7463122b639335607048097205a54de424bc14aeb64355ed74659de962515bb5592afcacb5e1dd2f3bd79d8a311e486b837ba', 'Admin', 'Admin', 'Root', TRUE)
ON DUPLICATE KEY UPDATE Activo = TRUE;
