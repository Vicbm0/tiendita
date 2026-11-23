# Documentación: SQL Procedural (Funciones, Stored Procedures y Triggers)
**Fecha de actualización:** 17 de Noviembre de 2026  
**Sistema:** Sistema POS y Gestión de Tienda de Abarrotes  
**Motor de Base de Datos:** MariaDB 10.4.32 (Motor InnoDB)  
**ORM / Backend:** SQLAlchemy & Flask (Python)

---

## 1. Resumen Ejecutivo
Para delegar lógica de negocio crítica directamente al motor de base de datos **MariaDB** y mantener la integridad junto con el módulo de **Transacciones ACID**, se implementaron las tres herramientas de **SQL Procedural**:

1. **Funciones (`fn_`):** Fragmentos de código SQL que se ejecutan bajo demanda y **siempre devuelven un valor** (escalar).
2. **Stored Procedures (`sp_`):** Fragmentos de código diseñados para ejecutar una o varias tareas completas (pueden o no devolver un valor) e invocar funciones internas.
3. **Triggers / Disparadores (`tr_`):** Fragmentos de código que se disparan de manera **automática** cuando el sistema ejecuta un `INSERT`, `UPDATE` o `DELETE` sobre una tabla específica.

---

## 2. Objetos SQL Procedurales en MariaDB (`schema.sql`)

### 2.1. Funciones (`FUNCTIONS`)

#### `fn_stock(p_sku VARCHAR(10))`
Consulta y devuelve las existencias actuales (`INT`) de un producto en la tabla `inventario` (retornando `0` si no hay registro).
```sql
CREATE FUNCTION fn_stock(p_sku VARCHAR(10)) RETURNS INT
DETERMINISTIC
READS SQL DATA
BEGIN
    DECLARE v_stock INT;
    SET v_stock = 0;
    SET v_stock = (SELECT Cantidad FROM inventario WHERE SKU = p_sku);
    RETURN IFNULL(v_stock, 0);
END
```

#### `fn_status_stock(p_sku VARCHAR(10))`
Reutiliza `fn_stock(p_sku)` para clasificar el estado del inventario del producto (`'Agotado'`, `'Stock Bajo'` cuando `<= 10`, o `'Disponible'`).
```sql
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
END
```

#### `fn_total_venta(p_clave_venta VARCHAR(10))`
Calcula y devuelve el monto total (`DECIMAL(10,2)`) de una venta sumando `Cantidad * Precio` entre `detalleventa` y `productos`.
```sql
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
END
```

---

### 2.2. Disparadores (`TRIGGERS`) — Cobertura Completa DML (`INSERT`, `UPDATE`, `DELETE`)

#### `tr_DescontarInventario` (`AFTER INSERT ON detalleventa`)
Cada vez que se registra una línea en `detalleventa`, descuenta automáticamente `NEW.Cantidad` en la tabla `inventario`.
```sql
CREATE TRIGGER tr_DescontarInventario
AFTER INSERT ON detalleventa
FOR EACH ROW
BEGIN
    UPDATE inventario
    SET Cantidad = Cantidad - NEW.Cantidad
    WHERE SKU = NEW.SKU;
END
```

#### `tr_ActualizarInventario` (`AFTER UPDATE ON detalleventa`)
Cuando se modifica la cantidad vendida de una línea existente en `detalleventa`, ajusta automáticamente la diferencia en `inventario` sumando lo que se había descontado (`OLD.Cantidad`) y restando la nueva cantidad (`NEW.Cantidad`).
```sql
CREATE TRIGGER tr_ActualizarInventario
AFTER UPDATE ON detalleventa
FOR EACH ROW
BEGIN
    UPDATE inventario
    SET Cantidad = Cantidad + OLD.Cantidad - NEW.Cantidad
    WHERE SKU = NEW.SKU;
END
```

