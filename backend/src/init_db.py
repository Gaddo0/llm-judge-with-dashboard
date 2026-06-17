import json
from pathlib import Path
import mariadb
from database import get_db_connection

# All'interno del container Docker, la cartella del progetto è montata su /app
GS_DIR = Path("/app/gs_data")

def populate_database():
    """
    Legge i file JSON del Gold Standard e popola le tabelle web_resources e gold_standard.
    """
    print("Avvio procedura di popolamento del Database...")
    conn = get_db_connection()
    if not conn:
        print("ERRORE: Impossibile connettersi a MariaDB.")
        return

    try:
        cursor = conn.cursor()
        
        # Cerca tutti i file JSON nella cartella gs_data
        json_files = list(GS_DIR.glob("*_gs.json"))
        if not json_files:
            print(f"ATTENZIONE: Nessun file JSON trovato in {GS_DIR}")
            return

        for json_file in json_files:
            print(f"Elaborazione del file: {json_file.name}...")
            with open(json_file, "r", encoding="utf-8") as f:
                data = json.load(f)

                for item in data:
                    url = item.get("url")
                    domain = item.get("domain")
                    title = item.get("title", "Titolo Non Trovato")
                    html_text = item.get("html_text", "")
                    gold_text = item.get("gold_text", "")

                    try:
                        # 1. Inseriamo la risorsa web (la PK è direttamente l'URL)
                        cursor.execute(
                            "INSERT INTO web_resources (url, domain, title, html_text) VALUES (?, ?, ?, ?)",
                            (url, domain, title, html_text)
                        )
                        
                        # 2. Inseriamo il relativo Gold Standard usando l'URL come Foreign Key!
                        cursor.execute(
                            "INSERT INTO gold_standard (url, gold_text) VALUES (?, ?)",
                            (url, gold_text)
                        )
                        
                    except mariadb.IntegrityError:
                        # Se l'URL esiste già, lo ignoriamo senza far crashare lo script
                        print(f"  -> SKIPPED: URL già presente ({url})")
                        continue
        
        # Rendiamo le modifiche permanenti!
        conn.commit()
        print("✅ Popolamento completato con successo!")

    except Exception as e:
        print(f"❌ Errore durante l'inserimento: {e}")
    finally:
        if 'cursor' in locals() and cursor:
            cursor.close()
        if conn:
            conn.close()

if __name__ == "__main__":
    populate_database()