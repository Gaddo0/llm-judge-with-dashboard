from pathlib import Path
import json
import re

# Salgo di due cartelle per arrivare alla root del progetto (gs_eval.py -> root -> backend -> PROGETTO)
SRC_DIR = Path(__file__).parent
BACKEND_DIR = SRC_DIR.parent
PROJECT_DIR = BACKEND_DIR.parent
DOMAINS_FILE = PROJECT_DIR / "domains.json"
GS_DIR = PROJECT_DIR / "gs_data"

def load_domains() -> list:
    """
    Legge il file domains.json e restituisce la lista dei domini supportati.
    """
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
    """
    Legge e restituisce il contenuto del file JSON del Gold Standard per un dominio specifico.
    """
    filename = f"{domain.replace('.', '_')}_gs.json"
    filepath = GS_DIR / filename
    
    
    try:
        with open(filepath, "r", encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return None #Ritorna None se il file per questo dominio non esiste


def calculate_token_level_eval(parsed_text: str, gold_text: str) -> dict:
    """
    Calcola le metriche di Precision, Recall e F1-score a livello di token
    confrontando il testo estratto con il Gold Standard.
    """
    #Per gestire i valore None
    if not parsed_text:
        parsed_text = ""
    if not gold_text:
        gold_text = ""
    
    
    # Creazione dei token
    tokens_estratti = set(re.findall(r'\b\w+\b', parsed_text.lower()))
    tokens_gs = set(re.findall(r'\b\w+\b', gold_text.lower()))
    
    # Calcolo metriche
    intersezione = len(tokens_estratti.intersection(tokens_gs))
    
    # Precision
    if len(tokens_estratti) > 0:
        precision = intersezione / len(tokens_estratti)
    else:
        precision = 0.0

    # Recall
    if len(tokens_gs) > 0:
        recall = intersezione / len(tokens_gs)
    else:
        recall = 0.0

    # F1-Score
    if (precision + recall) > 0:
        f1_score = 2 * (precision * recall) / (precision + recall)
    else:
        f1_score = 0.0
    
    return {
        "precision": round(precision, 3),
        "recall": round(recall, 3),
        "f1": round(f1_score, 3)
    }