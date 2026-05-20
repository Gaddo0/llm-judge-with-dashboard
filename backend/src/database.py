import mariadb

def get_db_connection():
    """
    Apre e restituisce una connessione a MariaDB.
    Ritorna None se il server è offline.
    """
    try:
        conn = mariadb.connect(
            user="user",
            password="userpassword",
            host="mariadb",
            port=3306,
            database="users_db"
        )
        return conn
    except mariadb.Error as e:
        print(f"Errore connessione MariaDB: {e}")
        return None