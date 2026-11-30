import io
import os
import socket
from datetime import datetime
from decimal import Decimal
from functools import wraps
from urllib.parse import quote_plus

import pymysql
from flask import (
    Flask,
    flash,
    redirect,
    render_template,
    request,
    send_file,
    send_from_directory,
    session,
    url_for,
)
try:
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import letter
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.lib.units import cm
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    REPORTLAB_DISPONIBLE = True
except ImportError:
    REPORTLAB_DISPONIBLE = False
from sqlalchemy import create_engine, text

from config import Config
from models import (
    DetalleVenta,
    Inventario,
    Producto,
    Usuario,
    Venta,
    db,
    transaccion,
)

app = Flask(__name__)
app.config.from_object(Config)
db.init_app(app)

MARCAS_VALIDAS = ["Sabritas", "Bimbo", "Gamesa", "Marinela", "Coca-Cola", "Lala", "Barcel", "OTRA"]

# Tablas y columnas permitidas para el módulo de consultas dinámicas.
# Whitelisting evita construir SQL con nombres arbitrarios que vengan del formulario.
TABLAS_CONSULTA = {
    "productos": {"model": Producto, "columnas": ["SKU", "Nombre", "Precio", "Marca"]},
    "inventario": {"model": Inventario, "columnas": ["SKU", "Cantidad"]},
    "usuarios": {
        "model": Usuario,
        "columnas": [
            "ClaveEmpleado",
            "Nombre1",
            "Nombre2",
            "ApellidoP",
            "ApellidoM",
            "Telefono",
            "Email",
        ],
    },
    "ventas": {"model": Venta, "columnas": ["ClaveVenta", "FechaHora", "ClaveEmpleado", "MetodoPago"]},
    "detalleventa": {"model": DetalleVenta, "columnas": ["ClaveVenta", "SKU", "Cantidad"]},
}

OPERADORES = {
    "=": "=",
    "!=": "!=",
    ">": ">",
    "<": "<",
    ">=": ">=",
    "<=": "<=",
    "LIKE": "LIKE",
}

FUNCIONES_AGREGADAS = {
    "COUNT": "COUNT",
    "SUM": "SUM",
    "AVG": "AVG",
    "MIN": "MIN",
    "MAX": "MAX",
}



# ---------------------------------------------------------------
# Función auxiliar: reconstruir el engine de SQLAlchemy con las
# credenciales que el usuario ingresó en el formulario de login.
# ---------------------------------------------------------------
def _reconstruir_engine(host, port, db_name, user, password):
    """Reemplaza el engine activo de SQLAlchemy con uno nuevo.

    Debe llamarse después de verificar las credenciales con pymysql,
    antes de realizar cualquier query ORM en la sesión del usuario.
    """
    encoded_pwd = quote_plus(password) if password else ""
    user_pass = f"{user}:{encoded_pwd}" if encoded_pwd else user
    nueva_uri = f"mysql+pymysql://{user_pass}@{host}:{port}/{db_name}"

    # Cerrar la sesión actual para desligar cualquier transacción pendiente
    db.session.remove()

    # Reemplazar el engine en la extensión de Flask-SQLAlchemy
    nuevo_engine = create_engine(nueva_uri, pool_pre_ping=True)
    db.engine.dispose()
    app.extensions["sqlalchemy"].engines[None] = nuevo_engine

    # Mantener app.config sincronizado (útil para el módulo de registro)
    app.config["SQLALCHEMY_DATABASE_URI"] = nueva_uri
    app.config["DB_HOST"] = host
    app.config["DB_PORT"] = port
    app.config["DB_NAME"] = db_name
    app.config["DB_USER"] = user
    app.config["DB_PASSWORD"] = password


# ---------------------------------------------------------------
# Decoradores de autenticación
# ---------------------------------------------------------------
def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        engine_activo = app.extensions.get("sqlalchemy", {}).engines.get(None)
        es_sqlite = engine_activo and engine_activo.url.drivername.startswith("sqlite")

        if "clave_empleado" not in session or es_sqlite:
            session.clear()
            flash("Tu sesión ha expirado o el servidor se reinició. Por favor inicia sesión nuevamente.", "warning")
            return redirect(url_for("login"))
        return view(*args, **kwargs)

    return wrapped


def admin_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if session.get("rol") != "admin":
            flash("No tienes permiso para ver esa sección.", "danger")
            return redirect(url_for("dashboard"))
        return view(*args, **kwargs)

    return wrapped


def siguiente_folio(prefijo, columna, modelo):
    ultimo = db.session.query(db.func.count()).select_from(modelo).scalar() or 0
    return f"{prefijo}{ultimo + 1:05d}"


def siguiente_clave_empleado(rol, nombre1, nombre2, apellido_p, apellido_m):
    # 1. Primera letra del rol (ej. 'a' de admin_role -> 'A')
    inicial_rol = rol.strip()[0].upper() if rol else "E"
    
    # 2. Iniciales de los nombres y apellidos
    iniciales = ""
    for parte in [nombre1, nombre2, apellido_p, apellido_m]:
        if parte:
            iniciales += parte.strip()[0].upper()
            
    base_clave = f"{inicial_rol}{iniciales}"
    
    # 3. Validar colisiones y longitud máxima de 10 caracteres (límite VARCHAR(10))
    clave = base_clave[:10]
    num = 1
    while Usuario.query.get(clave):
        sufijo = str(num)
        max_base_len = 10 - len(sufijo)
        clave = f"{base_clave[:max_base_len]}{sufijo}"
        num += 1
        
    return clave


# ---------------------------------------------------------------
# Autenticación, PWA y Registro
# ---------------------------------------------------------------
@app.route("/sw.js")
def service_worker():
    return send_from_directory(app.static_folder, "sw.js", mimetype="application/javascript")


@app.route("/", methods=["GET"])
def index():
    return redirect(url_for("login"))


