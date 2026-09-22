from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify, Response
from werkzeug.security import check_password_hash, generate_password_hash
from functools import wraps
import pymysql
import uuid
import csv
from io import StringIO

app = Flask(__name__)
# Llave secreta para que funcionen las sesiones
app.secret_key = 'super_secreto_tiendita_2026'

# --- 1. CONFIGURACIÓN DE BASE DE DATOS ---
def get_db_connection():
    return pymysql.connect(
        host='localhost',    # Cambia esto si usas otro host
        user='root',         # Tu usuario de MariaDB
        password='',         # Tu contraseña de MariaDB
        database='tiendita',
        cursorclass=pymysql.cursors.DictCursor
    )

# --- 2. DECORADORES DE SEGURIDAD ---
def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'usuario_id' not in session:
            flash('Por favor, inicia sesión primero.', 'error')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'usuario_id' not in session:
            return redirect(url_for('login'))
        if session.get('rol') != 'Admin':
            flash('Acceso denegado. Se requieren permisos de Administrador.', 'error')
            return redirect(url_for('empleado_pos'))
        return f(*args, **kwargs)
    return decorated_function

# --- 3. RUTAS DE NAVEGACIÓN ---
@app.route('/', methods=['GET', 'POST'])
def login():
    if 'usuario_id' in session:
        return redirect(url_for('admin_dashboard')) if session['rol'] == 'Admin' else redirect(url_for('empleado_pos'))

    if request.method == 'POST':
        usuario = request.form['usuario']
        password = request.form['password']
        
        conexion = get_db_connection()
        try:
            with conexion.cursor() as cursor:
                cursor.execute("SELECT ClaveEmpleado, PasswordHash, Rol FROM empleados WHERE Usuario = %s AND Activo = TRUE", (usuario,))
                user_data = cursor.fetchone()
                
                if user_data and check_password_hash(user_data['PasswordHash'], password):
                    session['usuario_id'] = user_data['ClaveEmpleado']
                    session['rol'] = user_data['Rol']
                    
                    if user_data['Rol'] == 'Admin':
                        return redirect(url_for('admin_dashboard'))
                    else:
                        return redirect(url_for('empleado_pos'))
                else:
                    flash('Usuario o contraseña incorrectos', 'error')
        finally:
            conexion.close()
            
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))

@app.route('/caja')
@login_required
def empleado_pos():
    return render_template('empleado.html')

@app.route('/admin')
@admin_required
def admin_dashboard():
    return render_template('admin.html')

# --- 4. RUTAS API PARA EL PUNTO DE VENTA (AJAX) ---
@app.route('/api/producto/<string:sku>', methods=['GET'])
@login_required
def api_get_producto(sku):
    conexion = get_db_connection()
    try:
        with conexion.cursor() as cursor:
            cursor.execute("SELECT SKU, Nombre, Precio, Stock FROM producto WHERE SKU = %s AND Activo = TRUE", (sku,))
            producto = cursor.fetchone()
            
            if not producto:
                return jsonify({"error": "Producto no encontrado en el sistema"}), 404
            
            if producto['Stock'] <= 0:
                return jsonify({"error": "Producto sin stock disponible"}), 400

            return jsonify({
                "producto": {
                    "sku": producto['SKU'],
                    "nombre": producto['Nombre'],
                    "precio": float(producto['Precio']),
                    "stock": producto['Stock']
                }
            }), 200
    finally:
        conexion.close()

