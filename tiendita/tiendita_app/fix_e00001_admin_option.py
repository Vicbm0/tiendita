import pymysql

try:
    conn = pymysql.connect(
        host='localhost',
        user='root',
        password='',
    )
    with conn.cursor() as cur:
        cur.execute("GRANT 'admin_role' TO 'E00001'@'%' WITH ADMIN OPTION;")
        cur.execute("GRANT 'admin_role' TO 'admin'@'%' WITH ADMIN OPTION;")
        cur.execute("FLUSH PRIVILEGES;")
    conn.commit()
    conn.close()
    print("Granted admin_role with admin option to E00001 and admin.")
except Exception as e:
    print(f"Error: {e}")
