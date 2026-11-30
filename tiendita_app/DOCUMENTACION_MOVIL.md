# Documentación: Despliegue Móvil (Android + Termux + PWA) y Escenarios Multidispositivo
**Fecha de actualización:** 30 de Noviembre de 2026  
**Sistema:** Sistema POS y Gestión de Tienda de Abarrotes (`tiendita_app`)  
**Plataforma Móvil:** Android (Termux + MariaDB + Flask + PWA)

---

## 1. Arquitectura Móvil (¿Cómo funciona la Base de Datos en Android?)

Para conservar al 100% todas las herramientas vistas en clase (**roles y permisos `GRANT`**, **transacciones ACID**, **3 funciones**, **3 triggers DML** y **2 stored procedures**), no se migra a SQLite (ya que SQLite no soporta roles ni procedimientos almacenados).  
En su lugar, se utiliza **MariaDB real dentro de Android mediante Termux** más la interfaz web *responsive* instalable como **PWA** (*Progressive Web App*).

### ¿Por qué Termux + PWA y no un `.apk` con MariaDB adentro?
* En Android, un `.apk` tradicional solo funciona como **cliente (pantalla)**; no puede empaquetar dentro de sí el servidor completo de MariaDB (`mariadbd`).
* **Termux** actúa como un entorno Linux dentro del teléfono (equivalente a XAMPP en Windows), manteniendo encendida la base de datos MariaDB (`tienditav2` en el puerto `3306`) y el backend Flask (puerto `5000`).
* La **PWA** instala un ícono en el celular que abre a pantalla completa como app nativa. Si además se quisiera un `.apk`, este solo sería un envoltorio WebView apuntando a `http://127.0.0.1:5000` o a la IP del servidor.

### Adaptaciones incluidas en el proyecto
* **[`login.html`](templates/login.html) y [`app.py`](app.py):** Permiten elegir en tiempo real el **Servidor de Base de Datos (IP / Host)** (`127.0.0.1` por defecto, o la IP de otra laptop/móvil) y opciones avanzadas (`Puerto` y `Base de Datos`).
* **[`app.py`](app.py) (`__main__`):** Escucha en `0.0.0.0:5000` e imprime la IP local del dispositivo. `reportlab` se volvió opcional para evitar errores en Android si no está compilado.
* **[`config.py`](config.py):** `DB_HOST` usa `"127.0.0.1"` por defecto.
* **[`base.html`](templates/base.html), [`style.css`](static/style.css), [`manifest.json`](static/manifest.json), [`sw.js`](static/sw.js), [`offline.html`](static/offline.html):** Diseño móvil adaptable (menú hamburguesa, tablas con scroll horizontal, botones táctiles), instalación PWA y **pantalla personalizada de espera** cuando el servidor está apagado (con reconexión automática cada 3 segundos).
* **[`schema.sql`](schema.sql):** Crea `'admin'` y `'empleado'` tanto para `'%'` (red) como para `'localhost'` con privilegio `EXECUTE`.

---

## 2. Pasos de Instalación en Android (Primera vez)

### Paso 1: Instalar Termux desde F-Droid
> **Importante:** **NO** instales Termux desde Google Play Store (esa versión está desactualizada y falla al descargar MariaDB y Python).

1. En el navegador de tu Android entra a **`https://f-droid.org/packages/com.termux/`**.
2. Descarga e instala el APK de **Termux** (acepta el permiso de *"Instalar apps desconocidas"* si Android lo solicita).

### Paso 2: Autenticar GitHub y clonar el repositorio
Abre **Termux** en tu celular. Si el repositorio es privado, GitHub no acepta tu contraseña normal en la terminal; autentica usando `gh`:

```bash
pkg update -y && pkg upgrade -y -o Dpkg::Options::="--force-confold"
pkg install -y git gh
gh auth login
```
Responde así a las preguntas de `gh auth login`:
1. *Where do you use GitHub?* → **`GitHub.com`**
2. *Preferred protocol for Git operations?* → **`HTTPS`**
3. *Authenticate Git with your GitHub credentials?* → **`Y`**
4. *How would you like to authenticate?* → **`Login with a web browser`**
5. Abre **`https://github.com/login/device`** en Chrome del celular, ingresa el código de 8 dígitos que mostró Termux y dale **Authorize**.

Ahora clona la rama **`FER`**:
```bash
git clone -b FER https://github.com/Vicbm0/tiendita.git
cd tiendita/tiendita_app
```

### Paso 3: Ejecutar el instalador automático
Dentro de `~/tiendita/tiendita_app` corre:
```bash
bash scripts_movil/setup_termux.sh
```
Este script ([`scripts_movil/setup_termux.sh`](scripts_movil/setup_termux.sh)):
1. Actualiza los paquetes base de Termux (`libc++`, `mariadb`, `python`, `git`).
2. Inicializa MariaDB con `--auth-root-authentication-method=normal`.
3. Enciende MariaDB escuchando en `0.0.0.0:3306`.
4. Importa `schema.sql` y `seed_productos.sql` en la base `tienditav2`.
5. Instala `Flask`, `Flask-SQLAlchemy`, `PyMySQL` y `Werkzeug`.

*(Si ya habías clonado antes y quieres bajar cambios nuevos de GitHub, entra a `~/tiendita` y ejecuta `git pull origin FER`.)*

---

## 3. Uso Diario en Android e Instalación de la PWA

