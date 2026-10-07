import pymysql

try:
    conn = pymysql.connect(
        host='localhost',
        user='E00001',
        password='admin123',
        database='tienditav2'
    )
    with conn.cursor() as cur:
        cur.execute("CREATE USER IF NOT EXISTS 'test2'@'%' IDENTIFIED BY 'test1234'")
        print("User test2 created")
        cur.execute("GRANT 'empleado_role' TO 'test2'@'%'")
        print("Role granted")
        cur.execute("SET DEFAULT ROLE 'empleado_role' FOR 'test2'@'%'")
        print("Default role set")
        cur.execute("GRANT SELECT, INSERT, UPDATE ON tienditav2.* TO 'test2'@'%'")
        print("Privs granted")

    conn.close()
except Exception as e:
    print(f"Error: {repr(e)}")
