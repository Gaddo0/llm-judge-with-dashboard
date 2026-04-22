
from fastapi import FastAPI, HTTPException, Query


# Importa i modelli Pydantic
from modelli_pydantic_backend import (
    ParseRequest, ParseResponse, DomainsResponse,
    GoldStandardResponse, FullGoldStandardResponse, 
    EvaluateRequest, EvaluateResponse, TokenLevelEval
)

# Importa le funzioni di utilità per il Gold Standard
from gs_eval import load_domains, load_full_gs, calculate_token_level_eval

# Importa i parser specifici per ogni dominio
from parser_wikipedia import parser_wikipedia
from parser_sciencedaily import parser_sciencedaily
from parser_ecb import parser_ecb
from parser_travel import parser_travel

# ==========================================
# 1. INIZIALIZZAZIONE APP E DISPATCHER
# ==========================================

app = FastAPI(title="Minerva API")

# Pattern Dispatcher: Mappa ogni dominio al rispettivo parser
#La chiave è il dominio, il valore è la funzione di parsing corrispondente.
PARSER_DISPATCHER = {
    "it.wikipedia.org": parser_wikipedia,
    "sciencedaily.com": parser_sciencedaily,
    "ecb.europa.eu": parser_ecb,
    "travel.gc.ca": parser_travel
}

# ==========================================
# 2. ENDPOINT RELATIVI AI DOMINI E AL PARSING
# ==========================================

@app.get("/domains", response_model=DomainsResponse)
def get_domains():
    """Restituisce la lista dei domini supportati caricati dal file JSON."""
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
    print(f"Dominio trovato dal JSON: '{domain}'") # <-- AGGIUNGI QUESTA
    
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


# ==========================================
# 3. ENDPOINT RELATIVI AL GOLD STANDARD
# ==========================================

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


@app.get("/full_gs", response_model=FullGoldStandardResponse)
def get_full_gs(domain: str = Query(...)):
    """
    Restituisce l'intero Gold Standard per un determinato dominio.
    """
    domains = load_domains()
    if domain not in domains:
        raise HTTPException(status_code=400, detail="Dominio non supportato")
        
    gs_list = load_full_gs(domain)
    
    if not gs_list:
        raise HTTPException(status_code=404, detail="Il Gold Standard di questo dominio è vuoto o inesistente")
        
    return FullGoldStandardResponse(gold_standard=gs_list)


# ==========================================
# 4. ENDPOINT RELATIVI ALLA VALUTAZIONE
# ==========================================

@app.post("/evaluate", response_model=EvaluateResponse)
def evaluate_texts(payload: EvaluateRequest):
    """
    Calcola le metriche (Precision, Recall, F1) confrontando un testo parsato con uno di riferimento (gold text).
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