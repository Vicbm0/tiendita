# Documentación: Implementación de Transacciones ACID en la Tiendita
**Fecha de actualización:** 28 de Octubre de 2026  
**Sistema:** Sistema POS y Gestión de Tienda de Abarrotes  
**Motor de Base de Datos:** MariaDB 10.4 (Motor InnoDB)  
**ORM / Backend:** SQLAlchemy & Flask (Python)

---

## 1. Resumen Ejecutivo
Para garantizar la integridad y consistencia de los datos ante fallas de red, errores de lógica o concurrencia de múltiples usuarios, se implementó un sistema integral de **Transacciones ACID** (Atomicidad, Consistencia, Aislamiento y Durabilidad).

Toda operación que modifique datos críticos (ventas, stock de inventario, catálogo y usuarios) está obligada a ejecutarse dentro de un bloque transaccional atómico:
* **Si todo sale bien:** Se confirma permanentemente en MariaDB con un `COMMIT`.
* **Si ocurre cualquier falla o excepción:** Se revierte inmediatamente con un `ROLLBACK`, dejando la base de datos exactamente en el estado en que estaba antes de iniciar.

---

## 2. El Núcleo Transaccional (`models.py`)

El corazón de este mecanismo es el Administrador de Contexto (`contextmanager`) definido en:
📁 **[`models.py`](models.py)** (Líneas 9 a 26)

```python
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
            db.session.rollback()  # Libera bloqueos de lectura y snapshot de InnoDB
        else:
            db.session.commit()    # Confirma atómicamente todos los cambios en MariaDB
    except Exception:
        db.session.rollback()      # Deshace todos los cambios pendientes ante cualquier error
        raise
```

### ¿Por qué se diseñó así?
1. **Evita transacciones abiertas "huérfanas":** En Python, si ocurre un error dentro de una transacción sin `try/except`, la sesión de base de datos puede quedarse bloqueada o con cambios a medias en memoria.
2. **Soporte de lectura limpia (`read_only=True`):** En MariaDB InnoDB, las consultas `SELECT` abren una vista de lectura (snapshot). Al cerrar con `rollback()`, se asegura que la conexión vuelva limpia al pool sin acumular memoria ni bloqueos compartidos.

---

## 3. Módulos donde se utilizan las Transacciones

### 3.1. Realizar Venta (El flujo transaccional más crítico)
📁 **[`app.py`](app.py)** (Ruta `/empleado/venta`, función `realizar_venta`)

Una venta involucra múltiples tablas al mismo tiempo: `ventas`, `detalleventa` e `inventario`. Si una falla, ninguna debe guardarse.

```python
with transaccion():
    # 1. Bloqueo pesimista de filas en inventario y verificación estricta de stock
    lineas_procesadas = []
    for sku, cantidad in lineas:
        producto = Producto.query.filter_by(SKU=sku).first()
        if not producto:
            raise ValueError(f"El producto con SKU '{sku}' no existe en la base de datos.")

        # with_for_update() emite un SELECT ... FOR UPDATE en MariaDB
        inventario = (
            Inventario.query.filter_by(SKU=sku)
            .with_for_update()
            .first()
        )
        if inventario is None or inventario.Cantidad < cantidad:
            exist = inventario.Cantidad if inventario else 0
            raise ValueError(
                f"Stock insuficiente para '{producto.Nombre}'. "
                f"Existencias actuales: {exist}, Solicitadas: {cantidad}."
            )

        subtotal = Decimal(str(producto.Precio)) * cantidad
        total_venta += subtotal
        lineas_procesadas.append((sku, cantidad, inventario))

    # 2. Generación del folio de venta
    folio = siguiente_folio("V", "ClaveVenta", Venta)

    # 3. Registrar venta principal
    venta = Venta(
        ClaveVenta=folio,
        FechaHora=datetime.now(),
        ClaveEmpleado=session["clave_empleado"],
    )
    db.session.add(venta)

    # 4. Registrar detalle de venta y descontar inventario
    for sku, cantidad, inventario in lineas_procesadas:
        db.session.add(
            DetalleVenta(ClaveVenta=folio, SKU=sku, Cantidad=cantidad)
        )
        inventario.Cantidad -= cantidad
```