@app.route("/login", methods=["GET", "POST"])
def login():
    default_host = app.config.get("DB_HOST", "127.0.0.1") or "127.0.0.1"
    default_port = int(app.config.get("DB_PORT", 3306) or 3306)
    default_name = app.config.get("DB_NAME", "tienditav2") or "tienditav2"

    if request.method == "POST":
        login_input = request.form.get("usuario", "").strip()
        contrasena = request.form.get("contrasena", "")
        db_host = request.form.get("db_host", "").strip() or default_host
        db_port_raw = request.form.get("db_port", "").strip()
        try:
            db_port = int(db_port_raw) if db_port_raw else default_port
        except ValueError:
            db_port = default_port
        db_name = request.form.get("db_name", "").strip() or default_name

        ctx_login = {
            "usuario": login_input,
            "db_host": db_host,
            "db_port": db_port,
            "db_name": db_name,
        }

        if not login_input:
            flash("Ingresa tu usuario de base de datos.", "warning")
            return render_template("login.html", **ctx_login)

        # Candidatos de usuario de base de datos:
        # 1. El identificador directo ingresado (ej. 'admin', 'empleado', 'E00001', 'E00002')
        # 2. Si ingresó un correo electrónico, buscar la clave de empleado asociada
        candidatos_db_user = [login_input]

        conn = None
        db_user_conectado = None
        ultimo_error = None

        for db_user in candidatos_db_user:
            try:
                conn = pymysql.connect(
                    host=db_host,
                    port=db_port,
                    user=db_user,
                    password=contrasena,
                    database=db_name,
                    connect_timeout=5,
                )
                db_user_conectado = db_user
                break
            except pymysql.err.OperationalError as e:
                ultimo_error = e
            except Exception as e:
                ultimo_error = e

        if not conn:
            code = ultimo_error.args[0] if (ultimo_error and len(ultimo_error.args) > 0) else 0
            msg = ultimo_error.args[1] if (ultimo_error and len(ultimo_error.args) > 1) else str(ultimo_error)
            if code == 1045:
                flash("Usuario o contraseña de base de datos incorrectos.", "danger")
            elif code in (2002, 2003):
                flash(f"No se pudo conectar al servidor de base de datos ({db_host}:{db_port}). Verifica que esté en línea y accesible.", "danger")
            else:
                flash(f"Error al conectar a la base de datos: {msg}", "danger")
            return render_template("login.html", **ctx_login)

        # Inspeccionar privilegios y roles asignados en el gestor MySQL
        rol = "empleado"
        try:
            with conn.cursor() as cur:
                cur.execute("SHOW GRANTS")
                grants = [str(row[0]).upper() for row in cur.fetchall()]

            es_admin = any(
                ("ADMIN_ROLE" in g)
                or ("ALL PRIVILEGES" in g)
                or ("SUPER" in g)
                or ("GRANT OPTION" in g)
                or ("'ADMIN'" in g)
                for g in grants
            )
            if es_admin or db_user_conectado.lower() in ("root", "admin", "e00001"):
                rol = "admin"
            else:
                rol = "empleado"
        except Exception:
            if db_user_conectado.lower() in ("root", "admin", "e00001"):
                rol = "admin"
            else:
                rol = "empleado"
        finally:
            conn.close()

        # Reconstruir el engine de SQLAlchemy con las credenciales del login
        # para que el ORM use la misma conexión autenticada.
        try:
            _reconstruir_engine(db_host, db_port, db_name, db_user_conectado, contrasena)
            orm_disponible = True
        except Exception as e_engine:
            flash(f"Error al conectar con la base de datos MariaDB: {e_engine}", "danger")
            return render_template("login.html", **ctx_login)

        # Asociar la sesión con el registro del empleado (garantizando FK válida para ventas)
        empleado_encontrado = None
        if orm_disponible:
            try:
                empleado_encontrado = Usuario.query.filter(
                    (Usuario.Email == login_input) | (Usuario.Username == login_input)
                ).first()
                if not empleado_encontrado:
                    empleado_encontrado = Usuario.query.filter(
                        (Usuario.Username == db_user_conectado) | (Usuario.Email == db_user_conectado)
                    ).first()
            except Exception:
                empleado_encontrado = None

        if empleado_encontrado:
            clave_empleado = empleado_encontrado.ClaveEmpleado
            nombre_mostrar = empleado_encontrado.nombre_completo
        else:
            if rol == "admin":
                try:
                    primer_admin = Usuario.query.filter_by(ClaveEmpleado="E00001").first() if orm_disponible else None
                except Exception:
                    primer_admin = None
                if primer_admin:
                    clave_empleado = primer_admin.ClaveEmpleado
                    nombre_mostrar = primer_admin.nombre_completo
                else:
                    try:
                        primer = Usuario.query.first() if orm_disponible else None
                    except Exception:
                        primer = None
                    clave_empleado = primer.ClaveEmpleado if primer else "E00001"
                    nombre_mostrar = primer.nombre_completo if primer else db_user_conectado
            else:
                try:
                    primer_emp = Usuario.query.filter_by(ClaveEmpleado="E00002").first() if orm_disponible else None
                except Exception:
                    primer_emp = None
                if primer_emp:
                    clave_empleado = primer_emp.ClaveEmpleado
                    nombre_mostrar = primer_emp.nombre_completo
                else:
                    try:
                        primer = Usuario.query.first() if orm_disponible else None
                    except Exception:
                        primer = None
                    clave_empleado = primer.ClaveEmpleado if primer else db_user_conectado[:10]
                    nombre_mostrar = primer.nombre_completo if primer else db_user_conectado

        session["clave_empleado"] = clave_empleado
        session["rol"] = rol
        session["nombre"] = nombre_mostrar
        session["db_user"] = db_user_conectado
        session["db_host"] = db_host
        session["db_port"] = db_port
        session["db_name"] = db_name

        flash(f"Bienvenido, {nombre_mostrar} (Rol en gestor: {rol}).", "success")
        return redirect(url_for("dashboard"))

    return render_template(
        "login.html",
        usuario="",
        db_host=default_host,
        db_port=default_port,
        db_name=default_name,
    )


def get_mariadb_roles():
    db_host = app.config.get("DB_HOST", "localhost")
    db_port = int(app.config.get("DB_PORT", 3306))
    admin_user = app.config.get("DB_USER", "")
    admin_pwd = app.config.get("DB_PASSWORD", "")
    roles = []
    try:
        conn = pymysql.connect(
            host=db_host, port=db_port, user=admin_user, password=admin_pwd, connect_timeout=5
        )
        with conn.cursor() as cur:
            cur.execute("SELECT User FROM mysql.user WHERE is_role='Y'")
            roles = [row[0] for row in cur.fetchall()]
        conn.close()
    except Exception:
        pass
    if not roles:
        roles = ["admin_role", "empleado_role"]
    return roles


