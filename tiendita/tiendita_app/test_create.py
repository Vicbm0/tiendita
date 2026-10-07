import pymysql

try:
    conn = pymysql.connect(
        host='localhost',
        user='E00001',
        password='admin123',
        database='tienditav2'
    )
    with conn.cursor() as cur:
        # Check current privileges
        cur.execute("SHOW GRANTS")
        print("GRANTS:", cur.fetchall())

        cur.execute("CREATE USER IF NOT EXISTS 'test1'@'%' IDENTIFIED BY 'test1234'")
        print("User test1 created")
        cur.execute("SET DEFAULT ROLE 'empleado_role' FOR 'test1'@'%'")
        print("Default role set")
        cur.execute("GRANT 'empleado_role' TO 'test1'@'%'")
        print("Role granted")
        cur.execute("GRANT SELECT, INSERT, UPDATE ON tienditav2.* TO 'test1'@'%'")
        print("Privs granted")

    conn.close()
except Exception as e:
    print(f"Error: {repr(e)}")