@app.route('/api/venta', methods=['POST'])
@login_required
def api_procesar_venta():
    datos = request.get_json()
    carrito = datos.get('carrito', [])

    if not carrito:
        return jsonify({"error": "El carrito está vacío"}), 400

    clave_empleado = session.get('usuario_id')
    clave_venta = 'V-' + uuid.uuid4().hex[:5].upper()

    conexion = get_db_connection()
    try:
        with conexion.cursor() as cursor:
            # 1. Registro de venta general
            cursor.execute(
                "INSERT INTO venta (ClaveVenta, ClaveEmpleado) VALUES (%s, %s)",
                (clave_venta, clave_empleado)
            )
            # 2. Detalles de la venta y descuento de stock
            for item in carrito:
                # Verificar stock y bloquear fila
                cursor.execute("SELECT Stock, Nombre FROM producto WHERE SKU = %s FOR UPDATE", (item['sku'],))
                prod = cursor.fetchone()
                
                if not prod:
                    raise Exception(f"El producto con SKU {item['sku']} no existe en la base de datos.")
                
                if prod['Stock'] < item['cantidad']:
                    raise Exception(f"Stock insuficiente para '{prod['Nombre']}'. (Solicitados: {item['cantidad']}, Disponibles: {prod['Stock']})")
                
                cursor.execute(
                    "INSERT INTO detalleventa (ClaveVenta, SKU, Cantidad, PrecioVenta) VALUES (%s, %s, %s, %s)",
                    (clave_venta, item['sku'], item['cantidad'], item['precio'])
                )
                cursor.execute(
                    "UPDATE producto SET Stock = Stock - %s WHERE SKU = %s",
                    (item['cantidad'], item['sku'])
                )
        conexion.commit()
        return jsonify({"mensaje": "Venta procesada", "clave_venta": clave_venta}), 200

    except Exception as e:
        conexion.rollback()
        print(f"Error procesando la venta: {e}")
        return jsonify({"error": str(e)}), 400
        
    finally:
        conexion.close()

# --- 5. RUTAS API PARA ADMINISTRACIÓN (AJAX) ---
@app.route('/api/admin/inventario', methods=['GET', 'POST'])
@admin_required
def api_admin_inventario():
    conexion = get_db_connection()
    try:
        with conexion.cursor() as cursor:
            if request.method == 'GET':
                q = request.args.get('q', '').strip()
                if q:
                    cursor.execute(
                        "SELECT SKU, Nombre, Precio, Marca, Stock, Activo FROM producto WHERE Nombre LIKE %s OR SKU LIKE %s OR Marca LIKE %s",
                        (f'%{q}%', f'%{q}%', f'%{q}%')
                    )
                else:
                    cursor.execute("SELECT SKU, Nombre, Precio, Marca, Stock, Activo FROM producto")
                return jsonify(cursor.fetchall()), 200
            elif request.method == 'POST':
                data = request.get_json()
                cursor.execute(
                    "INSERT INTO producto (SKU, Nombre, Precio, Marca, Stock, Activo) VALUES (%s, %s, %s, %s, %s, TRUE)",
                    (data['sku'], data['nombre'], data['precio'], data.get('marca'), data['stock'])
                )
                conexion.commit()
                return jsonify({"mensaje": "Producto creado"}), 201
    except Exception as e:
        conexion.rollback()
        return jsonify({"error": str(e)}), 400
    finally:
        conexion.close()

@app.route('/api/admin/inventario/<string:sku>', methods=['PUT', 'DELETE'])
@admin_required
def api_admin_inventario_item(sku):
    conexion = get_db_connection()
    try:
        with conexion.cursor() as cursor:
            if request.method == 'PUT':
                data = request.get_json()
                cursor.execute(
                    "UPDATE producto SET Nombre = %s, Precio = %s, Marca = %s, Stock = %s WHERE SKU = %s",
                    (data['nombre'], data['precio'], data.get('marca'), data['stock'], sku)
                )
                conexion.commit()
                return jsonify({"mensaje": "Producto actualizado"}), 200
            elif request.method == 'DELETE':
                cursor.execute("DELETE FROM producto WHERE SKU = %s", (sku,))
                conexion.commit()
                return jsonify({"mensaje": "Producto eliminado permanentemente de la base de datos"}), 200
    except pymysql.err.IntegrityError:
        conexion.rollback()
        return jsonify({"error": "No se puede eliminar porque este producto ya tiene ventas registradas. ¡Te recomendamos Desactivarlo en su lugar!"}), 400
    except Exception as e:
        conexion.rollback()
        return jsonify({"error": str(e)}), 400
    finally:
        conexion.close()

