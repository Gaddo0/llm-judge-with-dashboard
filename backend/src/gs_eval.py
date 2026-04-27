from pathlib import Path
import json
import re

# Salgo di due cartelle per arrivare alla root del progetto (gs_eval.py -> root -> backend -> PROGETTO)
SRC_DIR = Path(__file__).parent
BACKEND_DIR = SRC_DIR.parent
PROJECT_DIR = BACKEND_DIR.parent
DOMAINS_FILE = PROJECT_DIR / "domains.json"
GS_DIR = PROJECT_DIR / "gs_data"
#Stampo i percorsi per verificare che siano corretti
print(f"Domain file path: {DOMAINS_FILE}")
print(f"GS directory path: {GS_DIR}")

def load_domains() -> list:
    try:
        with open(DOMAINS_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            return data.get("domains", [])
    except FileNotFoundError:
        print(f"ERRORE CRITICO: Il file {DOMAINS_FILE} non esiste dentro il container!")
        return []
    except Exception as e:
        print(f"ERRORE di lettura o formato JSON: {e}")
        return []

def load_full_gs(domain: str) -> list:
    """Legge il file JSON del Gold Standard per un dominio specifico."""
    # Sostituisce il punto con l'underscore per il nome del file, ad esempio "dominio1.com" diventa "dominio1_com_gs.json"
    filename = f"{domain.replace('.', '_')}_gs.json"
    # Uniamo la stringa della cartella con il nome del file
    filepath = GS_DIR / filename
    
    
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
    
    
    #1 CREAZIONE DEI TOKEN
    tokens_estratti = set(re.findall(r'\b\w+\b', parsed_text.lower()))
    tokens_gs = set(re.findall(r'\b\w+\b', gold_text.lower()))
    
    # 3. CALCOLO METRICHE
    intersezione = len(tokens_estratti.intersection(tokens_gs))
    
    # Calcolo Precision
    if len(tokens_estratti) > 0:
        precision = intersezione / len(tokens_estratti)
    else:
        precision = 0.0

    # Calcolo Recall
    if len(tokens_gs) > 0:
        recall = intersezione / len(tokens_gs)
    else:
        recall = 0.0

    # Calcolo F1-Score
    if (precision + recall) > 0:
        f1_score = 2 * (precision * recall) / (precision + recall)
    else:
        f1_score = 0.0
    
    return {
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "f1": round(f1_score, 4)
    }