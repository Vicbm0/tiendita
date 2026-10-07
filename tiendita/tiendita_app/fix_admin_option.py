import pymysql

try:
    conn = pymysql.connect(
        host='localhost',
        user='root',
        password='',
    )
    with conn.cursor() as cur:
        cur.execute("GRANT 'empleado_role' TO 'admin_role' WITH ADMIN OPTION;")
        cur.execute("GRANT 'admin_role' TO 'admin_role' WITH ADMIN OPTION;")
        cur.execute("FLUSH PRIVILEGES;")
    conn.commit()
    conn.close()
    print("Admin option granted.")
except Exception as e:
    print(f"Error: {e}")