@app.route('/api/admin/inventario/<string:sku>/toggle', methods=['PUT'])
@admin_required
def api_admin_inventario_toggle(sku):
    conexion = get_db_connection()
    try:
        with conexion.cursor() as cursor:
            data = request.get_json()
            nuevo_estado = data['activo']
            cursor.execute("UPDATE producto SET Activo = %s WHERE SKU = %s", (nuevo_estado, sku))
            conexion.commit()
            return jsonify({"mensaje": "Estado actualizado"}), 200
    except Exception as e:
        conexion.rollback()
        return jsonify({"error": str(e)}), 400
    finally:
        conexion.close()

@app.route('/api/admin/empleados', methods=['GET', 'POST'])
@admin_required
def api_admin_empleados():
    conexion = get_db_connection()
    try:
        with conexion.cursor() as cursor:
            if request.method == 'GET':
                cursor.execute("SELECT ClaveEmpleado, Usuario, Rol, Nombre1, Nombre2, ApellidoP, ApellidoM, Telefono, Email, Activo FROM empleados")
                return jsonify(cursor.fetchall()), 200
            elif request.method == 'POST':
                data = request.get_json()
                pwd_hash = generate_password_hash(data['password'])
                cursor.execute(
                    """INSERT INTO empleados (ClaveEmpleado, Usuario, PasswordHash, Rol, Nombre1, Nombre2, ApellidoP, ApellidoM, Telefono, Email, Activo) 
                       VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, TRUE)""",
                    (data['clave'], data['usuario'], pwd_hash, data['rol'], data['nombre1'], data.get('nombre2'), data['apellidop'], data.get('apellidom'), data.get('telefono'), data.get('email'))
                )
                conexion.commit()
                return jsonify({"mensaje": "Empleado creado"}), 201
    except Exception as e:
        conexion.rollback()
        return jsonify({"error": str(e)}), 400
    finally:
        conexion.close()

@app.route('/api/admin/empleados/<string:clave>', methods=['PUT', 'DELETE'])
@admin_required
def api_admin_empleados_item(clave):
    conexion = get_db_connection()
    try:
        with conexion.cursor() as cursor:
            if request.method == 'PUT':
                data = request.get_json()
                
                if clave == session.get('usuario_id') and data['rol'] != 'Admin':
                    return jsonify({"error": "Seguridad: No puedes quitarte el rol de Administrador a ti mismo."}), 400
                
                if data.get('password'):
                    pwd_hash = generate_password_hash(data['password'])
                    cursor.execute(
                        """UPDATE empleados SET Usuario = %s, PasswordHash = %s, Rol = %s, Nombre1 = %s, Nombre2 = %s, ApellidoP = %s, ApellidoM = %s, Telefono = %s, Email = %s 
                           WHERE ClaveEmpleado = %s""",
                        (data['usuario'], pwd_hash, data['rol'], data['nombre1'], data.get('nombre2'), data['apellidop'], data.get('apellidom'), data.get('telefono'), data.get('email'), clave)
                    )
                else:
                    cursor.execute(
                        """UPDATE empleados SET Usuario = %s, Rol = %s, Nombre1 = %s, Nombre2 = %s, ApellidoP = %s, ApellidoM = %s, Telefono = %s, Email = %s 
                           WHERE ClaveEmpleado = %s""",
                        (data['usuario'], data['rol'], data['nombre1'], data.get('nombre2'), data['apellidop'], data.get('apellidom'), data.get('telefono'), data.get('email'), clave)
                    )
                conexion.commit()
                return jsonify({"mensaje": "Empleado actualizado"}), 200
            elif request.method == 'DELETE':
                if clave == session.get('usuario_id'):
                    return jsonify({"error": "No puedes eliminarte a ti mismo"}), 400
                cursor.execute("DELETE FROM empleados WHERE ClaveEmpleado = %s", (clave,))
                conexion.commit()
                return jsonify({"mensaje": "Empleado eliminado permanentemente"}), 200
    except pymysql.err.IntegrityError:
        conexion.rollback()
        return jsonify({"error": "No se puede eliminar a este empleado porque ya ha procesado ventas. Te recomendamos Desactivarlo."}), 400
    except Exception as e:
        conexion.rollback()
        return jsonify({"error": str(e)}), 400
    finally:
        conexion.close()