@app.route("/registro", methods=["GET", "POST"])
@login_required
@admin_required
def registro():
    roles_disponibles = get_mariadb_roles()

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        nombre1 = request.form.get("nombre1", "").strip()
        nombre2 = request.form.get("nombre2", "").strip() or None
        apellido_p = request.form.get("apellido_p", "").strip()
        apellido_m = request.form.get("apellido_m", "").strip() or None
        telefono = request.form.get("telefono", "").strip()
        email = request.form.get("email", "").strip().lower()
        rol = request.form.get("rol", roles_disponibles[0] if roles_disponibles else "empleado_role").strip()
        contrasena = request.form.get("contrasena", "")
        confirmar_contrasena = request.form.get("confirmar_contrasena", "")

        valores_form = {
            "username": username,
            "nombre1": nombre1,
            "nombre2": nombre2 or "",
            "apellido_p": apellido_p,
            "apellido_m": apellido_m or "",
            "telefono": telefono,
            "email": email,
            "rol": rol,
        }

        # Validaciones de campos requeridos
        if not (username and nombre1 and apellido_p and telefono and email and contrasena):
            flash("Por favor completa todos los campos obligatorios.", "warning")
            return render_template("registro.html", roles=roles_disponibles, **valores_form)

        if contrasena != confirmar_contrasena:
            flash("Las contraseñas no coinciden.", "danger")
            return render_template("registro.html", roles=roles_disponibles, **valores_form)

        if len(contrasena) < 6:
            flash("La contraseña debe tener al menos 6 caracteres.", "warning")
            return render_template("registro.html", roles=roles_disponibles, **valores_form)

        # Validar si ya existe un usuario con ese correo o username
        if Usuario.query.filter_by(Email=email).first():
            flash("Ya existe una cuenta registrada con este correo electrónico.", "danger")
            return render_template("registro.html", roles=roles_disponibles, **valores_form)
            
        if Usuario.query.filter_by(Username=username).first():
            flash("El nombre de usuario ya está en uso.", "danger")
            return render_template("registro.html", roles=roles_disponibles, **valores_form)

        clave = siguiente_clave_empleado(rol, nombre1, nombre2, apellido_p, apellido_m)
        nuevo_usuario = Usuario(
            ClaveEmpleado=clave,
            Username=username,
            Nombre1=nombre1,
            Nombre2=nombre2,
            ApellidoP=apellido_p,
            ApellidoM=apellido_m,
            Telefono=telefono,
            Email=email,
        )

        try:
            with transaccion():
                db.session.add(nuevo_usuario)
        except Exception as e:
            flash(f"Error al registrar usuario: {str(e)}", "danger")
            return render_template("registro.html", roles=roles_disponibles, **valores_form)

        # Crear el usuario en MariaDB usando una conexión directa con las
        # credenciales del admin activo (guardadas en app.config tras el login).
        db_host = app.config.get("DB_HOST", "localhost")
        db_port = int(app.config.get("DB_PORT", 3306))
        db_name = app.config.get("DB_NAME", "tiendita")
        admin_user = app.config.get("DB_USER", "")
        admin_pwd = app.config.get("DB_PASSWORD", "")

        error_gestor = None
        try:
            conn_admin = pymysql.connect(
                host=db_host,
                port=db_port,
                user=admin_user,
                password=admin_pwd,
                database=db_name,
                connect_timeout=5,
            )
            rol_gestor = rol
            privs = "ALL PRIVILEGES" if "admin" in rol_gestor.lower() else "SELECT, INSERT, UPDATE"
            with conn_admin.cursor() as cur:
                for host_n in ["%", "localhost"]:
                    # Escapar '%' como '%%' en f-strings que usan %s como parámetro pymysql
                    host_esc = host_n.replace("%", "%%")
                    cur.execute(
                        f"CREATE USER IF NOT EXISTS '{username}'@'{host_esc}' IDENTIFIED BY %s",
                        (contrasena,),
                    )
                    # Usamos ALTER USER para cambiar la contraseña por si el usuario ya existía
                    cur.execute(
                        f"ALTER USER '{username}'@'{host_esc}' IDENTIFIED BY %s",
                        (contrasena,),
                    )
                    # GRANT no lleva parámetros %s → no hace falta escapar
                    cur.execute(f"GRANT '{rol_gestor}' TO '{username}'@'{host_n}'")
                    if "admin" in rol_gestor.lower():
                        cur.execute(f"GRANT ALL PRIVILEGES ON *.* TO '{username}'@'{host_n}' WITH GRANT OPTION")
                        if roles_disponibles:
                            for r in roles_disponibles:
                                cur.execute(f"GRANT '{r}' TO '{username}'@'{host_n}' WITH ADMIN OPTION")
                    else:
                        cur.execute(f"GRANT EXECUTE ON `{db_name}`.* TO '{username}'@'{host_n}'")
                    
                    try:
                        cur.execute(f"SET DEFAULT ROLE '{rol_gestor}' FOR '{username}'@'{host_n}'")
                    except Exception:
                        pass
                cur.execute("FLUSH PRIVILEGES")
            conn_admin.commit()
            conn_admin.close()
        except Exception as e:
            error_gestor = str(e)

        if error_gestor:
            flash(
                f"Usuario '{username}' guardado en la tabla, pero no se pudo crear en el gestor MariaDB: {error_gestor}",
                "warning",
            )
        else:
            flash(
                f"Usuario registrado exitosamente. Usuario: '{username}', Clave Empleado: '{clave}', Rol: '{rol}'. Ya puede iniciar sesión.",
                "success",
            )
        return render_template("registro.html", roles=roles_disponibles)

    return render_template("registro.html", roles=roles_disponibles)