#### `tr_DevolverInventario` (`AFTER DELETE ON detalleventa`)
Si se elimina un registro en `detalleventa`, devuelve automáticamente `OLD.Cantidad` a la tabla `inventario`.
```sql
CREATE TRIGGER tr_DevolverInventario
AFTER DELETE ON detalleventa
FOR EACH ROW
BEGIN
    UPDATE inventario
    SET Cantidad = Cantidad + OLD.Cantidad
    WHERE SKU = OLD.SKU;
END
```

---

### 2.3. Procedimientos Almacenados (`STORED PROCEDURES`)

#### `sp_RegistrarDetalleVenta(p_clave_venta, p_sku, p_cantidad)`
Valida el stock disponible usando las funciones `fn_stock` y `fn_status_stock`. Si hay existencias suficientes y el producto ya existía en ese folio, hace `UPDATE` (disparando `tr_ActualizarInventario`); si es nuevo en el folio, hace `INSERT` en `detalleventa` (disparando `tr_DescontarInventario`). Si no alcanza el stock, lanza una excepción con `SIGNAL SQLSTATE '45000'` para abortar y revertir la transacción.
```sql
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
END
```

#### `sp_ReabastecerInventario(p_sku, p_cantidad)`
Valida que la cantidad sea positiva y suma el reabastecimiento en `inventario` (o crea la fila si aún no existía).
```sql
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
END
```

---

## 3. Flujo de Interacción e Integración con la App (`app.py`)

### 3.1. Realizar Venta (`/empleado/venta`, función `realizar_venta`)
📁 **[`app.py`](app.py)** (Líneas 573 a 667) y **[`templates/realizar_venta.html`](templates/realizar_venta.html)**

1. **Lectura previa (`GET`):** Consulta `fn_stock(SKU)` y `fn_status_stock(SKU)` para mostrar en el selector de productos el stock actual y su estatus.
2. **Captura de `MetodoPago`:** Lee `metodo_pago` (`Efectivo` o `Tarjeta`) acorde a la columna `MetodoPago VARCHAR(10)` de la tabla `ventas` (sincronizada también en el modelo `Venta` de `models.py`).
3. **Bloqueo pesimista y encabezado:** Dentro de `with transaccion():`, ejecuta `SELECT Cantidad FROM inventario WHERE SKU = :sku FOR UPDATE`, inserta la fila en `ventas` y llama a `db.session.flush()` para que el folio exista dentro de la transacción activa antes de invocar al procedimiento.
4. **Llamado al Procedimiento + Trigger:** Ejecuta:
   ```python
   db.session.execute(
       text("CALL sp_RegistrarDetalleVenta(:folio, :sku, :cant)"),
       {"folio": folio, "sku": sku, "cant": cantidad},
   )
   ```
   * El procedimiento llama a `fn_stock` y `fn_status_stock`.
   * Al insertar en `detalleventa`, MariaDB dispara automáticamente `tr_DescontarInventario` (por ello Python ya no resta manualmente `inventario.Cantidad`).
5. **Cálculo del total con función SQL:**
   ```python
   total_venta = db.session.execute(
       text("SELECT fn_total_venta(:folio)"),
       {"folio": folio},
   ).scalar() or Decimal("0.00")
   ```
6. **Compatibilidad ACID:** Si ocurre `SIGNAL SQLSTATE '45000'` o la casilla/prueba `simular_fallo`, el context manager `transaccion()` ejecuta `ROLLBACK`, revirtiendo tanto el registro en `ventas` y `detalleventa` como el descuento efectuado por el trigger en `inventario`.

### 3.2. Reabastecer Inventario (`/inventario/reabastecer`, función `reabastecer_inventario`)
📁 **[`app.py`](app.py)** (Líneas 711 a 767)

Ejecuta `CALL sp_ReabastecerInventario(:sku, :cant)` dentro de `with transaccion():` y consulta el stock resultante y su estatus mediante `SELECT fn_stock(:sku)` y `SELECT fn_status_stock(:sku)`.

