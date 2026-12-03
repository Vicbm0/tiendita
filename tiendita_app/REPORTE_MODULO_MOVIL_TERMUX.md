# Reporte Técnico: Módulo Móvil en Android (Termux, MariaDB y PWA Multidispositivo)

**Fecha de elaboración:** 03 de Diciembre de 2026  
**Proyecto:** Sistema POS y Gestión de Tienda de Abarrotes (`tiendita_app`)  
**Base de Datos:** `tienditav2` — MariaDB 10.4+ (Motor InnoDB) / MariaDB en Termux Android  
**Backend / Frontend:** Python, Flask, Flask-SQLAlchemy, PyMySQL, HTML5/CSS3 y Progressive Web App (PWA)  
**Repositorio / Rama:** `https://github.com/Vicbm0/tiendita` (Rama `FER`)

---

## 1. Introducción y Objetivos del Módulo

El presente reporte documenta la evolución de la aplicación web de escritorio **Tiendita POS** hacia una solución **móvil funcional en dispositivos Android**, capaz de operar tanto de forma autónoma (con la base de datos alojada dentro del propio teléfono) como en arquitectura **cliente–servidor** a través de red local (Wi-Fi / Hotspot) o internet (datos móviles mediante túneles y VPN).

### Objetivos alcanzados
1. **Ejecutar el gestor relacional completo MariaDB en Android** sin migrar a motores limitados como SQLite, preservando los **roles y permisos (`GRANT`)**, las **transacciones ACID (`SELECT ... FOR UPDATE`, `COMMIT`/`ROLLBACK`)**, las **3 funciones SQL**, los **3 triggers DML (`INSERT`, `UPDATE`, `DELETE`)** y los **2 procedimientos almacenados (`sp_`)**.
2. **Adaptar la interfaz gráfica a pantallas móviles** e incorporar capacidades de **Progressive Web App (PWA)** para instalar la aplicación en la pantalla de inicio de Android con pantalla de espera offline automática.
3. **Permitir la selección dinámica del servidor de base de datos desde el inicio de sesión**, cubriendo múltiples topologías de red (móvil-móvil, móvil-laptop y acceso externo desde datos móviles).
4. **Automatizar la instalación, arranque y consulta de la base de datos en Termux**, documentando las incidencias reales encontradas en dispositivos Android y su solución definitiva.

---

## 2. Justificación Arquitectónica

### ¿Por qué Termux + MariaDB + PWA en lugar de SQLite o un APK independiente?
En Android, las aplicaciones nativas (`.apk`) incorporan de forma predeterminada **SQLite**, un motor de base de datos embebido en archivo local que **no implementa**:
* Gestión multiusuario ni control de privilegios por roles (`CREATE ROLE`, `GRANT`, `REVOKE`, `SHOW GRANTS`).
* Procedimientos almacenados (`CREATE PROCEDURE`) ni funciones definidas por el usuario en SQL procedural (`CREATE FUNCTION`).
* Escucha de red TCP/IP para conexiones concurrentes desde otros equipos.

Dado que **Termux** provee un entorno Linux nativo dentro de Android, fue posible instalar el servidor **MariaDB** real (`mariadbd`) junto con **Python/Flask** dentro del teléfono:
* **La base de datos MariaDB** corre en el puerto `3306` escuchando en `0.0.0.0` (todas las interfaces de red).
* **La aplicación Flask** corre en el puerto `5000` escuchando en `0.0.0.0`, sirviendo la interfaz responsiva e instalable como PWA en Google Chrome.
* Un posible `.apk` basado en *WebView* solo actuaría como envoltorio visual apuntando a la misma URL (`http://127.0.0.1:5000` o la IP remota), por lo que la PWA instalada ofrece exactamente la misma experiencia sin necesidad de compilar un paquete Android adicional.

```mermaid
flowchart LR
    subgraph Android["Celular Android (Termux)"]
        DB[("MariaDB Server\ntienditav2 :3306\n(0.0.0.0)")]
        FLASK["Backend Flask\napp.py :5000\n(0.0.0.0)"]
        PWA["PWA Instalada\nChrome Android\n(127.0.0.1:5000)"]
        FLASK -->|"PyMySQL + SQLAlchemy"| DB
        PWA -->|"HTTP + Service Worker"| FLASK
    end

    LAPTOP["Laptop / Otro Celular\n(Navegador o Flask propio)"]
    TUNEL["Red Local / Hotspot\no Tailscale / Pinggy / Cloudflare"]

    LAPTOP <-->|"Conexión remota"| TUNEL
    TUNEL <-->|"Puerto 3306 (BD) o 5000 (Web)"| Android
```

