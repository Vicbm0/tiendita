# Documentación: Actualización del Módulo de Seguridad y Usuarios
**Fecha de actualización:** 07 de Octubre de 2026

Este documento detalla los cambios estructurales realizados en el sistema de gestión de usuarios, roles y permisos. Su objetivo es servir de guía para futuros desarrolladores que necesiten entender cómo opera ahora la arquitectura de seguridad delegada a MariaDB.

---

## 1. Estado Anterior (Cómo estaba el proyecto)

1. **Login y Autenticación:** Se utilizaba directamente la `ClaveEmpleado` (ej. `E00001`) como nombre de usuario para iniciar sesión en MariaDB. Esto obligaba a los usuarios a memorizar claves internas.
2. **Generación de Claves:** Las claves de empleado se generaban simplemente de forma secuencial (`E00001`, `E00002`).
3. **Roles y Permisos:** Los roles estaban "fijos" en el código o en scripts de base de datos. No existía ninguna interfaz gráfica para que un administrador pudiera crear nuevos roles o cambiar los permisos de los roles existentes.
4. **Validación de Permisos:** Si un usuario sin permisos intentaba hacer un cambio, la aplicación mostraba un `sqlalchemy.exc.OperationalError` que crasheaba la vista del usuario.

---

## 2. Nuevo Estado (Implementación Actual)

### 2.1. Desacoplamiento de Usuario y Clave (`Username`)
* **Cambio:** Se introdujo un nuevo campo llamado `Username` en la tabla `usuarios` (ver `models.py` y `schema.sql`).
* **Impacto:** Los empleados ahora pueden iniciar sesión con un nombre amigable (como `fernando_v` o `admin`) mientras que la `ClaveEmpleado` permanece como una llave foránea puramente interna para relacionar las ventas e inventario.

### 2.2. Panel de Gestión de Roles
* **Cambio:** Se construyó una nueva vista completa en `templates/crear_rol.html` y la ruta `/admin/roles` en `app.py`.
* **Impacto:** El administrador puede visualizar todos los roles existentes en la base de datos (dinámicamente). Puede **crear nuevos roles** y **modificar los permisos de los roles existentes** (ej. cambiar el rol `contador` de Básico a Solo Lectura).
* **Lógica DB:** La modificación de permisos se logra ejecutando un `REVOKE ALL PRIVILEGES ON tienditav2.* FROM 'rol'` seguido de un nuevo `GRANT`. El rol principal `admin_role` fue bloqueado por seguridad para evitar su modificación y la pérdida de acceso al sistema.

### 2.3. Asignación Dinámica de Usuarios
* **Cambio:** En la vista `/registro`, el formulario ahora carga en tiempo real la lista de roles existentes en MariaDB.
* **Impacto:** Al registrar a un empleado, si se le asigna un rol normal, hereda estrictamente los privilegios del rol. Si se le asigna un rol de administrador, el backend automáticamente le otorga privilegios globales (`ALL PRIVILEGES ON *.* WITH GRANT OPTION`) para que, a su vez, él pueda crear más usuarios y asignar roles (usando `WITH ADMIN OPTION`).

### 2.4. Generación Inteligente de Claves de Empleado
* **Cambio:** Se reprogramó la función `siguiente_clave_empleado()` en `app.py`.
* **Impacto:** Las claves ahora se arman concatenando la inicial del Rol asignado + las iniciales de los nombres y apellidos. (Ej: Fernando Vazquez Sandoval como Admin resulta en la clave `AFVS`). El sistema incluye un validador que agrega sufijos numéricos (ej. `AFVS1`, `AFVS2`) para evitar colisiones sin superar el límite `VARCHAR(10)`.

### 2.5. Manejo Limpio de Excepciones de Seguridad
* **Cambio:** Se implementó un `@app.errorhandler(OperationalError)` global en `app.py`.
* **Impacto:** Ya no hay "pantallasos" de error de base de datos. Si un rol con permisos de solo lectura intenta hacer un `INSERT` (que no está bloqueado visualmente en el HTML), MariaDB lanza el error `1142`, Flask lo atrapa, revierte la transacción (`rollback`) y devuelve al usuario a su pantalla con una alerta limpia de: *"Error de permisos: Tu rol actual no tiene la autorización..."*.

---

## 3. Archivos Modificados Principales

- `schema.sql`: Agregado el campo `Username` y configuraciones iniciales de `GRANT OPTION` para el admin.
- `models.py`: Añadido el atributo `Username` al modelo ORM `Usuario`.
- `app.py`: Actualización radical de `/registro`, `/login`, la generación de claves y manejo de errores globales.
- `seed_usuarios.py`: Actualizado para inyectar datos de prueba consistentes con la nueva estructura.
- `templates/registro.html`: Formulario actualizado con el campo de usuario y selector dinámico de roles.
- `templates/crear_rol.html`: (NUEVO) Panel frontend para la administración total de los roles.

## 4. Próximos Pasos Sugeridos (Para futuros Devs)
- Modificar las plantillas HTML (usando sentencias de Jinja como `{% if session['rol'] == 'admin_role' %}`) para ocultar físicamente botones de "Eliminar" o "Agregar" a aquellos usuarios cuyos roles sean de solo lectura, mejorando así la UI/UX. (Actualmente la seguridad es infalible a nivel BD, pero visualmente todos los botones siguen mostrándose).
