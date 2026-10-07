import pymysql

try:
    conn = pymysql.connect(
        host='localhost',
        user='root',
        password='',
    )
    with conn.cursor() as cur:
        cur.execute("GRANT CREATE USER ON *.* TO 'admin_role';")
        cur.execute("FLUSH PRIVILEGES;")
    conn.commit()
    conn.close()
    print("CREATE USER explicitly granted.")
except Exception as e:
    print(f"Error: {e}")