@app.route("/admin/roles", methods=["GET", "POST"])
@login_required
@admin_required
def crear_rol():
    roles_disponibles = get_mariadb_roles()

    if request.method == "POST":
        accion = request.form.get("accion", "crear")
        rol_nombre = request.form.get("nombre", "").strip()
        permisos = request.form.get("permisos", "SELECT").strip()

        if not rol_nombre:
            flash("El nombre del rol es obligatorio.", "warning")
            return redirect(url_for("crear_rol"))
            
        if accion == "modificar" and rol_nombre == "admin_role":
            flash("Por seguridad, no puedes modificar los permisos del rol de administrador principal desde aquí.", "danger")
            return redirect(url_for("crear_rol"))

        db_host = app.config.get("DB_HOST", "localhost")
        db_port = int(app.config.get("DB_PORT", 3306))
        db_name = app.config.get("DB_NAME", "tiendita")
        admin_user = app.config.get("DB_USER", "")
        admin_pwd = app.config.get("DB_PASSWORD", "")

        try:
            conn_admin = pymysql.connect(
                host=db_host,
                port=db_port,
                user=admin_user,
                password=admin_pwd,
                database=db_name,
                connect_timeout=5,
            )
            with conn_admin.cursor() as cur:
                if accion == "crear":
                    cur.execute(f"CREATE ROLE IF NOT EXISTS '{rol_nombre}'")
                    if permisos:
                        cur.execute(f"GRANT {permisos} ON `{db_name}`.* TO '{rol_nombre}'")
                        if permisos != "ALL PRIVILEGES":
                            cur.execute(f"GRANT EXECUTE ON `{db_name}`.* TO '{rol_nombre}'")
                    flash(f"Rol '{rol_nombre}' creado exitosamente.", "success")
                elif accion == "modificar":
                    cur.execute(f"REVOKE ALL PRIVILEGES ON `{db_name}`.* FROM '{rol_nombre}'")
                    if permisos:
                        cur.execute(f"GRANT {permisos} ON `{db_name}`.* TO '{rol_nombre}'")
                        if permisos != "ALL PRIVILEGES":
                            cur.execute(f"GRANT EXECUTE ON `{db_name}`.* TO '{rol_nombre}'")
                    flash(f"Permisos del rol '{rol_nombre}' actualizados exitosamente a: {permisos}.", "success")
                    
                cur.execute("FLUSH PRIVILEGES")
            conn_admin.commit()
            conn_admin.close()
            
            roles_disponibles = get_mariadb_roles()
        except Exception as e:
            flash(f"Error al procesar el rol: {str(e)}", "danger")

        return redirect(url_for("crear_rol"))

    return render_template("crear_rol.html", roles=roles_disponibles)


@app.route("/logout")
def logout():
    session.clear()
    flash("Sesión cerrada.", "info")
    return redirect(url_for("login"))


@app.route("/dashboard")
@login_required
def dashboard():
    if session.get("rol") == "admin":
        return redirect(url_for("admin_ventas"))
    return redirect(url_for("empleado_dashboard"))


# ---------------------------------------------------------------
# Vistas de empleado
# ---------------------------------------------------------------
@app.route("/empleado")
@login_required
def empleado_dashboard():
    return render_template("empleado_dashboard.html")


@app.route("/empleado/venta", methods=["GET", "POST"])
@login_required
def realizar_venta():
    with transaccion(read_only=True):
        productos = Producto.query.order_by(Producto.Nombre).all()
        filas_stock = db.session.execute(
            text("SELECT SKU, fn_stock(SKU) AS stock, fn_status_stock(SKU) AS estatus FROM productos")
        ).fetchall()
        stock_info = {r[0]: {"stock": r[1], "estatus": r[2]} for r in filas_stock}

    if request.method == "POST":
        skus = request.form.getlist("sku")
        cantidades = request.form.getlist("cantidad")
        metodo_pago = request.form.get("metodo_pago", "Efectivo").strip() or "Efectivo"
        if metodo_pago not in ("Efectivo", "Tarjeta"):
            metodo_pago = "Efectivo"
        simular_fallo = request.form.get("simular_fallo") == "1"

        lineas = []
        for sku, cantidad_raw in zip(skus, cantidades):
            if not sku or not cantidad_raw:
                continue
            try:
                cantidad = int(cantidad_raw)
            except ValueError:
                continue
            if cantidad <= 0:
                continue
            lineas.append((sku, cantidad))

        if not lineas:
            flash("Agrega al menos un producto con cantidad mayor a cero.", "warning")
            return redirect(url_for("realizar_venta"))

        try:
            total_venta = Decimal("0.00")
            folio = ""

            with transaccion():
                # 1. Validar existencia del producto y aplicar bloqueo pesimista en inventario
                for sku, cantidad in lineas:
                    producto = Producto.query.filter_by(SKU=sku).first()
                    if not producto:
                        raise ValueError(f"El producto con SKU '{sku}' no existe en la base de datos.")

                    # SELECT ... FOR UPDATE asegura que otra venta concurrente no venda el mismo stock
                    db.session.execute(
                        text("SELECT Cantidad FROM inventario WHERE SKU = :sku FOR UPDATE"),
                        {"sku": sku},
                    )

                # 2. Generación del folio de venta
                folio = siguiente_folio("V", "ClaveVenta", Venta)

                # 3. Registrar venta principal y enviar INSERT (flush) antes de invocar el SP
                venta = Venta(
                    ClaveVenta=folio,
                    FechaHora=datetime.now(),
                    ClaveEmpleado=session["clave_empleado"],
                    MetodoPago=metodo_pago,
                )
                db.session.add(venta)
                db.session.flush()

                # 4. Invocar Stored Procedure (valida con fn_stock/fn_status_stock,
                #    inserta en detalleventa y dispara el trigger tr_DescontarInventario)
                for sku, cantidad in lineas:
                    db.session.execute(
                        text("CALL sp_RegistrarDetalleVenta(:folio, :sku, :cant)"),
                        {"folio": folio, "sku": sku, "cant": cantidad},
                    )

                # 5. Obtener total de la venta mediante la función SQL fn_total_venta
                total_venta = db.session.execute(
                    text("SELECT fn_total_venta(:folio)"),
                    {"folio": folio},
                ).scalar() or Decimal("0.00")

                # 6. CASO DE PRUEBA: Falla forzada a mitad de venta para comprobar Rollback total
                if simular_fallo:
                    raise RuntimeError(
                        f"PRUEBA DE FALLA EN VENTA: Se forzó un error tras descontar inventario. "
                        f"La transacción {folio} fue REVERTIDA por completo (Rollback)."
                    )

            # Éxito: commit confirmado
            flash(f"Venta {folio} ({metodo_pago}) registrada exitosamente. Total: ${total_venta:,.2f}.", "success")

        except Exception as e:
            # El context manager transaccion() ya ejecutó db.session.rollback()
            flash(f"Error en la venta (Transacción cancelada y revertida): {str(e)}", "danger")

        return redirect(url_for("realizar_venta"))

    return render_template("realizar_venta.html", productos=productos, stock_info=stock_info)