#### Propiedades ACID demostradas aquí:
* **Atomicidad:** Se inserta 1 registro en `ventas`, N registros en `detalleventa` y se descuentan N existencias en `inventario`. Si el servidor se apaga o falla a mitad, **nada** se guarda.
* **Consistencia:** Si se solicita más cantidad de la disponible (`Cantidad < cantidad`), se lanza una excepción y la transacción se aborta de inmediato sin alterar el stock.
* **Aislamiento (Concurrencia):** El método `.with_for_update()` ejecuta `SELECT ... FOR UPDATE` a nivel de fila en InnoDB. Si dos cajeros intentan cobrar la última unidad de un producto al mismo tiempo, el segundo cajero espera a que termine la transacción del primero, evitando la sobreventa (condición de carrera).
* **Durabilidad:** Al llamar a `db.session.commit()`, MariaDB escribe los cambios en el archivo `ibdata` / Redo Log de InnoDB, garantizando que no se pierdan.

---

### 3.2. Reabastecimiento de Inventario
📁 **[`app.py`](app.py)** (Ruta `/inventario/reabastecer`, función `reabastecer_inventario`)

```python
with transaccion():
    producto = Producto.query.filter_by(SKU=sku).first()
    if not producto:
        raise ValueError("El producto seleccionado no existe.")

    inventario = Inventario.query.filter_by(SKU=sku).with_for_update().first()
    if not inventario:
        inventario = Inventario(SKU=sku, Cantidad=0)
        db.session.add(inventario)

    inventario.Cantidad += cantidad
```
* **Garantía:** El incremento de stock se hace con bloqueo pesimista para evitar que lecturas o ventas simultáneas lean un stock inconsistente.

---

### 3.3. Alta de Productos en Catálogo
📁 **[`app.py`](app.py)** (Ruta `/empleado/producto`, función `agregar_producto`)

```python
with transaccion():
    producto = Producto(SKU=sku, Nombre=nombre, Precio=precio_val, Marca=marca)
    db.session.add(producto)
    db.session.add(Inventario(SKU=sku, Cantidad=max(cantidad_val, 0)))
```
* **Garantía:** No puede existir un producto registrado en `productos` sin su fila correspondiente en `inventario`. Ambas inserciones son indivisibles (atómicas).

---

### 3.4. Registro de Usuarios y Empleados
📁 **[`app.py`](app.py)** (Ruta `/registro`, función `registro`)

```python
with transaccion():
    nuevo_usuario = Usuario(
        ClaveEmpleado=clave,
        Username=username,
        Nombre1=nombre1,
        Nombre2=nombre2 or None,
        ApellidoP=apellido_p,
        ApellidoM=apellido_m or None,
        Telefono=telefono,
        Email=email or None,
    )
    db.session.add(nuevo_usuario)
```
* **Garantía:** El usuario en la tabla interna de la base de datos se guarda bajo control transaccional antes de proceder con los permisos de MariaDB.

---

### 3.5. Transacciones de Solo Lectura (`read_only=True`)
Utilizado en vistas de consulta (ej. catálogo de venta, inventario, dashboard):
```python
with transaccion(read_only=True):
    productos = Producto.query.order_by(Producto.Nombre).all()
```
* **Garantía:** Mantiene consistencia de lectura sin mantener bloqueos ni dejar la sesión en un estado transaccional sucio.

---

## 4. Guía de Evaluación y Preguntas Frecuentes para el Examen

### P1: ¿Qué es una transacción en base de datos?
> **R:** Es un conjunto de una o más operaciones SQL ejecutadas como una sola unidad lógica e indivisible de trabajo. O se ejecutan todas con éxito (`COMMIT`) o ninguna surte efecto (`ROLLBACK`).

### P2: ¿Dónde se define el Commit y el Rollback en el código?
> **R:** En el archivo `models.py`, dentro de la función generadora `transaccion()`. Utiliza `try: ... db.session.commit()` para confirmar, y `except: db.session.rollback()` para revertir automáticamente en caso de cualquier error.

### P3: ¿Cómo se maneja la concurrencia entre dos empleados vendiendo el mismo producto?
> **R:** Con bloqueo pesimista a nivel de fila (`SELECT ... FOR UPDATE`), implementado en SQLAlchemy mediante `.with_for_update()`. InnoDB bloquea la fila del producto en la tabla `inventario` hasta que termine la transacción del primer cajero, impidiendo lecturas sucias y sobreventa.

### P4: ¿Cómo comprobarías que el Rollback funciona en vivo?
> **R:** Si se intenta vender una cantidad mayor a las existencias disponibles (ej. pedir 100 Sabritas cuando solo hay 50), el sistema lanza un error de validación, ejecuta `ROLLBACK` y la tabla `ventas` no guarda ningún registro, mientras que `inventario` permanece intacto.
