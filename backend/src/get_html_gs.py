import asyncio
import json
from parser_wikipedia import parser_wikipedia
from parser_sciencedaily import parser_sciencedaily
from parser_ecb import parser_ecb
from parser_travel import parser_travel

# Riusiamo il tuo dispatcher per comodità
PARSER_DISPATCHER = {
    "it.wikipedia.org": parser_wikipedia,
    "www.sciencedaily.com": parser_sciencedaily,
    "www.ecb.europa.eu": parser_ecb,
    "travel.gc.ca": parser_travel
}

async def estrai_html():
    print("=== ESTRATTORE HTML PER GOLD STANDARD ===")
    url = input("Inserisci l'URL della pagina: ").strip()
    
    # Capiamo quale parser usare
    domain = next((d for d in PARSER_DISPATCHER.keys() if d in url), None)
    
    if not domain:
        print("❌ Errore: Dominio non supportato dai nostri parser.")
        return
        
    parser_function = PARSER_DISPATCHER[domain]
    
    print(f"⏳ Scaricamento in corso per {domain} tramite Crawl4AI...")
    
    try:
        # Chiamiamo il tuo parser
        risultato = await parser_function(url=url)
        html_grezzo = risultato.get("html_text", "")
        
        if not html_grezzo:
            print("⚠️ Nessun HTML trovato!")
            return
            
        # MAGIA: json.dumps() converte l'HTML grezzo in una stringa perfetta per un file JSON,
        # aggiungendo i \n, \r e gestendo i conflitti con le virgolette doppie.
        html_formattato = json.dumps(html_grezzo)
        
        # Salviamo su un file per evitare che il terminale tagli il testo
        nome_file = "html_pronto_da_incollare.txt"
        with open(nome_file, "w", encoding="utf-8") as f:
            f.write(html_formattato)
            
        print("✅ SUCCESSO!")
        print("\n--- INIZIO HTML DA COPIARE ---")
        print(html_formattato)
        print("--- FINE HTML DA COPIARE ---\n")
        print(f"L'HTML formattato per il JSON è stato salvato nel file: {nome_file}")
        print("Apri il file, fai 'Seleziona Tutto' (Ctrl+A) e incollalo nel campo 'html_text' del tuo Gold Standard!")
        
    except Exception as e:
        print(f"❌ Si è verificato un errore: {e}")

if __name__ == "__main__":
    asyncio.run(estrai_html())