@app.route("/empleado/producto", methods=["GET", "POST"])
@login_required
def agregar_producto():
    if request.method == "POST":
        sku = request.form.get("sku", "").strip()
        nombre = request.form.get("nombre", "").strip()
        precio = request.form.get("precio", "").strip()
        marca = request.form.get("marca", "").strip()
        cantidad_inicial = request.form.get("cantidad_inicial", "0").strip()

        with transaccion(read_only=True):
            if Producto.query.get(sku):
                flash("Ya existe un producto con ese SKU.", "danger")
                return redirect(url_for("agregar_producto"))

        try:
            precio_val = float(precio)
            cantidad_val = int(cantidad_inicial or 0)
        except ValueError:
            flash("Precio o cantidad inválidos.", "danger")
            return redirect(url_for("agregar_producto"))

        if precio_val <= 0:
            flash("El precio debe ser mayor a 0.", "danger")
            return redirect(url_for("agregar_producto"))

        try:
            with transaccion():
                producto = Producto(SKU=sku, Nombre=nombre, Precio=precio_val, Marca=marca)
                db.session.add(producto)
                db.session.add(Inventario(SKU=sku, Cantidad=max(cantidad_val, 0)))

            flash(f"Producto '{nombre}' agregado al catálogo exitosamente.", "success")
        except Exception as e:
            flash(f"Error al agregar producto (Transacción revertida): {str(e)}", "danger")

        return redirect(url_for("agregar_producto"))

    return render_template("agregar_producto.html", marcas=MARCAS_VALIDAS)


@app.route("/inventario/reabastecer", methods=["GET", "POST"])
@login_required
def reabastecer_inventario():
    with transaccion(read_only=True):
        productos = (
            db.session.query(Producto, Inventario)
            .outerjoin(Inventario, Producto.SKU == Inventario.SKU)
            .order_by(Producto.Nombre)
            .all()
        )

    if request.method == "POST":
        sku = request.form.get("sku", "").strip()
        cantidad_raw = request.form.get("cantidad", "").strip()

        if not sku:
            flash("Selecciona un producto para reabastecer.", "warning")
            return redirect(url_for("reabastecer_inventario"))

        try:
            cantidad = int(cantidad_raw)
            if cantidad <= 0:
                raise ValueError()
        except ValueError:
            flash("La cantidad a agregar debe ser un número entero mayor a 0.", "danger")
            return redirect(url_for("reabastecer_inventario"))

        try:
            with transaccion():
                producto = Producto.query.filter_by(SKU=sku).first()
                if not producto:
                    raise ValueError("El producto seleccionado no existe.")
                nombre_producto = producto.Nombre

                db.session.execute(
                    text("CALL sp_ReabastecerInventario(:sku, :cant)"),
                    {"sku": sku, "cant": cantidad},
                )
                nuevo_stock = db.session.execute(
                    text("SELECT fn_stock(:sku)"),
                    {"sku": sku},
                ).scalar()
                estatus_stock = db.session.execute(
                    text("SELECT fn_status_stock(:sku)"),
                    {"sku": sku},
                ).scalar()

            flash(
                f"Se agregaron {cantidad} unidades a '{nombre_producto}'. Existencias actuales: {nuevo_stock} ({estatus_stock}).",
                "success",
            )
        except Exception as e:
            flash(f"Error al reabastecer inventario (Transacción revertida): {str(e)}", "danger")

        return redirect(url_for("reabastecer_inventario"))

    return render_template("reabastecer_inventario.html", productos=productos)


# ---------------------------------------------------------------
# Vistas de admin
# ---------------------------------------------------------------
@app.route("/admin/ventas")
@login_required
@admin_required
def admin_ventas():
    with transaccion(read_only=True):
        ventas = Venta.query.order_by(Venta.FechaHora.desc()).all()
        filas_totales = db.session.execute(
            text("SELECT ClaveVenta, fn_total_venta(ClaveVenta) FROM ventas")
        ).fetchall()
        totales_bd = {r[0]: Decimal(str(r[1] or "0.00")) for r in filas_totales}
        for v in ventas:
            v.total_bd = totales_bd.get(v.ClaveVenta, v.total)
        total_hoy = sum(
            v.total_bd for v in ventas if v.FechaHora.date() == datetime.now().date()
        )
        return render_template("admin_ventas.html", ventas=ventas, total_hoy=total_hoy)


@app.route("/admin/ventas/detalle/actualizar", methods=["POST"])
@login_required
@admin_required
def actualizar_detalle_venta():
    clave_venta = request.form.get("clave_venta", "").strip()
    sku = request.form.get("sku", "").strip()
    cantidad_raw = request.form.get("cantidad", "").strip()

    if not clave_venta or not sku:
        flash("Datos incompletos para actualizar el detalle de venta.", "warning")
        return redirect(url_for("admin_ventas"))

    try:
        nueva_cantidad = int(cantidad_raw)
        if nueva_cantidad <= 0:
            raise ValueError()
    except ValueError:
        flash("La nueva cantidad debe ser un número entero mayor a 0.", "danger")
        return redirect(url_for("admin_ventas"))

    try:
        with transaccion():
            detalle = DetalleVenta.query.filter_by(ClaveVenta=clave_venta, SKU=sku).first()
            if not detalle:
                raise ValueError("El detalle de venta seleccionado no existe.")

            db.session.execute(
                text("SELECT Cantidad FROM inventario WHERE SKU = :sku FOR UPDATE"),
                {"sku": sku},
            )

            diferencia = nueva_cantidad - detalle.Cantidad
            if diferencia == 0:
                flash("La cantidad indicada es igual a la actual.", "info")
                return redirect(url_for("admin_ventas"))

            if diferencia > 0:
                stock_disponible = db.session.execute(
                    text("SELECT fn_stock(:sku)"),
                    {"sku": sku},
                ).scalar() or 0
                if stock_disponible < diferencia:
                    raise ValueError(
                        f"Stock insuficiente para aumentar en {diferencia} unidades. "
                        f"Existencias actuales: {stock_disponible}."
                    )

            # UPDATE en detalleventa dispara automáticamente tr_ActualizarInventario
            db.session.execute(
                text(
                    "UPDATE detalleventa SET Cantidad = :cant "
                    "WHERE ClaveVenta = :folio AND SKU = :sku"
                ),
                {"cant": nueva_cantidad, "folio": clave_venta, "sku": sku},
            )
            nuevo_stock = db.session.execute(
                text("SELECT fn_stock(:sku)"),
                {"sku": sku},
            ).scalar()
            nuevo_total = db.session.execute(
                text("SELECT fn_total_venta(:folio)"),
                {"folio": clave_venta},
            ).scalar() or Decimal("0.00")

        flash(
            f"Detalle {clave_venta} ({sku}) actualizado a {nueva_cantidad} u. "
            f"Trigger tr_ActualizarInventario ajustó el stock a {nuevo_stock}. "
            f"Nuevo total de la venta: ${Decimal(str(nuevo_total)):,.2f}.",
            "success",
        )
    except Exception as e:
        flash(f"Error al actualizar detalle de venta (Transacción revertida): {str(e)}", "danger")

    return redirect(url_for("admin_ventas"))