@app.route('/api/admin/empleados/<string:clave>/toggle', methods=['PUT'])
@admin_required
def api_admin_empleados_toggle(clave):
    if clave == session.get('usuario_id'):
        return jsonify({"error": "No puedes cambiar tu propio estado"}), 400
    conexion = get_db_connection()
    try:
        with conexion.cursor() as cursor:
            data = request.get_json()
            nuevo_estado = data['activo']
            cursor.execute("UPDATE empleados SET Activo = %s WHERE ClaveEmpleado = %s", (nuevo_estado, clave))
            conexion.commit()
            return jsonify({"mensaje": "Estado de empleado actualizado"}), 200
    except Exception as e:
        conexion.rollback()
        return jsonify({"error": str(e)}), 400
    finally:
        conexion.close()

@app.route('/api/admin/ventas', methods=['GET'])
@admin_required
def api_admin_ventas():
    conexion = get_db_connection()
    try:
        with conexion.cursor() as cursor:
            cursor.execute("""
                SELECT v.ClaveVenta, v.FechaHora, e.Usuario as Empleado, 
                       COALESCE(SUM(d.Cantidad * d.PrecioVenta), 0) as Total, COALESCE(SUM(d.Cantidad), 0) as Articulos
                FROM venta v 
                LEFT JOIN detalleventa d ON v.ClaveVenta = d.ClaveVenta 
                LEFT JOIN empleados e ON v.ClaveEmpleado = e.ClaveEmpleado 
                GROUP BY v.ClaveVenta 
                ORDER BY v.FechaHora DESC
            """)
            return jsonify(cursor.fetchall()), 200
    finally:
        conexion.close()

@app.route('/api/admin/ventas/exportar', methods=['GET'])
@admin_required
def api_admin_ventas_exportar():
    conexion = get_db_connection()
    try:
        with conexion.cursor() as cursor:
            cursor.execute("""
                SELECT v.ClaveVenta as Ticket, v.FechaHora as Fecha, e.Usuario as Empleado, 
                       COALESCE(SUM(d.Cantidad * d.PrecioVenta), 0) as Total, COALESCE(SUM(d.Cantidad), 0) as Articulos
                FROM venta v 
                LEFT JOIN detalleventa d ON v.ClaveVenta = d.ClaveVenta 
                LEFT JOIN empleados e ON v.ClaveEmpleado = e.ClaveEmpleado 
                GROUP BY v.ClaveVenta 
                ORDER BY v.FechaHora DESC
            """)
            ventas = cursor.fetchall()
            
            # Crear CSV en memoria
            si = StringIO()
            cw = csv.writer(si)
            # Escribir encabezados
            cw.writerow(['Ticket', 'Fecha', 'Empleado', 'Total Venta ($)', 'Articulos Vendidos'])
            # Escribir datos
            for v in ventas:
                cw.writerow([v['Ticket'], v['Fecha'], v['Empleado'], v['Total'], v['Articulos']])
                
            output = si.getvalue()
            
            return Response(
                output,
                mimetype="text/csv",
                headers={"Content-Disposition": "attachment;filename=reporte_ventas.csv"}
            )
    finally:
        conexion.close()

