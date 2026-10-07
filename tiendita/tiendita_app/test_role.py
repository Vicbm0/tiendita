import pymysql

try:
    conn = pymysql.connect(
        host='localhost',
        user='E00001',
        password='admin123',
        database='tienditav2'
    )
    with conn.cursor() as cur:
        cur.execute("SELECT CURRENT_ROLE();")
        print("CURRENT_ROLE:", cur.fetchone())
        
        cur.execute("SELECT CURRENT_USER();")
        print("CURRENT_USER:", cur.fetchone())

    conn.close()
except Exception as e:
    print(f"Error: {repr(e)}")