@app.route("/admin/ventas/detalle/eliminar", methods=["POST"])
@login_required
@admin_required
def eliminar_detalle_venta():
    clave_venta = request.form.get("clave_venta", "").strip()
    sku = request.form.get("sku", "").strip()

    if not clave_venta or not sku:
        flash("Datos incompletos para eliminar el detalle de venta.", "warning")
        return redirect(url_for("admin_ventas"))

    try:
        with transaccion():
            detalle = DetalleVenta.query.filter_by(ClaveVenta=clave_venta, SKU=sku).first()
            if not detalle:
                raise ValueError("El detalle de venta seleccionado no existe.")
            cantidad_devuelta = detalle.Cantidad

            db.session.execute(
                text("SELECT Cantidad FROM inventario WHERE SKU = :sku FOR UPDATE"),
                {"sku": sku},
            )

            # DELETE en detalleventa dispara automáticamente tr_DevolverInventario
            db.session.execute(
                text("DELETE FROM detalleventa WHERE ClaveVenta = :folio AND SKU = :sku"),
                {"folio": clave_venta, "sku": sku},
            )
            nuevo_stock = db.session.execute(
                text("SELECT fn_stock(:sku)"),
                {"sku": sku},
            ).scalar()

        flash(
            f"Producto {sku} eliminado de la venta {clave_venta}. "
            f"Trigger tr_DevolverInventario devolvió {cantidad_devuelta} u. al inventario (Stock actual: {nuevo_stock}).",
            "success",
        )
    except Exception as e:
        flash(f"Error al eliminar detalle de venta (Transacción revertida): {str(e)}", "danger")

    return redirect(url_for("admin_ventas"))


@app.route("/admin/empleados")
@login_required
@admin_required
def admin_empleados():
    empleados = Usuario.query.order_by(Usuario.ApellidoP).all()
    return render_template("admin_empleados.html", empleados=empleados)


@app.route("/admin/inventario")
@login_required
@admin_required
def admin_inventario():
    with transaccion(read_only=True):
        inventario = (
            db.session.query(Inventario, Producto)
            .join(Producto, Inventario.SKU == Producto.SKU)
            .order_by(Producto.Nombre)
            .all()
        )
        filas_fn = db.session.execute(
            text("SELECT SKU, fn_stock(SKU) AS stock, fn_status_stock(SKU) AS estatus FROM productos")
        ).fetchall()
        estatus_bd = {r[0]: {"stock": r[1], "estatus": r[2]} for r in filas_fn}
        umbral = app.config["STOCK_BAJO_UMBRAL"]
        return render_template(
            "admin_inventario.html",
            inventario=inventario,
            umbral=umbral,
            estatus_bd=estatus_bd,
        )


# ---------------------------------------------------------------
# Reportes
# ---------------------------------------------------------------
def datos_reporte(tipo, fecha_inicio=None, fecha_fin=None):
    """Regresa (titulo, encabezados, filas, total) según el tipo de reporte."""
    if tipo == "ventas_rango":
        query = Venta.query
        if fecha_inicio:
            query = query.filter(Venta.FechaHora >= fecha_inicio)
        if fecha_fin:
            query = query.filter(Venta.FechaHora <= fecha_fin + " 23:59:59")
        ventas = query.order_by(Venta.FechaHora).all()

        filas = [
            [v.ClaveVenta, v.FechaHora.strftime("%Y-%m-%d %H:%M"), v.empleado.nombre_completo, f"${v.total:,.2f}"]
            for v in ventas
        ]
        total = sum(v.total for v in ventas)
        return (
            "Reporte de ventas por rango de fechas",
            ["Folio", "Fecha", "Empleado", "Total"],
            filas,
            total,
        )

    if tipo == "inventario_actual":
        registros = (
            db.session.query(Inventario, Producto)
            .join(Producto, Inventario.SKU == Producto.SKU)
            .order_by(Producto.Nombre)
            .all()
        )
        filas = [[p.SKU, p.Nombre, p.Marca, inv.Cantidad] for inv, p in registros]
        total = sum(inv.Cantidad for inv, _ in registros)
        return ("Reporte de inventario actual", ["SKU", "Producto", "Marca", "Existencias"], filas, total)

    if tipo == "productos_mas_vendidos":
        resultados = (
            db.session.query(
                Producto.SKU,
                Producto.Nombre,
                db.func.sum(DetalleVenta.Cantidad).label("total_vendido"),
            )
            .join(DetalleVenta, DetalleVenta.SKU == Producto.SKU)
            .group_by(Producto.SKU, Producto.Nombre)
            .order_by(db.func.sum(DetalleVenta.Cantidad).desc())
            .all()
        )
        filas = [[r.SKU, r.Nombre, r.total_vendido] for r in resultados]
        total = sum(r.total_vendido for r in resultados)
        return ("Reporte de productos más vendidos", ["SKU", "Producto", "Unidades vendidas"], filas, total)

    return ("", [], [], 0)


