import requests
import json

def test_judge():
    url = "http://ollama:11434/api/generate"
    prompt = """
    Sei un giudice imparziale. Valuta questo testo estratto rispetto all'originale.
    Testo estratto: "Roma è la capitale."
    Testo originale: "Roma è la capitale d'Italia."
    Restituisci SOLO un JSON valido con le chiavi "score" (da 1 a 5) e "feedback".
    """
    
    payload = {
        "model": "gemma3:1b",
        "prompt": prompt,
        "format": "json",
        "stream": False
    }
    
    try:
        response = requests.post(url, json=payload)
        response.raise_for_status()
        print("Risposta cruda:", response.json()['response'])
    except Exception as e:
        print(f"Errore di connessione a Ollama: {e}")

if __name__ == "__main__":
    test_judge()