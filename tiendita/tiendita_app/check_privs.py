import pymysql

try:
    conn = pymysql.connect(
        host='localhost',
        user='root',
        password='',
    )
    with conn.cursor() as cur:
        # Let's try executing the command E00001 is trying to execute
        # Wait, no, let's just see the privileges E00001 has
        cur.execute("SHOW GRANTS FOR 'E00001'@'%';")
        for row in cur.fetchall():
            print(row[0])
            
        cur.execute("SELECT * FROM mysql.user WHERE User='E00001';")
        cols = [col[0] for col in cur.description]
        row = cur.fetchone()
        print(dict(zip(cols, row)))
        
    conn.close()
except Exception as e:
    print(f"Error: {e}")
