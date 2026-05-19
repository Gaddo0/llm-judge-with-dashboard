import mariadb 

conn = mariadb.connect(
    user="root",
    password="password",        
    host="localhost",
    port=3306,
    database="testdb"
)
