# Documentación: Despliegue Móvil (Android + Termux + PWA) y Escenarios Multidispositivo
**Fecha de actualización:** 29 de Noviembre de 2026  
**Sistema:** Sistema POS y Gestión de Tienda de Abarrotes (`tiendita_app`)  
**Plataforma Móvil:** Android (Termux + MariaDB + Flask + PWA)

---

## 1. Arquitectura Móvil (Sin perder MariaDB)
Para conservar al 100% las funcionalidades del proyecto (**roles y permisos `GRANT`**, **transacciones ACID**, **3 funciones**, **3 triggers DML** y **2 stored procedures**), no se migra a SQLite: la aplicación corre **MariaDB real dentro de Android** usando **Termux**, junto con el servidor Flask en diseño *responsive* instalable como **PWA** (*Progressive Web App*).

### Mejoras implementadas en el proyecto:
* **`login.html` + `app.py` (`login`):** Ahora permite ingresar la **IP / Host del servidor MariaDB** (`127.0.0.1` por defecto, o la IP de una laptop / otro móvil), además de puerto y nombre de BD en *Opciones avanzadas*.
* **`app.py` (`__main__`):** Escucha en `0.0.0.0:5000` e imprime automáticamente en consola la IP local para conectarse desde otros dispositivos.
* **`config.py`:** `DB_HOST` usa `"127.0.0.1"` por defecto (evita problemas de socket en Android/Windows).
* **`app.py` (`reportlab`):** Se hizo opcional para que en celulares Android no falle el arranque si `reportlab` no está compilado.
* **`base.html`, `style.css`, `manifest.json`, `sw.js`:** Diseño adaptable a celular (menú hamburguesa, tablas con desplazamiento horizontal, botones táctiles) + soporte PWA instalable en Android.
* **`schema.sql`:** Incluye los usuarios `'admin'` y `'empleado'` tanto para `'%'` (red) como para `'localhost'`.

---

## 2. Instalación Única en el Celular Android (Termux)

> **Importante:** Instala **Termux** desde **F-Droid** (`f-droid.org`), no desde Play Store (la versión de Play Store está desactualizada y falla al descargar paquetes).

1. Abre **Termux** en tu Android y clona el repositorio:
   ```bash
   pkg update -y && pkg install -y git
   git clone -b FER https://github.com/Vicbm0/tiendita.git
   cd tiendita/tiendita_app
   ```
2. Ejecuta el script de instalación automática:
   ```bash
   bash scripts_movil/setup_termux.sh
   ```
   Este script instala **MariaDB** y **Python**, inicializa el motor en `0.0.0.0:3306`, carga `schema.sql` y `seed_productos.sql` en `tienditav2`, e instala las librerías de Python.

---

## 3. Cómo Iniciar la App en Android e Instalarla como App (PWA)

1. Cada vez que quieras encender el sistema en el teléfono, abre Termux y ejecuta:
   ```bash
   cd tiendita/tiendita_app
   bash scripts_movil/iniciar_termux.sh
   ```
   Verás en pantalla algo como:
   * `MariaDB activa en puerto 3306 (IP del móvil: 192.168.1.45)`
   * `Tiendita POS lista en local: http://127.0.0.1:5000`
   * `Tiendita POS en red local (móvil/laptop): http://192.168.1.45:5000`
2. Abre **Google Chrome** en el celular y entra a `http://127.0.0.1:5000`.
3. Toca el menú de Chrome (`⋮`) → **"Agregar a la pantalla principal" / "Instalar aplicación"**.
   Quedará un ícono **Tiendita** en tu celular que abre a pantalla completa sin barra de navegador.

---

## 4. Los 4 Escenarios de Uso y Demostración

Todos los dispositivos deben estar en el **mismo Wi-Fi** (o conectados al *hotspot* / zona Wi-Fi compartida de uno de los celulares).

### Escenario 1: Todo en el mismo móvil (Base de Datos + App en Android)
* **En el móvil:** Corre `bash scripts_movil/iniciar_termux.sh`.
* **En la app del móvil:**
  * Usuario: `admin` | Contraseña: `admin123` (o `empleado` / `empleado123`).
  * Servidor BD: `127.0.0.1`.
* **Ventaja:** Funciona 100% autónomo sin laptop ni internet.

### Escenario 2: Base de Datos en el móvil → App corriendo en la laptop
* **En el móvil (BD):** Corre `bash scripts_movil/iniciar_termux.sh` (anota la IP que muestra, ej. `192.168.1.45`).
* **En la laptop:** Arranca `python app.py` y entra en el navegador a `http://127.0.0.1:5000`.
* **En el Login de la laptop:**
  * Usuario: `admin` | Contraseña: `admin123`.
  * **Servidor BD:** `192.168.1.45` (la IP del móvil).
* **Resultado:** La laptop opera directamente contra el MariaDB del teléfono.

### Escenario 3: App en el móvil → Base de Datos en la laptop (XAMPP / Windows)
* **En la laptop (BD):**
  1. Enciende MySQL/MariaDB en XAMPP (verifica que en `my.ini` no tenga `skip-networking` ni `bind-address=127.0.0.1` fijo).
  2. Permite el puerto **3306** (y **5000** si usarás modo cliente web) en el **Firewall de Windows**:
     ```powershell
     netsh advfirewall firewall add rule name="MariaDB 3306" dir=in action=allow protocol=TCP localport=3306
     netsh advfirewall firewall add rule name="Flask 5000" dir=in action=allow protocol=TCP localport=5000
     ```
  3. Averigua la IP de la laptop con `ipconfig` (ej. `192.168.1.20`).
* **En el móvil:**
  * **Opción A (App Flask en el móvil conectada a BD de laptop):** Inicia `python app.py` en Termux, abre `http://127.0.0.1:5000` y en **Servidor BD** escribe `192.168.1.20`.
  * **Opción B (Móvil como cliente directo de Flask en la laptop):** Corre `python app.py` en la laptop y en Chrome del móvil abre `http://192.168.1.20:5000` (con `Servidor BD = 127.0.0.1`, porque Flask corre en la laptop).

### Escenario 4: App en Móvil B → Base de Datos en Móvil A
* **En Móvil A (Servidor BD):** Corre `bash scripts_movil/iniciar_termux.sh` (ej. IP `192.168.43.1` si comparte hotspot).
* **En Móvil B:**
  * **Opción A:** Si solo tiene navegador/PWA, abre `http://192.168.43.1:5000` en Chrome de Móvil B e inicia sesión con `Servidor BD = 127.0.0.1` (la app corre en Móvil A y la BD también).
  * **Opción B:** Si Móvil B también tiene Termux con Flask corriendo local, abre `http://127.0.0.1:5000` en Móvil B y en **Servidor BD** pone `192.168.43.1`.

---

## 5. (Opcional) Generar un archivo `.apk` instalable
Como la aplicación ya cuenta con `manifest.json` y Service Worker (`/sw.js`), si deseas entregar un `.apk` para Android:
1. **Con WebView sencillo en Android Studio:** Crea un proyecto *Empty Views Activity* con permiso `<uses-permission android:name="android.permission.INTERNET" />` y `android:usesCleartextTraffic="true"` en `AndroidManifest.xml`, cargando `http://127.0.0.1:5000` (para Escenario 1 con Termux encendido) o `http://<IP_SERVIDOR>:5000` (para Escenarios 3 y 4).
2. **Con PWABuilder (`pwabuilder.com`):** Si expones temporalmente la app por HTTPS (ej. con túnel), puedes empaquetar el mismo manifest en un paquete Android.