---

## 3. Cambios Implementados en la Aplicación

### 3.1. Conexión Dinámica a la Base de Datos y Configuración de Red
* **[`config.py`](config.py) (Línea 20):** Se cambió el valor por defecto de `DB_HOST` de `"localhost"` a `"127.0.0.1"`. En entornos Linux/Termux, usar `localhost` intenta conectar mediante socket Unix (`mysqld.sock`), mientras que `127.0.0.1` fuerza una conexión TCP/IP uniforme tanto en Android como en Windows (XAMPP).
* **[`templates/login.html`](templates/login.html) (Líneas 7–31):**
  * Se agregó el campo **`Servidor de Base de Datos (IP / Host)`** (`name="db_host"`, valor por defecto `127.0.0.1`), permitiendo al usuario apuntar en tiempo real a la BD local (`127.0.0.1`) o a la IP de una laptop u otro teléfono sin modificar el código ni reiniciar la app.
  * Se incorporó un bloque colapsable **`Opciones avanzadas: Puerto y Base de Datos`** (`name="db_port"` por defecto `3306` y `name="db_name"` por defecto `tienditav2`), útil cuando se conecta a servidores XAMPP en puertos alternos (ej. `3307`) o a túneles TCP con puerto dinámico.
  * Se conservó `value="{{ usuario or '' }}"` tras errores de inicio y se retiró `required` del campo de contraseña para no bloquear cuentas locales sin contraseña si se llegaran a usar.
* **[`app.py`](app.py) (`login`, líneas 188–360):**
  * Lee `db_host`, `db_port` y `db_name` del formulario `POST` (con respaldo en `app.config`), valida la conexión mediante `pymysql.connect(...)` y reconstruye el *engine* de SQLAlchemy (`_reconstruir_engine`) con las credenciales y host elegidos.
  * Almacena `session["db_host"]`, `session["db_port"]` y `session["db_name"]` para mantener visibilidad del servidor conectado en toda la sesión.
* **[`app.py`](app.py) (Arranque en red, líneas 1359–1381):**
  * Se implementó `_obtener_ip_local()` usando `socket` para detectar automáticamente la IP de la interfaz Wi-Fi/Hotspot activa.
  * En `if __name__ == "__main__":`, Flask escucha por defecto en `FLASK_HOST="0.0.0.0"` y `FLASK_PORT=5000`, imprimiendo en consola tanto la URL local (`http://127.0.0.1:5000`) como la URL de red local (`http://<IP>:5000`).
* **[`app.py`](app.py) (Compatibilidad en Android, líneas 18–27 y 1057–1063):**
  * Se envolvió la importación de `reportlab` en `try ... except ImportError` definiendo la bandera `REPORTLAB_DISPONIBLE`. Si en Android ARM no está instalada la librería de generación de PDF, el sistema arranca normalmente y en `/admin/reporte/pdf` muestra un mensaje amigable en lugar de fallar.

### 3.2. Diseño Responsivo Móvil
* **[`templates/base.html`](templates/base.html) (Líneas 5–76):**
  * Se incorporó `<meta name="viewport" content="width=device-width, initial-scale=1.0">` para escalar correctamente en pantallas de teléfono.
  * Se añadió un botón hamburguesa (`#menu-toggle`) y lógica JavaScript (`.topbar nav.abierto`) para colapsar y desplegar el menú de navegación en móviles.
  * Se agregó la insignia `.bd-badge` en la barra superior (`BD: {{ session.get('db_host', '127.0.0.1') }}`) para confirmar visualmente a qué servidor de base de datos está conectada la sesión activa.
* **[`static/style.css`](static/style.css) (Líneas 4–48 y 234–308):**
  * Se agregaron las clases `.menu-toggle`, `.bd-badge`, `.btn` y `.tabla-wrapper` (`overflow-x: auto; -webkit-overflow-scrolling: touch;`).
  * Se definieron reglas `@media (max-width: 768px)` que apilan tarjetas KPI, formularios (`.formulario`, `.registro-box`, `.form-row`, `.login-box`), pestañas y ajustan los campos `input`, `select` y `button` a tamaño táctil (`min-height: 42px`, `font-size: 16px` para evitar zoom automático en móviles).
* **Contenedores desplazables en tablas:** Se envolvió cada tabla de datos en `<div class="tabla-wrapper">` dentro de:
  * [`templates/admin_ventas.html`](templates/admin_ventas.html)
  * [`templates/admin_inventario.html`](templates/admin_inventario.html)
  * [`templates/admin_empleados.html`](templates/admin_empleados.html)
  * [`templates/consulta.html`](templates/consulta.html)
  * [`templates/reporte.html`](templates/reporte.html)
  * [`templates/realizar_venta.html`](templates/realizar_venta.html) (`#tabla-lineas`)