### Paso 1: Prender MariaDB y Flask en Termux
```bash
cd ~/tiendita/tiendita_app
bash scripts_movil/iniciar_termux.sh
```
Verás en pantalla:
* La **IP del móvil** (ej. `192.168.1.45`) y el puerto `3306`.
* `Tiendita POS lista en local: http://127.0.0.1:5000`
* `Tiendita POS en red local (móvil/laptop): http://192.168.1.45:5000`

> **Tip:** Desliza la barra de notificaciones de Android, ubica la notificación de **Termux** y pulsa **"Acquire wakelock"** para evitar que Android pause el servidor cuando cambies de aplicación.

### Paso 2: Instalar el ícono de la App (PWA)
1. Abre **Google Chrome** en tu celular y entra a **`http://127.0.0.1:5000`**.
2. Pulsa el menú **`⋮`** arriba a la derecha → **"Instalar aplicación"** (o *"Agregar a la pantalla principal"*).
3. Se agregará el ícono **Tiendita** en tu teléfono y abrirá a pantalla completa.

### Pantalla de espera cuando el servidor está apagado
Si abres la app instalada desde su ícono antes de prender `iniciar_termux.sh`, el Service Worker ([`static/sw.js`](static/sw.js)) muestra [`static/offline.html`](static/offline.html) con el mensaje **"Esperando conexión con el servidor..."**, recordatorio del comando de inicio y reconexión automática cada **3 segundos** en cuanto enciendas Termux.

---

## 4. Explicación de los Campos de Red en el Login

* **`Servidor de Base de Datos (IP / Host)`** *(por defecto `127.0.0.1`)*: Indica a Flask **en qué dispositivo vive MariaDB**:
  * Usa **`127.0.0.1`** cuando MariaDB corre en el **mismo dispositivo** que Flask (ej. todo en tu celular, o cuando entras desde tu celular al Flask de tu laptop).
  * Usa la **IP del otro equipo** (ej. `192.168.1.45`) cuando Flask corre en un dispositivo y la BD en otro.
* **`Opciones avanzadas: Puerto y Base de Datos`**:
  * **Puerto MariaDB (`3306`):** Cambiar solo si en alguna PC/XAMPP usa otro puerto (ej. `3307`).
  * **Nombre de Base de Datos (`tienditav2`):** Cambiar solo si la base fue importada con otro nombre.

---

## 5. Los 4 Escenarios Multidispositivo

> **Tip para la escuela:** El Wi-Fi escolar suele bloquear la comunicación entre dispositivos (*AP Isolation*). Para demostrar cualquiera de los escenarios de red sin fallos, enciende el **Hotspot / Zona Wi-Fi** de tu celular y conecta ahí tu laptop y el celular de tu compañero (no consume datos móviles para tráfico local).

### Escenario 1: Todo en el mismo móvil (BD + App en Android)
* **Móvil:** `bash scripts_movil/iniciar_termux.sh`.
* **En la app del móvil:** Usuario `admin` / `admin123` (o `empleado` / `empleado123`) y **Servidor BD: `127.0.0.1`**.

### Escenario 2: BD en el móvil → App en la laptop
* **Móvil (BD):** `bash scripts_movil/iniciar_termux.sh` (anota la IP del móvil, ej. `192.168.1.45`).
* **Laptop:** Ejecuta `python app.py` y entra a `http://127.0.0.1:5000`.
* **Login en la laptop:** Pon **Servidor BD: `192.168.1.45`**. La laptop leerá y guardará directamente en la MariaDB del celular.

### Escenario 3: App en el móvil → BD en la laptop (XAMPP / Windows)
* **Laptop (BD):**
  1. Enciende MySQL/MariaDB en XAMPP.
  2. Abre puertos **3306** y **5000** en Firewall de Windows:
     ```powershell
     netsh advfirewall firewall add rule name="MariaDB 3306" dir=in action=allow protocol=TCP localport=3306
     netsh advfirewall firewall add rule name="Flask 5000" dir=in action=allow protocol=TCP localport=5000
     ```
  3. Consulta la IP de la laptop con `ipconfig` (ej. `192.168.1.20`).
* **Móvil:**
  * **Opción A (Flask en Termux → BD de laptop):** Abre `http://127.0.0.1:5000` en el móvil y en **Servidor BD** pon `192.168.1.20`.
  * **Opción B (Móvil como cliente directo de la laptop):** Corre `python app.py` en la laptop y abre `http://192.168.1.20:5000` en Chrome del móvil (con **Servidor BD: `127.0.0.1`**).

### Escenario 4: App en Móvil B → BD en Móvil A
* **Móvil A (BD):** Corre `bash scripts_movil/iniciar_termux.sh` (si comparte hotspot su IP suele ser `192.168.43.1` o la que muestre el script).
* **Móvil B:**
  * **Opción A (sin Termux en Móvil B):** En Chrome de Móvil B abre `http://<IP_MOVIL_A>:5000` (con `Servidor BD = 127.0.0.1`).
  * **Opción B (con Termux en Móvil B):** Corre `python app.py` en Móvil B, abre `http://127.0.0.1:5000` y pon **Servidor BD: `<IP_MOVIL_A>`**.

---

## 6. (Opcional) Empaquetar como `.apk`
Si deseas generar además un `.apk` instalable en Android Studio (*Empty Views Activity*):
* Agrega `<uses-permission android:name="android.permission.INTERNET" />` y `android:usesCleartextTraffic="true"` en `AndroidManifest.xml`.
* Configura un `WebView` con JavaScript habilitado apuntando a `http://127.0.0.1:5000` (Escenario 1 con Termux activo) o a `http://<IP_SERVIDOR>:5000` (Escenarios 3 y 4).
