
from fastapi import FastAPI, HTTPException, Query


# Importa i modelli Pydantic
from modelli_pydantic_backend import (
    DeleteRequest, EvaluateJudgeRequest, EvaluateJudgeResponse, ParseRequest, ParseResponse, DomainsResponse,
    GoldStandardResponse, GoldStandardUrlsResponse, FullGoldStandardResponse, AddWebResourceRequest, StatusResponse,
    AddGoldStandardRequest, EvaluateRequest, EvaluateResponse, StatusResponse, TokenLevelEval
)

# Importa le funzioni di utilità per il Gold Standard
from gs_eval import load_domains, load_full_gs, calculate_token_level_eval

# Importa i parser specifici per ogni dominio
from parser_wikipedia import parser_wikipedia
from parser_sciencedaily import parser_sciencedaily
from parser_ecb import parser_ecb
from parser_travel import parser_travel

# Inizializzazione app
app = FastAPI(title="Minerva API")

# Pattern Dispatcher: Mappa ogni dominio al rispettivo parser
# La chiave è il dominio, il valore è la funzione di parsing corrispondente.
PARSER_DISPATCHER = {
    "it.wikipedia.org": parser_wikipedia,
    "www.sciencedaily.com": parser_sciencedaily,
    "www.ecb.europa.eu": parser_ecb,
    "travel.gc.ca": parser_travel
}

# Endpoint relativi ai domini e al parsing
@app.get("/domains", response_model=DomainsResponse)
def get_domains():
    """
    Restituisce la lista dei domini supportati caricati dal file JSON.
    """
    lista_domini = load_domains()
    return DomainsResponse(domains=lista_domini)


@app.get("/parse", response_model=ParseResponse)
async def parse_url(url: str = Query(...)):
    """
    Effettua il parsing di un URL.
    Il parser viene selezionato in automatico tramite il Dispatcher.
    """
    domains = load_domains()
    domain = next((d for d in domains if d in url), None)
    print(f"Dominio trovato dal JSON: '{domain}'")
    
    if not domain:
        raise HTTPException(status_code=400, detail="Dominio non supportato")
        
    parser_function = PARSER_DISPATCHER.get(domain)
    print(f"parser_function: {parser_function}")
    
    try:
        parser_result = await parser_function(url=url)
    except ConnectionError as e:
        # Se l'URL non è raggiungibile
        raise HTTPException(status_code=404, detail=f"URL irraggiungibile: {str(e)}")
    except Exception as e:
        # Se il parser ha un bug interno
        raise HTTPException(status_code=500, detail=f"Errore del parser: {str(e)}")
    return ParseResponse(**parser_result)


@app.post("/parse", response_model=ParseResponse)
async def parse_post_endpoint(payload: ParseRequest):
    """
    Effettua il parsing di un documento passando l'HTML in locale.
    """
    domains = load_domains()
    domain = next((d for d in domains if d in payload.url), None)
    
    if not domain:
        raise HTTPException(status_code=400, detail="Dominio non supportato")

    parser_function = PARSER_DISPATCHER.get(domain)

    try:
        # Passiamo URL e HTML grezzo al parser
        parser_result = await parser_function(url=payload.url, html_text=payload.html_text)
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Errore interno del server durante il parsing: {str(e)}"
        )
        
    return ParseResponse(**parser_result)



# Endpoint relativi al gold standard

@app.get("/gold_standard", response_model=GoldStandardResponse)
def get_gold_standard(url: str = Query(...)):
    """
    Restituisce un singolo elemento del Gold Standard basandosi sull'URL fornito.
    """
    domains = load_domains()
    domain = next((d for d in domains if d in url), None)
    
    if not domain:
        raise HTTPException(status_code=400, detail="Dominio non supportato")
        
    gs_list = load_full_gs(domain)
    
    # Cerca l'elemento specifico tramite URL
    entry = next((item for item in gs_list if item.get("url") == url), None)
    
    if not entry:
        raise HTTPException(status_code=404, detail="URL non presente nel Gold Standard")
        
    return GoldStandardResponse(**entry)

@app.get("/gold_standard_urls", response_model=GoldStandardUrlsResponse)
def get_gold_standard_urls(domain: str = Query(...)):
    """
    Restituisce la lista degli URL di un GS per un dominio specifico.
    Caricando le info dal DB (attualmente simula usando load_full_gs locale).
    """
    domains = load_domains()
    if domain not in domains:
        raise HTTPException(status_code=400, detail="Dominio non supportato")
        
    gs_list = load_full_gs(domain)
    if not gs_list:
        raise HTTPException(status_code=404, detail="Gold Standard vuoto o inesistente per questo dominio")
    
    # Estrae solo gli URL dal Gold Standard
    urls = [item.get("url") for item in gs_list if "url" in item]
    
    # TODO: In futuro, estrarre questi dati tramite query SQL sulla tabella `gold_standard`
    return GoldStandardUrlsResponse(gold_standard_urls=urls)


@app.get("/full_gold_standard", response_model=FullGoldStandardResponse)
def get_full_gs(domain: str = Query(...)):
    """
    Restituisce l'intero contenuto del Gold Standard per un determinato dominio.
    """
    domains = load_domains()
    if domain not in domains:
        raise HTTPException(status_code=400, detail="Dominio non supportato")
        
    gs_list = load_full_gs(domain)
    
    if not gs_list:
        raise HTTPException(status_code=404, detail="Il Gold Standard di questo dominio è vuoto o inesistente")
        
    return FullGoldStandardResponse(gold_standard=gs_list)