### 3.3. Progressive Web App (PWA) y Pantalla de Espera Offline
* **Manifiesto e Iconos:**
  * [`static/manifest.json`](static/manifest.json): Define el nombre `"Tiendita POS"`, `short_name: "Tiendita"`, `start_url: "/login"`, `display: "standalone"` (pantalla completa sin barra de URL), color de tema `#2f6f5e` e iconos.
  * [`static/icon.svg`](static/icon.svg), `static/icon-192.png` y `static/icon-512.png`: Iconos vectoriales y PNG (`192x192` y `512x512`) requeridos por Google Chrome en Android para habilitar la opción **"Instalar aplicación"**.
* **Service Worker ([`static/sw.js`](static/sw.js)) y ruta raíz ([`app.py`](app.py#L183-L185)):**
  * Flask expone `/sw.js` desde la raíz para que el Service Worker controle todo el alcance `/` de la aplicación.
  * `sw.js` (`tiendita-pos-v2`) utiliza estrategia *network-first* para archivos estáticos y **nunca intercepta peticiones `POST` ni sirve datos cacheados de MariaDB**, garantizando que el inventario y las ventas siempre reflejen el estado real de la base de datos.
* **Pantalla personalizada cuando el servidor está apagado ([`static/offline.html`](static/offline.html)):**
  * Al abrir la PWA instalada mientras el servidor Flask/Termux aún no se inicia, anteriormente el navegador mostraba una pantalla nativa de error de conexión.
  * Ahora, cuando una petición de navegación (`event.request.mode === "navigate"`) falla, el Service Worker sirve `offline.html` desde caché: una vista autocontenida con la identidad de **Tiendita POS**, spinner animado, recordatorio de los comandos de inicio (`iniciar_termux.sh` / `python app.py`), botón **"Reintentar ahora"** y un sondeo automático cada **3 segundos** (`fetch("/login", { cache: "no-store" })`) que redirige automáticamente al login en cuanto el servidor responde.

---

## 4. Integración en la Base de Datos MariaDB y Scripts de Termux

### 4.1. Ajustes en [`schema.sql`](schema.sql) (Líneas 80–105)
Para asegurar que los usuarios de prueba funcionen tanto por conexión local en Termux (`localhost` / `127.0.0.1`) como por red desde otros equipos (`%`), se configuraron ambos hosts explícitamente junto con el privilegio `EXECUTE` necesario para invocar funciones y procedimientos almacenados:
* `'admin'@'%'` y `'admin'@'localhost'` (contraseña `admin123`, rol por defecto `'admin_role'`).
* `'empleado'@'%'` y `'empleado'@'localhost'` (contraseña `empleado123`, rol por defecto `'empleado_role'` y `GRANT EXECUTE ON tienditav2.*`).

### 4.2. Automatización en Android con Termux (`scripts_movil/`)
1. **[`scripts_movil/setup_termux.sh`](scripts_movil/setup_termux.sh)** *(instalación inicial)*:
   * Ejecuta `pkg update -y`, `pkg upgrade -y -o Dpkg::Options::="--force-confold"` y `pkg install -y mariadb python git`.
   * Inicializa el directorio de datos de MariaDB con `mariadb-install-db --auth-root-authentication-method=normal`.
   * Inicia `mariadbd-safe --bind-address=0.0.0.0` esperando confirmación de `mariadb-admin ping`.
   * Importa automáticamente `schema.sql` y `seed_productos.sql` en `tienditav2`.
   * Instala `Flask`, `Flask-SQLAlchemy`, `PyMySQL` y `Werkzeug` (dejando `reportlab` opcional).
2. **[`scripts_movil/iniciar_termux.sh`](scripts_movil/iniciar_termux.sh)** *(arranque diario)*:
   * Comprueba si MariaDB está activa; si no, la levanta en segundo plano en `0.0.0.0:3306`.
   * Detecta e imprime la IP local del dispositivo móvil y las credenciales de prueba.
   * Ejecuta `python app.py` en `0.0.0.0:5000`.

### 4.3. Cómo Entrar y Visualizar la Base de Datos desde el Móvil
1. **Desde la App (PWA):**
   * Iniciar `bash scripts_movil/iniciar_termux.sh` en Termux (y activar **Acquire wakelock** en la notificación de Termux para evitar suspensión en segundo plano).
   * Abrir `http://127.0.0.1:5000` en Chrome Android (o instalar la PWA desde `⋮ → Instalar aplicación`).
   * Iniciar sesión con `admin` / `admin123` (o `empleado` / `empleado123`) y `Servidor BD = 127.0.0.1`.
2. **Desde la Terminal de Termux (CLI de MariaDB):**
   ```bash
   mariadb -u admin -padmin123 tienditav2
   ```
   Dentro del cliente pueden consultarse tablas (`SELECT * FROM inventario\G`), disparadores (`SHOW TRIGGERS\G`), rutinas (`SHOW FUNCTION STATUS WHERE Db = 'tienditav2'\G`) y funciones (`SELECT SKU, fn_stock(SKU), fn_status_stock(SKU) FROM productos;`). El modificador `\G` formatea las filas verticalmente para pantallas angostas.
3. **Con Interfaz Web Gráfica en el Celular (Adminer):**
   Instalando PHP (`pkg install -y php`) y ejecutando `php -S 0.0.0.0:8080 -t ~/adminer`, se puede administrar visualmente la BD desde Chrome en `http://127.0.0.1:8080`.
4. **Desde PC (MySQL Workbench / DBeaver / HeidiSQL):**
   Conectando a la IP del móvil (red local, Tailscale o túnel TCP) en el puerto correspondiente con `admin` / `admin123`.

---

## 5. Escenarios de Conectividad Soportados

### 5.1. Escenarios en Red Local (Mismo Wi-Fi o Hotspot del Celular)
> **Nota operativa:** En redes escolares con *AP Isolation* (aislamiento entre clientes), activar el **Hotspot / Zona Wi-Fi** del teléfono permite conectar la laptop y otros móviles directamente sin consumir datos móviles para el tráfico local.

| Escenario | Ubicación de MariaDB | Ubicación de Flask / Cliente | Configuración en Login (`Servidor BD`) |
| :--- | :--- | :--- | :--- |
| **1. Autónomo en Móvil** | Celular Android (Termux) | Mismo Celular (PWA / Chrome) | `127.0.0.1` |
| **2. BD en Móvil → App en Laptop** | Celular Android (Termux `:3306`) | Laptop (`python app.py`) | `<IP_DEL_MOVIL>` (ej. `192.168.1.45`) |
| **3. App en Móvil → BD en Laptop** | Laptop (XAMPP `:3306` con regla en Firewall) | Opción A: Flask en Termux<br>Opción B: Chrome móvil a `http://<IP_LAPTOP>:5000` | Opción A: `<IP_LAPTOP>`<br>Opción B: `127.0.0.1` |
| **4. Móvil B → BD en Móvil A** | Móvil A (Termux `:3306`) | Opción A: Chrome de Móvil B a `http://<IP_MOVIL_A>:5000`<br>Opción B: Flask en Móvil B | Opción A: `127.0.0.1`<br>Opción B: `<IP_MOVIL_A>` |

### 5.2. Conectividad desde Cualquier Red Externa con Datos Móviles (Superando CG-NAT)
Las operadoras de telefonía celular utilizan **CG-NAT** y bloquean conexiones TCP entrantes hacia la IP pública asignada al teléfono. Para que un equipo externo en otra red pueda conectarse a la BD o app alojada en el celular con datos móviles, se validaron tres soluciones sin modificar el código:
1. **Tailscale (VPN privada — recomendado para acceso directo a BD `3306`):** Instala Tailscale en el teléfono y en la laptop con la misma cuenta; asigna una IP privada fija (`100.x.y.z`) que se ingresa directamente en `Servidor BD` del Login o en DBeaver/Workbench.
2. **Pinggy por SSH (túnel TCP temporal sin instalar software en la PC cliente):** Desde Termux se ejecuta `ssh -p 443 -R0:127.0.0.1:3306 tcp@a.pinggy.io`, obteniendo un host y puerto público temporal que se colocan en `Servidor BD` y en `Opciones avanzadas → Puerto MariaDB`.
3. **Cloudflare Tunnel (`cloudflared`):** Mediante `cloudflared tunnel --url http://127.0.0.1:5000` en una segunda sesión de Termux, expone la aplicación web en una URL pública HTTPS (`*.trycloudflare.com`) accesible desde cualquier navegador externo.

---

## 6. Bitácora de Incidencias Resueltas Durante la Implementación Móvil

Durante las pruebas reales en Android se identificaron y resolvieron los siguientes problemas:

1. **Termux desactualizado en Google Play Store:** La versión de Play Store falla al instalar paquetes actuales; se documentó la instalación obligatoria desde **F-Droid**.
2. **Fallo de clonado en repositorio privado de GitHub:** GitHub no acepta contraseñas tradicionales por HTTPS en terminal; se integró la autenticación oficial mediante GitHub CLI (`pkg install -y gh && gh auth login`) vía navegador.
3. **Error de enlazado en `mariadbd` (`cannot locate symbol "_ZNSt6__ndk113__hash_memoryEPKvm"`):** Ocurrió por incompatibilidad entre el paquete reciente de `mariadb` y la versión inicial de `libc++` en Termux recién instalado. Se corrigió incorporando `pkg upgrade -y -o Dpkg::Options::="--force-confold"` antes de instalar paquetes en `setup_termux.sh`.
4. **Error de autenticación en inicialización (`ERROR 1698: Access denied for user 'root'@'localhost'`):** En versiones recientes de MariaDB para Termux, `mariadb-install-db` habilita por defecto `unix_socket` bloqueando a `mariadb -u root` sin permisos root de Android. Se resolvió agregando el parámetro `--auth-root-authentication-method=normal` en `setup_termux.sh`.
5. **Mirror inaccesible al instalar `cloudflared` (`none of the mirrors are accessible`):** El repositorio predeterminado en Asia presentaba bloqueos en red local; se resolvió cambiando el origen con `termux-change-repo` (Norteamérica / Grimler).
6. **Pantalla de error del navegador cuando el servidor está apagado:** Se resolvió implementando `static/offline.html` cacheado por el Service Worker `static/sw.js` con auto-reconexión cada 3 segundos.

---

## 7. Resumen de Archivos Agregados y Modificados en el Módulo

| Archivo | Tipo | Función en el Módulo Móvil |
| :--- | :--- | :--- |
| [`config.py`](config.py) | Modificado | Configura `DB_HOST` por defecto en `"127.0.0.1"`. |
| [`app.py`](app.py) | Modificado | Login con host/puerto/BD dinámicos, ruta `/sw.js`, `reportlab` opcional y arranque en `0.0.0.0:5000` con detección de IP local. |
| [`schema.sql`](schema.sql) | Modificado | Usuarios `'admin'` y `'empleado'` habilitados en `'%'` y `'localhost'` con permiso `EXECUTE`. |
| [`templates/login.html`](templates/login.html) | Modificado | Campos de `Servidor BD (IP / Host)` y `Opciones avanzadas` (`Puerto` y `BD`). |
| [`templates/base.html`](templates/base.html) | Modificado | Viewport móvil, menú hamburguesa, badge `BD`, enlaces PWA y registro de Service Worker. |
| [`static/style.css`](static/style.css) | Modificado | Estilos responsivos `@media (max-width: 768px)` y `.tabla-wrapper`. |
| `templates/admin_*.html`, `consulta.html`, `reporte.html`, `realizar_venta.html` | Modificados | Envoltorio `.tabla-wrapper` para desplazamiento táctil horizontal en móvil. |
| [`static/manifest.json`](static/manifest.json), [`static/icon.svg`](static/icon.svg), `icon-192.png`, `icon-512.png` | Nuevos | Metadatos e iconos para instalar Tiendita POS como PWA en Android. |
| [`static/sw.js`](static/sw.js) | Nuevo | Service Worker *network-first* con respaldo de navegación offline. |
| [`static/offline.html`](static/offline.html) | Nuevo | Pantalla de espera con guía de inicio y reconexión automática al servidor. |
| [`scripts_movil/setup_termux.sh`](scripts_movil/setup_termux.sh) | Nuevo | Script de instalación completa en Termux (MariaDB + BD + dependencias Python). |
| [`scripts_movil/iniciar_termux.sh`](scripts_movil/iniciar_termux.sh) | Nuevo | Script de arranque diario de MariaDB y Flask en Android. |
| [`DOCUMENTACION_MOVIL.md`](DOCUMENTACION_MOVIL.md) | Nuevo | Manual operativo rápido de instalación, uso y escenarios en Android. |

---

## 8. Conclusiones

La implementación del módulo móvil en **Android con Termux, MariaDB y PWA** permitió llevar el sistema **Tiendita POS** a dispositivos móviles sin sacrificar ninguna característica relacional ni de seguridad del motor MariaDB. Gracias al selector dinámico de servidor en el login, al soporte multidispositivo en red local/datos móviles y a la automatización mediante scripts, la aplicación puede operar de forma autónoma en un teléfono o integrarse en tiempo real con laptops y otros celulares manteniendo la integridad transaccional ACID y la lógica SQL procedural en la base de datos.
