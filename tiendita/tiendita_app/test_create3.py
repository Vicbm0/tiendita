import pymysql

try:
    conn = pymysql.connect(
        host='localhost',
        user='E00001',
        password='admin123',
        database='tienditav2'
    )
    with conn.cursor() as cur:
        cur.execute("CREATE USER IF NOT EXISTS 'test3'@'%' IDENTIFIED BY 'test1234'")
        print("User test3 created")
        cur.execute("GRANT 'admin_role' TO 'test3'@'%'")
        print("Role granted")
        cur.execute("SET DEFAULT ROLE 'admin_role' FOR 'test3'@'%'")
        print("Default role set")

    conn.close()
except Exception as e:
    print(f"Error: {repr(e)}")