@app.route("/admin/reporte", methods=["GET", "POST"])
@login_required
@admin_required
def generar_reporte():
    reporte = None
    if request.method == "POST":
        tipo = request.form.get("tipo")
        fecha_inicio = request.form.get("fecha_inicio") or None
        fecha_fin = request.form.get("fecha_fin") or None
        titulo, encabezados, filas, total = datos_reporte(tipo, fecha_inicio, fecha_fin)
        reporte = {
            "titulo": titulo,
            "encabezados": encabezados,
            "filas": filas,
            "total": total,
            "fecha_generacion": datetime.now().strftime("%Y-%m-%d %H:%M"),
            "tipo": tipo,
            "fecha_inicio": fecha_inicio,
            "fecha_fin": fecha_fin,
        }
    return render_template("reporte.html", reporte=reporte)


@app.route("/admin/reporte/pdf")
@login_required
@admin_required
def reporte_pdf():
    if not REPORTLAB_DISPONIBLE:
        flash("La exportación a PDF no está disponible en este dispositivo (falta reportlab).", "warning")
        return redirect(url_for("generar_reporte"))

    tipo = request.args.get("tipo")
    fecha_inicio = request.args.get("fecha_inicio") or None
    fecha_fin = request.args.get("fecha_fin") or None
    titulo, encabezados, filas, total = datos_reporte(tipo, fecha_inicio, fecha_fin)
    if not encabezados:
        flash("Tipo de reporte no válido.", "warning")
        return redirect(url_for("generar_reporte"))

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=letter, topMargin=2 * cm, bottomMargin=2 * cm)
    estilos = getSampleStyleSheet()
    elementos = []

    # Encabezado: título y fecha
    elementos.append(Paragraph(titulo, estilos["Title"]))
    elementos.append(
        Paragraph(f"Generado el {datetime.now().strftime('%Y-%m-%d %H:%M')}", estilos["Normal"])
    )
    elementos.append(Spacer(1, 0.6 * cm))

    # Contenido
    if not filas:
        tabla_datos = [encabezados, ["Sin registros"] + [""] * (len(encabezados) - 1)]
    else:
        tabla_datos = [encabezados] + [[str(c) for c in fila] for fila in filas]

    tabla = Table(tabla_datos, hAlign="LEFT")
    tabla.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2f6f5e")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f3f3f3")]),
            ]
        )
    )
    elementos.append(tabla)
    elementos.append(Spacer(1, 0.6 * cm))

    # Sumativa
    elementos.append(Paragraph(f"<b>Total: {total:,.2f}</b>", estilos["Normal"]))

    doc.build(elementos)
    buffer.seek(0)
    return send_file(
        buffer,
        as_attachment=True,
        download_name=f"{tipo}.pdf",
        mimetype="application/pdf",
    )


# Relaciones de FK entre tablas (bidireccional).
# (origen, destino): (columna_origen, columna_destino)
RELACIONES = {
    ("productos", "inventario"): ("SKU", "SKU"),
    ("inventario", "productos"): ("SKU", "SKU"),
    ("productos", "detalleventa"): ("SKU", "SKU"),
    ("detalleventa", "productos"): ("SKU", "SKU"),
    ("usuarios", "ventas"): ("ClaveEmpleado", "ClaveEmpleado"),
    ("ventas", "usuarios"): ("ClaveEmpleado", "ClaveEmpleado"),
    ("ventas", "detalleventa"): ("ClaveVenta", "ClaveVenta"),
    ("detalleventa", "ventas"): ("ClaveVenta", "ClaveVenta"),
}

def encontrar_ruta_joins(tablas_sel):
    """Devuelve los JOINs necesarios para unir todas las tablas.
    Cada elemento es (tabla_izq, tabla_der, col_izq, col_der).
    Devuelve None si no es posible unirlas todas."""
    if len(tablas_sel) <= 1:
        return []

    visitadas = {tablas_sel[0]}
    cola = [tablas_sel[0]]
    joins = []

    while cola:
        actual = cola.pop(0)
        for otra in tablas_sel:
            if otra in visitadas:
                continue
            if (actual, otra) in RELACIONES:
                col_a, col_b = RELACIONES[(actual, otra)]
                joins.append((actual, otra, col_a, col_b))
                visitadas.add(otra)
                cola.append(otra)

    if len(visitadas) != len(tablas_sel):
        return None
    return joins


