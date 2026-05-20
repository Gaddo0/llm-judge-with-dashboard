import backend.src.maria_db as maria_db

def test_connection():
    """
    Esegue un test di verifica della connessione al database MariaDB e stampa le tabelle esistenti.
    """
    try:
        conn = maria_db.connect(
            user="user",
            password="userpassword",
            host="mariadb",
            port=3306,
            database="users_db"
        )
        print("Connessione al database MariaDB riuscita con successo!")
        
        # Verifica se il database legge lo schema di init.sql
        with conn.cursor() as cursor:
            cursor.execute("SHOW TABLES;")
            tabelle = cursor.fetchall()
            print("Tabelle attualmente presenti nel database:", tabelle)
            
        conn.close()
    except Exception as e:
        print(f"Errore critico di connessione al database MariaDB: {e}")

if __name__ == "__main__":
    test_connection()