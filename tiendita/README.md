# Cómo ejecutar la app de Tiendita

## Requisitos previos

- Python 3.10 o superior
- MySQL o MariaDB Server, instalado y corriendo como servicio
- pip (incluido con Python)

## 1. Crear la base de datos

Desde una terminal con acceso al cliente de MySQL:

```bash
mysql -u root -p < schema.sql
```

Esto crea la base `tienditav2` con las tablas `productos`, `inventario`, `usuarios`, `ventas` y `detalleventa`, junto con sus restricciones (NOT NULL, FOREIGN KEY, CHECK y dominio de marcas).

## 2. Instalar dependencias

Desde la carpeta `tiendita_app`:

```bash
pip install -r requirements.txt
```

Esto instala Flask, Flask-SQLAlchemy, PyMySQL, Werkzeug y reportlab.

## 3. Configurar la conexión a la base de datos

Editar `config.py` o definir variables de entorno antes de ejecutar la app:

```bash
export DB_USER=root
export DB_PASSWORD=tu_contraseña
export DB_HOST=localhost
export DB_PORT=3306
export DB_NAME=tienditav2
```

En Windows (PowerShell), usar `set` en lugar de `export`.

## 4. Crear usuarios de prueba

```bash
python seed_usuarios.py
```

Genera dos cuentas:

| Rol       | Usuario                | Contraseña   |
|-----------|-------------------------|--------------|
| Admin     | admin@tiendita.com       | admin123     |
| Empleado  | empleado@tiendita.com    | empleado123  |

## 5. Ejecutar la app

```bash
python app.py
```

La app queda disponible en `http://localhost:5000`.

## Notas

- Cambiar las contraseñas de prueba antes de usar la app fuera de un entorno local.
- El umbral de "stock bajo" en el panel de inventario se ajusta con la variable de entorno `STOCK_BAJO_UMBRAL` (por defecto, 5 unidades).