@app.route('/api/admin/ventas/<string:clave>', methods=['GET'])
@admin_required
def api_admin_ventas_detalle(clave):
    conexion = get_db_connection()
    try:
        with conexion.cursor() as cursor:
            cursor.execute("""
                SELECT d.SKU, p.Nombre, d.Cantidad, d.PrecioVenta, (d.Cantidad * d.PrecioVenta) as Subtotal
                FROM detalleventa d
                LEFT JOIN producto p ON d.SKU = p.SKU
                WHERE d.ClaveVenta = %s
            """, (clave,))
            return jsonify(cursor.fetchall()), 200
    finally:
        conexion.close()

# --- 6. RUTAS API PARA ESTADÍSTICAS AVANZADAS ---
@app.route('/api/admin/estadisticas/ventas_mayores', methods=['GET'])
@admin_required
def api_admin_est_ventas_mayores():
    conexion = get_db_connection()
    try:
        with conexion.cursor() as cursor:
            cursor.execute("""
                SELECT v.ClaveVenta as Ticket, v.FechaHora, SUM(d.Cantidad * d.PrecioVenta) as Total
                FROM venta v
                INNER JOIN detalleventa d ON v.ClaveVenta = d.ClaveVenta
                GROUP BY v.ClaveVenta
                HAVING SUM(d.Cantidad * d.PrecioVenta) > 500
                ORDER BY Total DESC
            """)
            return jsonify(cursor.fetchall()), 200
    finally:
        conexion.close()

@app.route('/api/admin/estadisticas/estancados', methods=['GET'])
@admin_required
def api_admin_est_estancados():
    conexion = get_db_connection()
    try:
        with conexion.cursor() as cursor:
            cursor.execute("""
                SELECT SKU, Nombre, Stock 
                FROM producto 
                WHERE SKU NOT IN (
                    SELECT DISTINCT SKU FROM detalleventa
                )
            """)
            return jsonify(cursor.fetchall()), 200
    finally:
        conexion.close()

@app.route('/api/admin/estadisticas/mejores_empleados', methods=['GET'])
@admin_required
def api_admin_est_mejores_empleados():
    conexion = get_db_connection()
    try:
        with conexion.cursor() as cursor:
            cursor.execute("""
                SELECT e.Usuario as Empleado, e.Nombre1 as Nombre, SUM(d.Cantidad) as ArticulosVendidos
                FROM empleados e
                INNER JOIN venta v ON e.ClaveEmpleado = v.ClaveEmpleado
                INNER JOIN detalleventa d ON v.ClaveVenta = d.ClaveVenta
                GROUP BY e.ClaveEmpleado
                HAVING SUM(d.Cantidad) > (
                    SELECT COALESCE(AVG(TotalArticulos), 0) FROM (
                        SELECT SUM(Cantidad) as TotalArticulos 
                        FROM detalleventa 
                        GROUP BY ClaveVenta
                    ) as PromedioVentas
                )
            """)
            return jsonify(cursor.fetchall()), 200
    finally:
        conexion.close()

@app.route('/api/admin/estadisticas/top_productos', methods=['GET'])
@admin_required
def api_admin_est_top_productos():
    conexion = get_db_connection()
    try:
        with conexion.cursor() as cursor:
            cursor.execute("""
                SELECT p.Nombre, COALESCE(p.Marca, '-') as Marca, SUM(d.Cantidad) as UnidadesVendidas, SUM(d.Cantidad * d.PrecioVenta) as IngresosGenerados
                FROM producto p
                INNER JOIN detalleventa d ON p.SKU = d.SKU
                GROUP BY p.SKU
                ORDER BY UnidadesVendidas DESC
                LIMIT 5
            """)
            return jsonify(cursor.fetchall()), 200
    finally:
        conexion.close()

if __name__ == '__main__':
    app.run(debug=True)