@app.post("/evaluate_judge", response_model=EvaluateJudgeResponse)
async def evaluate_judge_endpoint(payload: EvaluateJudgeRequest):
    """
    Dato risultato parsing e gold_text, restituisce la valutazione dell'LLM-as-Judge.
    Nota: Prima della valutazione bisognerebbe rimuovere il markdown dal parsed_text.
    """
    # TODO: Integrare la chiamata al container Ollama tramite le librerie appropriate (es. HTTP o client Ollama)
    # per ora restituiamo un mock conforme alle specifiche
    
    try:
        # ESEMPIO MOCK LLM
        mock_score = 4
        mock_feedback = "Il testo contiene le informazioni principali ma preserva qualche residuo di boilerplate."
        
        return EvaluateJudgeResponse(
            model_name="llama3.2:3b", # Oppure il modello che deciderete di usare
            judge_score=mock_score,
            judge_feedback=mock_feedback
        )
    except Exception as e:
         raise HTTPException(status_code=500, detail=f"Errore nella valutazione LLM: {str(e)}")


# --- Endpoint Gestione DB (Obiettivi 5 e 6) ---

@app.post("/add_web_resource")
def add_web_resource(payload: AddWebResourceRequest):
    """
    Aggiunge una risorsa web nella tabella web_resources.
    """
    # TODO: Implementare query INSERT in MariaDB sulla tabella `web_resources` (url, html_text, domain, ecc.)
    # try:
    #     db.execute("INSERT INTO web_resources (url, html_text) VALUES (?, ?)", (payload.url, payload.html_text))
    # except sqlite3.IntegrityError: return {"status": "error"}
    
    return {"status": "ok"}


@app.post("/add_gold_standard")
def add_gold_standard(payload: AddGoldStandardRequest):
    """
    Aggiunge un'entry nella tabella gold_standard.
    La web_resource corrispondente deve già esistere nel DB (Foreign Key).
    """
    # TODO: Implementare query INSERT in MariaDB sulla tabella `gold_standard`
    # Assicurarsi di gestire l'errore se l'URL non esiste in `web_resources`
    
    return {"status": "ok"}


@app.delete("/web_resource")
def delete_web_resource(payload: DeleteRequest):
    """
    Rimuove una risorsa web dalla tabella web_resources e a cascata il gold_standard associato.
    """
    # TODO: Eseguire DELETE FROM web_resources WHERE url = ? 
    # (Il DB dovrebbe gestire l'eliminazione a cascata se configurata la FK, altrimenti rimuovere prima da gold_standard)
    
    return {"status": "ok"}


@app.delete("/gold_standard")
def delete_gold_standard(payload: DeleteRequest):
    """
    Rimuove una risorsa specifica dalla tabella gold_standard.
    """
    # TODO: Eseguire DELETE FROM gold_standard WHERE url = ?
    
    return {"status": "ok"}


@app.get("/db_stats")
def get_db_stats():
    """
    Restituisce statistiche generali calcolate dai dati nel DB.
    """
    # TODO: Eseguire COUNT(*) sulle varie tabelle (es. quante web resources, quanti domini, ecc.)
    return {
        "total_web_resources": 0,
        "total_gold_standard_entries": 0,
        "average_eval_f1": 0.0
    }


@app.get("/db_schema")
def get_db_schema():
    """
    Restituisce lo schema del DB.
    """
    # TODO: Fare una query DESCRIBE sulle tabelle del DB o restituire una mappa fissa della configurazione
    return {
        "web_resources": ["url (PK)", "domain", "title", "html_text", "created_at"],
        "gold_standard": ["url (PK/FK)", "gold_text", "created_at"]
    }


@app.get("/status", response_model=StatusResponse)
def get_status():
    """
    Restituisce lo stato dei componenti del sistema (API, Database, LLM).
    """
    # TODO: Implementare ping/check per MariaDB e container Ollama
    return StatusResponse(status="Tutti i sistemi sono operativi (API in ascolto).")


# Endpoint relativi alla valutazione

@app.post("/evaluate", response_model=EvaluateResponse)
def evaluate_texts(payload: EvaluateRequest):
    """
    Calcola le metriche (Precision, Recall, F1) confrontando un testo parsato con uno di riferimento
    (gold text).
    """
    try:
        res = calculate_token_level_eval(payload.parsed_text, payload.gold_text)
        return EvaluateResponse(token_level_eval=TokenLevelEval(**res), x_eval={})
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Errore nel calcolo delle metriche: {str(e)}")


@app.get("/full_gs_eval", response_model=EvaluateResponse)
async def full_gs_eval(domain: str = Query(...)):
    """
    Calcola la media delle metriche eseguendo il parser su tutto il Gold Standard di un dominio.
    """
    domains = load_domains()
    if domain not in domains:
        raise HTTPException(status_code=400, detail="Dominio non supportato")
        
    gs_list = load_full_gs(domain)
    if not gs_list:
        raise HTTPException(status_code=404, detail="Il Gold Standard di questo dominio è vuoto")
        
    total_precision, total_recall, total_f1 = 0.0, 0.0, 0.0
    parser_function = PARSER_DISPATCHER.get(domain)
    
    for entry in gs_list:
        gold_text = entry.get("gold_text", "")
        url = entry.get("url", "")
        html_text = entry.get("html_text", "")

    
        try:
            parser_result = await parser_function(url=url, html_text=html_text)
            parsed_text = parser_result.get("parsed_text", "")
        except Exception:
            parsed_text = ""
        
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