### 3.3. Paneles de Administración (`/admin/ventas` y `/admin/inventario`)
* **`admin_ventas()`** ([`app.py`](app.py) líneas 773–788 y [`templates/admin_ventas.html`](templates/admin_ventas.html)): Obtiene el total de cada venta directamente con `SELECT ClaveVenta, fn_total_venta(ClaveVenta) FROM ventas` y muestra la columna `MetodoPago` junto con controles por renglón para actualizar o devolver artículos.
* **`actualizar_detalle_venta()`** ([`app.py`](app.py) líneas 791–864, ruta `POST /admin/ventas/detalle/actualizar`): Valida stock disponible con `fn_stock(:sku)` si aumenta la cantidad y ejecuta `UPDATE detalleventa`, disparando automáticamente **`tr_ActualizarInventario`**.
* **`eliminar_detalle_venta()`** ([`app.py`](app.py) líneas 867–908, ruta `POST /admin/ventas/detalle/eliminar`): Ejecuta `DELETE FROM detalleventa`, disparando automáticamente **`tr_DevolverInventario`** para regresar las unidades al stock.
* **`admin_inventario()`** ([`app.py`](app.py) líneas 919–940 y [`templates/admin_inventario.html`](templates/admin_inventario.html)): Consulta `fn_stock(SKU)` y `fn_status_stock(SKU)` para mostrar en la tabla la columna `Estatus (fn_status_stock)`.

### 3.4. Seguridad y Permisos `EXECUTE`
* En `schema.sql` se otorgó `EXECUTE` al rol `'empleado_role'` sobre `tienditav2.*`.
* En `app.py`, tanto `registro()` (líneas 458–459) como `crear_rol()` (líneas 525–526 y 532–533) aseguran el privilegio `GRANT EXECUTE ON tienditav2.*` cuando se crean usuarios o se crean/modifican roles sin `ALL PRIVILEGES`.

---

## 4. Guía de Evaluación y Preguntas Frecuentes para el Examen

### P1: ¿Cuál es la diferencia principal entre una Función y un Stored Procedure en MariaDB?
> **R:** Una **Función** (`CREATE FUNCTION`) siempre debe devolver un valor único mediante `RETURN` y puede invocarse dentro de sentencias `SELECT` (por ejemplo `SELECT fn_stock(SKU)`). Un **Stored Procedure** (`CREATE PROCEDURE`) se ejecuta con `CALL`, se diseña para realizar una o varias tareas operativas (como validaciones e inserciones) y **no necesariamente devuelve un valor**.

### P2: ¿Por qué se usa `db.session.flush()` antes de llamar a `CALL sp_RegistrarDetalleVenta`?
> **R:** Porque `db.session.add(venta)` mantiene el `INSERT` en memoria hasta que SQLAlchemy envía los cambios al motor. Con `flush()`, el registro maestro en `ventas` se envía a MariaDB dentro de la misma transacción abierta (sin hacer `commit` aún), permitiendo que `sp_RegistrarDetalleVenta` inserte en `detalleventa` sin violar la llave foránea `FK_DetalleVenta_Venta`. Si algo falla después, el `ROLLBACK` revierte todo completo.

### P3: ¿Por qué se eliminó la resta `inventario.Cantidad -= cantidad` en Python?
> **R:** Porque el trigger `tr_DescontarInventario` (`AFTER INSERT ON detalleventa`) ya realiza el descuento automáticamente en MariaDB cada vez que se inserta un detalle. Si Python también restara el stock, se descontaría el doble por cada venta.

### P4: ¿Qué pasa con el inventario descontado por el Trigger si falla la venta o se ejecuta un `ROLLBACK`?
> **R:** En InnoDB, los triggers forman parte de la misma transacción que la sentencia que los disparó. Si `sp_RegistrarDetalleVenta` lanza `SIGNAL SQLSTATE '45000'` en el segundo producto o ocurre una excepción en Python, el `ROLLBACK` deshace también todas las actualizaciones que el trigger `tr_DescontarInventario` haya hecho en `inventario`.
