from gs_eval import calculate_token_level_eval
from parser_ecb import parser_ecb 
import asyncio
import json
from pathlib import Path

def get_gold_text(percorso_cartella, target_domain, target_url):
    cartella = Path(percorso_cartella)
    
    if not cartella.is_dir():
        return f"Errore: La cartella '{percorso_cartella}' non esiste!"

    # Cicla attraverso tutti i file JSON nella cartella
    for file_path in cartella.glob("*.json"):
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                dati_json = json.load(f)
                
            if isinstance(dati_json, list) and len(dati_json) > 0:
                
                # OTTIMIZZAZIONE SUPER VELOCE: 
                # Controlliamo solo il primo elemento del file. Se il dominio non è 
                # quello che stiamo cercando, ignoriamo l'intero file e passiamo al prossimo!
                primo_elemento = dati_json[0]
                if primo_elemento.get("domain") != target_domain:
                    continue  # Salta subito al prossimo file JSON
                
                # Se siamo arrivati qui, il file è quello del dominio giusto!
                # Ora cerchiamo l'URL esatto
                for articolo in dati_json:
                    if articolo.get("url") == target_url:
                        return articolo.get("gold_text")
                        
        except json.JSONDecodeError:
            print(f"Salto il file {file_path.name} perché è formattato male.")
            continue

    return "Nessuna corrispondenza trovata."

# --- TEST CON I TUOI DATI ---
# Immaginando che il percorso sia 'data/gold'
# test_testo = get_gold_text_ottimizzato("data/gold", "sciencedaily.com", "https://www.sciencedaily.com/releases/2026/04/260413043150.htm")
# print(test_testo)


link = "https://www.ecb.europa.eu/press/blog/date/2026/html/ecb.blog20260327~51b0640c39.en.html"
res = asyncio.run(parser_ecb(link))
parsed_text=res["parsed_text"]
gold_text= get_gold_text("C:/Users/giuse/laboratorio/progetto/gs_data","ecb.europa.eu", "https://www.ecb.europa.eu/press/blog/date/2026/html/ecb.blog20260327~51b0640c39.en.html")
metriche = calculate_token_level_eval(parsed_text,gold_text)

print("precision: " + str(metriche["precision"]) + "\nrecall: " + str(metriche["recall"]) + "\nf1: " + str(metriche["f1"]))
