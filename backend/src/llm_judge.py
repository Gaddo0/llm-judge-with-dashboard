import requests
import json

def evaluate_with_llm(parsed_text: str, gold_text: str) -> dict:
    """
    Invia il testo estratto e il gold standard al modello Ollama locale.
    Restituisce un dizionario con 'score' (1-5) e 'feedback'.
    """
    url = "http://ollama:11434/api/generate"
    
    prompt = f"""
    Sei un giudice imparziale. Valuta la qualità del testo estratto rispetto al testo originale di riferimento.
    Assegna uno score da 1 a 5 (dove 5 è perfetto e 1 è pessimo).
    Fornisci un breve feedback motivando il voto.
    
    Testo estratto: "{parsed_text[:2000]}"
    Testo originale: "{gold_text[:2000]}"
    
    Restituisci SOLO un JSON valido e pulito con le chiavi "score" (numero) e "feedback" (stringa).
    """
    
    payload = {
        "model": "gemma3:1b",
        "prompt": prompt,
        "format": "json",
        "stream": False
    }
    
    try:
        response = requests.post(url, json=payload, timeout=60)
        response.raise_for_status()
        
        testo_risposta = response.json().get('response', '{}').strip()
        
        if testo_risposta.startswith("```json"):
            testo_risposta = testo_risposta.strip("```json").strip("```").strip()
            
        return json.loads(testo_risposta)
        
    except Exception as e:
        print(f"Errore LLM: {e}")
        return {"score": 1, "feedback": f"Errore di connessione a Ollama: {str(e)}"}