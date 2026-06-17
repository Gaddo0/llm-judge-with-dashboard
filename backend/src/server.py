from urllib.parse import urlparse
import mariadb
import requests
from database import get_db_connection
from llm_judge import evaluate_with_llm

from fastapi import FastAPI, HTTPException, Query


# Importa i modelli Pydantic
from modelli_pydantic_backend import (
    DeleteRequest, EvaluateJudgeRequest, EvaluateJudgeResponse, ParseRequest, ParseResponse, DomainsResponse,
    GoldStandardResponse, GoldStandardUrlsResponse, FullGoldStandardResponse, AddWebResourceRequest, StatusResponse,
    AddGoldStandardRequest, EvaluateRequest, EvaluateResponse, TokenLevelEval, DbStats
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
    Effettua il parsing di un documento.
    Se 'local' è True e c'è 'html_text', usa il testo locale.
    Se 'local' è False, si scarica l'HTML direttamente dall'URL.
    """
    domains = load_domains()
    domain = next((d for d in domains if d in payload.url), None)
    
    if not domain:
        raise HTTPException(status_code=400, detail="Dominio non supportato")

    parser_function = PARSER_DISPATCHER.get(domain)

    try:
        # Se il frontend ci dice che è locale E ha inviato l'HTML, passiamo entrambi
        if getattr(payload, 'local', False) and payload.html_text:
            parser_result = await parser_function(url=payload.url, html_text=payload.html_text)
            
        # Altrimenti (local=False), passiamo SOLO l'URL e il parser lo scaricherà da internet
        else:
            parser_result = await parser_function(url=payload.url)
            
    except ConnectionError as e:
        raise HTTPException(status_code=404, detail=f"URL irraggiungibile: {str(e)}")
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
    """
    try:
        llm_response = evaluate_with_llm(payload.parsed_text, payload.gold_text)
        
        return EvaluateJudgeResponse(
            model_name="gemma3:1b",
            judge_score=llm_response.get("score", 1),
            judge_feedback=llm_response.get("feedback", "Nessun feedback")
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Errore LLM: {str(e)}")


# --- Endpoint Gestione DB (Obiettivi 5 e 6) ---

@app.post("/add_web_resource")
def add_web_resource(payload: AddWebResourceRequest):
    conn = get_db_connection()
    if not conn: raise HTTPException(status_code=500, detail="Database offline")
    
    domain = urlparse(payload.url).netloc.replace("www.", "")
    
    try:
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO web_resources (url, domain, title, html_text) VALUES (?, ?, ?, ?)",
            (payload.url, domain, "Titolo Estratto", payload.html_text)
        )
        conn.commit()
    except mariadb.IntegrityError:
        conn.close()
        raise HTTPException(status_code=400, detail="URL già presente nel DB")
    finally:
        conn.close()
    return {"status": "ok"}

@app.post("/add_gold_standard")
def add_gold_standard(payload: AddGoldStandardRequest):
    conn = get_db_connection()
    if not conn: raise HTTPException(status_code=500, detail="Database offline")
    
    try:
        cursor = conn.cursor()
        cursor.execute("SELECT id FROM web_resources WHERE url = ?", (payload.url,))
        row = cursor.fetchone()
        
        if not row:
            raise HTTPException(status_code=404, detail="Risorsa Web non trovata per questo URL. Aggiungila prima!")
            
        resource_id = row[0]
        
        try:
            cursor.execute(
                "INSERT INTO gold_standard (resource_id, gold_text) VALUES (?, ?)",
                (resource_id, payload.gold_text)
            )
        except mariadb.IntegrityError:
            cursor.execute(
                "UPDATE gold_standard SET gold_text = ? WHERE resource_id = ?",
                (payload.gold_text, resource_id)
            )
        conn.commit()
    finally:
        conn.close()
    return {"status": "ok"}

@app.get("/db_stats", response_model=DbStats)
def get_db_stats():
    conn = get_db_connection()
    if not conn: 
        raise HTTPException(status_code=500, detail="Database offline")
    
    # 1. Inizializziamo i dizionari in modo che contengano tutti i domini supportati 
    # partendo da valori a zero. Questo evita errori nel frontend se un dominio non ha ancora dati.
    domains = load_domains()
    web_res = {domain: 0 for domain in domains}
    gold_std = {domain: 0 for domain in domains}
    avg_evals = {domain: {"token_level_eval": {"precision": 0.0, "recall": 0.0, "f1": 0.0}} for domain in domains}
    avg_judges = {domain: {"judge_score": 0.0} for domain in domains}
    
    try:
        cursor = conn.cursor()
        
        # 2. Conteggio web_resources per dominio
        cursor.execute("SELECT domain, COUNT(*) FROM web_resources GROUP BY domain")
        for row in cursor.fetchall():
            domain = row[0]
            count = row[1]
            if domain in web_res: # Assicura che il dominio sia tra quelli supportati
                web_res[domain] = count
                
        # 3. Conteggio gold_standard per dominio (tramite JOIN)
        cursor.execute("""
            SELECT w.domain, COUNT(g.id) 
            FROM web_resources w
            JOIN gold_standard g ON w.id = g.resource_id
            GROUP BY w.domain
        """)
        for row in cursor.fetchall():
            domain = row[0]
            count = row[1]
            if domain in gold_std:
                gold_std[domain] = count
                
        # 4. Calcolo medie delle valutazioni (token level e LLM score) per dominio
        # Usiamo i nomi corretti: precision_val, recall_val, f1_val, llm_score
        cursor.execute("""
            SELECT w.domain, 
                   AVG(e.precision_val), 
                   AVG(e.recall_val), 
                   AVG(e.f1_val), 
                   AVG(e.llm_score)
            FROM web_resources w
            JOIN evaluations e ON w.id = e.resource_id
            GROUP BY w.domain
        """)
        for row in cursor.fetchall():
            domain = row[0]
            if domain in avg_evals:
                avg_evals[domain] = {
                    "token_level_eval": {
                        "precision": round(row[1] or 0.0, 4),
                        "recall": round(row[2] or 0.0, 4),
                        "f1": round(row[3] or 0.0, 4)
                    }
                }
                avg_judges[domain] = {
                    "judge_score": round(row[4] or 0.0, 4)
                }
                
        # 5. Restituisce i dati impacchettati nel modello DbStats
        return DbStats(
            web_resources=web_res,
            gold_standard=gold_std,
            avg_eval=avg_evals,
            avg_eval_judge=avg_judges
        )
        
    except mariadb.Error as e:
        raise HTTPException(status_code=500, detail=f"Errore query DB: {str(e)}")
    finally:
        cursor.close()
        conn.close()

@app.get("/status", response_model=StatusResponse)
def get_status():
    # Il backend risponde, quindi è "ok"
    backend_status = "ok"
    
    # Controllo Database
    db_status = "ok"
    conn = get_db_connection()
    if not conn: 
        db_status = "error"
    else: 
        conn.close()
        
    # Controllo Ollama
    llm_status = "error"
    try:
        r = requests.get("http://ollama:11434/", timeout=2)
        if r.status_code == 200: 
            llm_status = "ok"
    except: 
        pass
        
    # Restituisce l'oggetto JSON con la struttura esatta richiesta
    return StatusResponse(
        backend=backend_status, 
        database=db_status, 
        ollama=llm_status
    )

@app.delete("/web_resource")
def delete_web_resource(payload: DeleteRequest):
    """
    Rimuove una risorsa web dalla tabella web_resources e a cascata il gold_standard associato.
    """
    conn = get_db_connection()
    if not conn:
        raise HTTPException(status_code=500, detail="Database offline")
    
    try:
        cursor = conn.cursor()
        cursor.execute("DELETE FROM web_resources WHERE url = ?", (payload.url,))
        
        conn.commit()
        
        if cursor.rowcount == 0:
            raise HTTPException(status_code=404, detail="URL della risorsa web non trovato")
    finally:
        cursor.close()
        conn.close()
        
    return {"status": "ok"}


@app.delete("/gold_standard")
def delete_gold_standard(payload: DeleteRequest):
    """
    Rimuove una risorsa specifica dalla tabella gold_standard.
    """
    conn = get_db_connection()
    if not conn:
        raise HTTPException(status_code=500, detail="Database offline")
    
    try:
        cursor = conn.cursor()
        cursor.execute(
            "DELETE FROM gold_standard WHERE resource_id = (SELECT id FROM web_resources WHERE url = ?)",
            (payload.url,)
        )
        
        conn.commit()
        
        if cursor.rowcount == 0:
            raise HTTPException(status_code=404, detail="Gold Standard non trovato per l'URL specificato")
    finally:
        cursor.close()
        conn.close()
        
    return {"status": "ok"}


@app.get("/db_schema")
def get_db_schema():
    """
    Restituisce lo schema del DB interrogando dinamicamente la struttura delle tabelle esistenti.
    """
    conn = get_db_connection()
    if not conn:
        raise HTTPException(status_code=500, detail="Database offline")
    
    schema_struttura = {}
    tabelle_da_ispezionare = ["web_resources", "gold_standard", "evaluations"]
    
    try:
        cursor = conn.cursor()
        for tabella in tabelle_da_ispezionare:
            cursor.execute(f"DESCRIBE {tabella};")
            colonne = cursor.fetchall()
            
            schema_struttura[tabella] = [colonna[0] for colonna in colonne]
    except mariadb.Error as e:
        raise HTTPException(status_code=500, detail=f"Errore durante l'ispezione dello schema: {str(e)}")
    finally:
        cursor.close()
        conn.close()
        
    return schema_struttura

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