@app.route("/admin/consulta", methods=["GET", "POST"])
@login_required
@admin_required
def generar_consulta():
    resultados = None
    columnas_resultado = []
    tablas_sel = []
    columnas_sel = []
    columna_filtro = None
    operador_sel = None
    valor_filtro = ""
    agregados_sel = []
    agrupar_sel = []

    if request.method == "POST":
        tablas_sel = request.form.getlist("tablas")
        columnas_sel = request.form.getlist("columnas")
        columna_filtro = request.form.get("columna_filtro") or None
        operador_sel = request.form.get("operador")
        valor_filtro = request.form.get("valor", "")
        agrupar_sel = request.form.getlist("agrupar_por")
        fns_agregadas = request.form.getlist("fn_agregada")
        cols_agregadas = request.form.getlist("col_agregada")

        # Validar tablas
        tablas_sel = [t for t in tablas_sel if t in TABLAS_CONSULTA]
        if not tablas_sel:
            flash("Selecciona al menos una tabla.", "warning")
            return redirect(url_for("generar_consulta"))

        # Alias por tabla
        alias = {t: f"t{i}" for i, t in enumerate(tablas_sel)}

        # Resolver JOINs
        joins = encontrar_ruta_joins(tablas_sel)
        if joins is None:
            flash(
                "No se pueden unir todas las tablas seleccionadas. "
                "Revisa que exista una relación (FK) entre ellas.",
                "danger",
            )
            return redirect(url_for("generar_consulta"))

        # Resolver funciones agregadas seleccionadas
        agregados_validos = []
        agregados_sel = []
        for fn, col in zip(fns_agregadas, cols_agregadas):
            fn = fn.strip().upper()
            col = col.strip()
            if fn not in FUNCIONES_AGREGADAS:
                continue
            if col == "*":
                if fn == "COUNT":
                    agregados_validos.append((fn, None, "*"))
                    agregados_sel.append({"fn": fn, "col": "*"})
            elif "." in col:
                t, c = col.split(".", 1)
                if t in tablas_sel and c in TABLAS_CONSULTA[t]["columnas"]:
                    agregados_validos.append((fn, t, c))
                    agregados_sel.append({"fn": fn, "col": col})

        # Resolver agrupamiento (GROUP BY)
        agrupar_validos = []
        for c in agrupar_sel:
            if "." not in c:
                continue
            t, col = c.split(".", 1)
            if t in tablas_sel and col in TABLAS_CONSULTA[t]["columnas"]:
                if (t, col) not in agrupar_validos:
                    agrupar_validos.append((t, col))

        # Resolver columnas seleccionadas para mostrar
        columnas_validas = []
        for c in columnas_sel:
            if "." not in c:
                continue
            t, col = c.split(".", 1)
            if t in tablas_sel and col in TABLAS_CONSULTA[t]["columnas"]:
                if (t, col) not in columnas_validas:
                    columnas_validas.append((t, col))

        # Manejo de columnas regulares según presencia de agregados y GROUP BY
        if agregados_validos or agrupar_validos:
            # Si no seleccionó columnas normales pero sí agrupó, incluir las de agrupamiento en el SELECT
            if not columnas_validas and agrupar_validos:
                columnas_validas = list(agrupar_validos)
            # Asegurar compatibilidad estricta con ONLY_FULL_GROUP_BY de MySQL:
            # Toda columna regular seleccionada se agrega a GROUP BY
            for col_item in columnas_validas:
                if col_item not in agrupar_validos:
                    agrupar_validos.append(col_item)
            # Y toda columna en GROUP BY debe figurar en el SELECT
            for col_item in agrupar_validos:
                if col_item not in columnas_validas:
                    columnas_validas.append(col_item)
        else:
            # Consulta normal: si no se seleccionaron columnas, mostrar todas las de las tablas elegidas
            if not columnas_validas:
                for t in tablas_sel:
                    for col in TABLAS_CONSULTA[t]["columnas"]:
                        columnas_validas.append((t, col))

        # Construcción del SELECT
        select_parts = []
        columnas_resultado = []

        # 1. Columnas normales / agrupadas
        for t, col in columnas_validas:
            select_parts.append(f"{alias[t]}.`{col}` AS `{t}.{col}`")
            columnas_resultado.append(f"{t}.{col}")

        # 2. Funciones agregadas
        for fn, t, col in agregados_validos:
            if col == "*":
                expr = f"{fn}(*)"
                as_name = f"{fn}(*)"
            else:
                expr = f"{fn}({alias[t]}.`{col}`)"
                as_name = f"{fn}({t}.{col})"
            select_parts.append(f"{expr} AS `{as_name}`")
            columnas_resultado.append(as_name)

        if not select_parts:
            for t in tablas_sel:
                for col in TABLAS_CONSULTA[t]["columnas"]:
                    select_parts.append(f"{alias[t]}.`{col}` AS `{t}.{col}`")
                    columnas_resultado.append(f"{t}.{col}")

        # FROM + JOINs
        sql = (
            f"SELECT {', '.join(select_parts)} "
            f"FROM `{tablas_sel[0]}` AS {alias[tablas_sel[0]]}"
        )
        for t1, t2, col1, col2 in joins:
            sql += (
                f" JOIN `{t2}` AS {alias[t2]} "
                f"ON {alias[t1]}.`{col1}` = {alias[t2]}.`{col2}`"
            )

        # WHERE parametrizado
        params = {}
        if (
            columna_filtro
            and "." in columna_filtro
            and operador_sel in OPERADORES
            and valor_filtro != ""
        ):
            t, col = columna_filtro.split(".", 1)
            if t in tablas_sel and col in TABLAS_CONSULTA[t]["columnas"]:
                operador_sql = OPERADORES[operador_sel]
                valor_final = (
                    f"%{valor_filtro}%" if operador_sel == "LIKE" else valor_filtro
                )
                sql += f" WHERE {alias[t]}.`{col}` {operador_sql} :valor"
                params["valor"] = valor_final

        # GROUP BY
        if agrupar_validos:
            group_parts = [f"{alias[t]}.`{col}`" for t, col in agrupar_validos]
            sql += f" GROUP BY {', '.join(group_parts)}"

        try:
            filas = db.session.execute(text(sql), params).fetchall()
            resultados = [list(f) for f in filas]
        except Exception as e:
            db.session.rollback()
            flash(f"Error al ejecutar la consulta: {e}", "danger")
            return render_template(
                "consulta.html",
                tablas=TABLAS_CONSULTA,
                operadores=OPERADORES,
                funciones_agregadas=FUNCIONES_AGREGADAS,
                resultados=None,
                columnas_resultado=[],
                tablas_sel=tablas_sel,
                columnas_sel=columnas_sel,
                columna_filtro=columna_filtro,
                operador_sel=operador_sel,
                valor_filtro=valor_filtro,
                agregados_sel=agregados_sel,
                agrupar_sel=agrupar_sel,
            )

    return render_template(
        "consulta.html",
        tablas=TABLAS_CONSULTA,
        operadores=OPERADORES,
        funciones_agregadas=FUNCIONES_AGREGADAS,
        resultados=resultados,
        columnas_resultado=columnas_resultado,
        tablas_sel=tablas_sel,
        columnas_sel=columnas_sel,
        columna_filtro=columna_filtro,
        operador_sel=operador_sel,
        valor_filtro=valor_filtro,
        agregados_sel=agregados_sel,
        agrupar_sel=agrupar_sel,
    )


def _obtener_ip_local():
    """Obtiene la IP local de la interfaz de red activa (o 127.0.0.1 si no hay red)."""
    s = None
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        return s.getsockname()[0]
    except Exception:
        return "127.0.0.1"
    finally:
        if s:
            s.close()


if __name__ == "__main__":
    flask_host = os.environ.get("FLASK_HOST", "0.0.0.0")
    flask_port = int(os.environ.get("FLASK_PORT", "5000"))
    flask_debug = os.environ.get("FLASK_DEBUG", "1") == "1"
    ip_local = _obtener_ip_local()
    print(f" * Tiendita POS lista en local: http://127.0.0.1:{flask_port}")
    if ip_local != "127.0.0.1":
        print(f" * Tiendita POS en red local (móvil/laptop): http://{ip_local}:{flask_port}")
    app.run(host=flask_host, port=flask_port, debug=flask_debug)
