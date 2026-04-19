import urllib.request
from fastapi import FastAPI, HTTPException, Query

"""Import Modelli pydantic"""
from modelli_pydantic import ParseRequest, ParseResponse, DomainsResponse,\
GoldStandardResponse, FullGoldStandardResponse, EvaluateRequest,\
EvaluateResponse, TokenLevelEval

from typing import List, Optional, Dict, Any

from gs_eval import load_domains, load_full_gs, calculate_token_level_eval




# 1. Inizializzazione dell'app FastAPI
app = FastAPI(title="Minerva API")


# ==========================================
# 3. ENDPOINT API REST
# ==========================================

@app.get("/domains", response_model=DomainsResponse)
def get_domains():
    
    # LOGICA: Carica la lista leggendo il file domains.json tramite la funzione in gs_eval.py
    lista_domini = load_domains()
    
    # OUTPUT: Restituisce l'oggetto JSON formattato
    return DomainsResponse(domains=lista_domini)

@app.get("/parse", response_model=ParseResponse)

async def parse_url(url: str = Query(...)):
    # 1. INPUT: "url" (tramite query parameter nell'URL)
    
    # 2. SELEZIONE E CONTROLLO DOMINIO
    domains = load_domains()
    # Controlla se uno dei domini autorizzati è presente all'interno dell'URL fornito
    domain = next((d for d in domains if d in url), None)
    
    # ERRORE: Se il dominio non è supportato
    if not domain:
        raise HTTPException(status_code=400, detail="Dominio non supportato")
        
    # ERRORE: Se l'URL è irraggiungibile
    try:
        req = urllib.request.Request(url, headers={'User-Agent': 'Chrome/5.0'})
        # Prova ad aprire la pagina con un timeout di 5 secondi
        urllib.request.urlopen(req, timeout=5)
    except Exception:
        # Se va in errore (es. sito down o link rotto), restituisce errore
        raise HTTPException(status_code=404, detail="URL irraggiungibile")

    # 3. PARSING E OUTPUT JSON
    # ---> QUI ANDRÀ INSERITA LA FUNZIONE DEL PARSER <---
    # Richiamera la funzione qui passando url e domain.
    # Per ora restrestituisce l'oggetto JSON di esempio della slide:
    
    return ParseResponse(
        url=url,
        domain=domain,
        title="Titolo estratto dalla pagina web",
        html_text="Html estratto dalla pagina web, input del parser",
        parsed_text="Testo pulito, output del parser di riferimento, in formato MARKDOWN"
    )

@app.post("/parse", response_model=ParseResponse)
async def parse_post_endpoint(payload: ParseRequest):
    """
    Riceve un URL e il relativo HTML tramite payload, seleziona il parser adeguato
    e restituisce il testo estratto in formato Markdown.
    """
    try:
        #Chiama la funzione del parser passando url e html_text dal payload
        #parsed_data = await process_html(url=payload.url, html=payload.html_text)
        
        # Gestione di base se il tuo collega restituisce None per i domini non supportati
        """if not parsed_data:
            raise HTTPException(
                status_code=400, 
                detail="Dominio non supportato dai parser attuali."
            )
            
        # Pydantic si assicura che il dizionario ritornato dal collega 
        # combaci perfettamente con i 5 campi richiesti
        return ParseResponse(**parsed_data)"""

    except ValueError as ve:
        # Se il tuo collega lancia un ValueError (es. "URL malformato")
        raise HTTPException(status_code=400, detail=str(ve))
    except Exception as e:
        # Catch-all per errori imprevisti per evitare che il server crashi
        raise HTTPException(
            status_code=500, 
            detail=f"Errore interno del server durante il parsing: {str(e)}"
        )

@app.get("/gold_standard", response_model=GoldStandardResponse)
def get_gold_standard(url: str = Query(...)):
    # 1. INPUT: "url" richiesto come parametro
    
    # 2. CONTROLLO DOMINIO SUPPORTATO
    domains = load_domains()
    domain = next((d for d in domains if d in url), None)
    
    if not domain:
        # ERRORE: Se il dominio non è supportato
        raise HTTPException(status_code=400, detail="Dominio non supportato")
    
    # Carichiamo il file json del Gold Standard corrispondente al dominio
    gs_list = load_full_gs(domain)
    
    # Se il file non esiste o è vuoto
    if not gs_list:
         raise HTTPException(status_code=404, detail="Nessun Gold Standard per questo dominio")

    # 3. RICERCA DELL'URL NEL GOLD STANDARD
    entry = next((item for item in gs_list if item.get("url") == url), None)
    
    if not entry:
         # ERRORE: L'URL fornito non è presente all'interno del file JSON del Gold Standard
         raise HTTPException(status_code=404, detail="L'URL non è nel GS")
         
    # 4. OUTPUT JSON
    return GoldStandardResponse(**entry)

@app.get("/full_gold_standard", response_model=FullGoldStandardResponse)
def get_full_gold_standard(domain: str = Query(...)):
    # 1. INPUT: "domain" richiesto come parametro nell'URL
    
    # 2. CONTROLLO DOMINIO SUPPORTATO
    domains = load_domains()
    if domain not in domains:
        # ERRORE: Se il dominio non è supportato
        raise HTTPException(status_code=400, detail="Dominio non supportato")
        
    # 3. CARICAMENTO DATI
    gs_list = load_full_gs(domain)
    if not gs_list:
         raise HTTPException(status_code=404, detail="Nessun Gold Standard per questo dominio")
         
    # 4. OUTPUT JSON
    return FullGoldStandardResponse(gold_standard=gs_list)

@app.post("/evaluate", response_model=EvaluateResponse)
def evaluate_texts(request: EvaluateRequest):
    """Calcola le metriche date due stringhe di testo."""
    eval_dict = calculate_token_level_eval(request.parsed_text, request.gold_text)
    return EvaluateResponse(token_level_eval=TokenLevelEval(**eval_dict), x_eval={})


@app.get("/full_gs_eval", response_model=EvaluateResponse)
async def full_gs_eval(domain: str = Query(...)):
    """Calcola la media delle metriche su tutto il Gold Standard di un dominio."""
    domains = load_domains()
    if domain not in domains:
        raise HTTPException(status_code=400, detail="Dominio non supportato")
        
    gs_list = load_full_gs(domain)
    if not gs_list:
        raise HTTPException(status_code=404, detail="Il Gold Standard di questo dominio è vuoto")
        
    total_precision, total_recall, total_f1 = 0.0, 0.0, 0.0
    
    for entry in gs_list:
        gold_text = entry.get("gold_text", "")
        
        # ---> ATTENZIONE: INSERIRE QUI IL PARSER REALE <---
        # Qui dovrai usare il parser per ottenere il testo reale dal sito.
        # Per ora fingiamo che il parser sia perfetto e restituisca il gold_text.
        parsed_text = gold_text 
        
        res = calculate_token_level_eval(parsed_text, gold_text)
        total_precision += res["precision"]
        total_recall += res["recall"]
        total_f1 += res["f1"]
        
    count = len(gs_list)
    avg_eval = TokenLevelEval(
        precision=round(total_precision / count, 4),
        recall=round(total_recall / count, 4),
        f1=round(total_f1 / count, 4)
    )
    
    return EvaluateResponse(token_level_eval=avg_eval, x_eval={})