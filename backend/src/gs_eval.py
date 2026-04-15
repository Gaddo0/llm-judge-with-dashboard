import os
import json
import re

# Salgo di due cartelle per arrivare alla root del progetto (gs_eval.py -> root -> backend -> PROGETTO)
BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DOMAINS_FILE = os.path.join(BASE_DIR, "domains.json")
GS_DIR = os.path.join(BASE_DIR, "gs_data")
#Stampo i percorsi per verificare che siano corretti
#print(f"Domain file path: {DOMAINS_FILE}")
#print(f"GS directory path: {GS_DIR}")

def load_domains() -> list:
    """Legge il file domains.json e restituisce la lista dei domini."""
    try:
        with open(DOMAINS_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            return data.get("domains", [])
    except FileNotFoundError:
        return []

def load_full_gs(domain: str) -> list:
    """Legge il file JSON del Gold Standard per un dominio specifico."""
    # Sostituisce il punto con l'underscore per il nome del file, ad esempio "dominio1.com" diventa "dominio1_com_gs.json"
    #DA AGGIUSTARE STA COSA
    filename = f"{domain.replace('.', '_')}_gs.json" 
    # Uniamo la stringa della cartella con il nome del file
    filepath = f"{GS_DIR}/{filename}"
    
    
    try:
        with open(filepath, "r", encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return None# Ritorna None se il file per questo dominio non esiste


def calculate_token_level_eval(parsed_text: str, gold_text: str) -> dict:
    """Implementa la metrica obbligatoria, rimuovendo prima il markdown."""
    #Per gestire i valore None
    if not parsed_text:
        parsed_text = ""
    if not gold_text:
        gold_text = ""
    
    # 1. RIMOZIONE MARKDOWN E PUNTEGGIATURA
    # Sostituisce tutto ciò che NON è una lettera o un numero (\w) o uno spazio (\s) con uno spazio vuoto.
    # Così "**Testo!**" diventa semplicemente " testo "
    #clean_parsed = re.sub(r'[^\w\s]', ' ', parsed_text).lower() questi vanno nel parser
    #clean_gold = re.sub(r'[^\w\s]', ' ', gold_text).lower()
    
    # 2. CREAZIONE DEI TOKEN
    tokens_estratti = set(parsed_text.split())
    tokens_gs = set(gold_text.split())
    
    # 3. CALCOLO METRICHE
    intersezione = len(tokens_estratti.intersection(tokens_gs))
    
    precision = intersezione / len(tokens_estratti) if len(tokens_estratti) > 0 else 0.0
    recall = intersezione / len(tokens_gs) if len(tokens_gs) > 0 else 0.0
    if precision + recall > 0:
        f1 = (2 * precision * recall) / (precision + recall)
    else:
        f1 = 0.0
    
    return {
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "f1": round(f1, 4)
    }