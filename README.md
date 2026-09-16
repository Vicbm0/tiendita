# Tiendita Abarrotes - Sistema POS y Administración

Este es un sistema web de Punto de Venta (POS) y panel de administración para una tienda de abarrotes. Está desarrollado con Python (Flask), MariaDB y HTML/CSS/JS nativo.

## Requisitos Previos

Para poder ejecutar este proyecto en tu computadora, debes tener instalado lo siguiente:

1. **Python 3.x**: [Descargar aquí](https://www.python.org/downloads/)
2. **MariaDB o MySQL**: [Descargar MariaDB](https://mariadb.org/download/) o usar entornos como XAMPP/WAMP.

## Instrucciones de Instalación

Sigue estos pasos para clonar y correr el proyecto en tu máquina local:

### 1. Clonar el repositorio
Descarga los archivos o clona el repositorio apuntando directamente a esta versión usando Git:
```bash
git clone -b feature/estadisticas-admin https://github.com/Vicbm0/tiendita.git
cd tiendita
```

### 2. Instalar las dependencias de Python
Abre una terminal en la carpeta del proyecto e instala las librerías necesarias ejecutando:
```bash
pip install flask pymysql werkzeug
```

### 3. Configurar la Base de Datos
1. Abre tu gestor de base de datos (phpMyAdmin, DBeaver, MySQL Workbench, o la consola).
2. Abre el archivo `esquema.sql` que viene incluido en este proyecto.
3. Ejecuta todo el código SQL del archivo. Esto creará automáticamente la base de datos llamada `tiendita`, construirá todas las tablas e insertará un usuario administrador por defecto.

*(Nota: El archivo `app.py` asume que tu usuario de base de datos es `root` y que no tiene contraseña. Si tu base de datos tiene contraseña, deberás editar la línea `password=''` dentro de la función `get_db_connection()` en `app.py`).*

### 4. Iniciar el Servidor
Ejecuta el archivo principal de Python para iniciar el servidor web local:
```bash
python app.py
```

### 5. Usar el Sistema
Abre tu navegador web y entra a la siguiente dirección:
**http://127.0.0.1:5000**

Inicia sesión con las credenciales por defecto del Administrador:
- **Usuario:** `admin`
- **Contraseña:** `12345`

---

## Estructura de la Base de Datos (Relacional)
El proyecto cuenta con 4 tablas principales en SQL puro (sin ORMs):
- `empleados`: Manejo de accesos y roles (Soft delete soportado).
- `producto`: Inventario principal.
- `venta`: Registro de los tickets generales.
- `detalleventa`: El desglose de los artículos vendidos en cada ticket (Inner Joins).
