import time
from contextlib import asynccontextmanager
from urllib.parse import urlparse
import mariadb
import requests

from fastapi import FastAPI, HTTPException, Query

from database import get_db_connection
from llm_judge import evaluate_with_llm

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


# ==========================================
# GESTIONE AVVIO (LIFESPAN) E POPOLAMENTO DB
# ==========================================
@asynccontextmanager
async def lifespan(app: FastAPI):
    print("Avvio controllo e popolamento database...")
    
    # ATTESA ATTIVA: Diamo tempo a MariaDB di accendersi (risolve l'errore 115)
    conn = None
    max_retries = 5
    for i in range(max_retries):
        conn = get_db_connection()
        if conn:
            print("Connessione al database riuscita!")
            break
        print(f"Database non pronto, riprovo tra 3 secondi... ({i+1}/{max_retries})")
        time.sleep(3)
    
    if not conn:
        print("AVVISO CRITICO: Database irraggiungibile. Il backend partirà senza connessione DB.")
    else:
        cursor = None
        try:
            cursor = conn.cursor()
            
            # 1. Controlliamo se ci sono già dati nel DB
            cursor.execute("SELECT COUNT(*) FROM web_resources")
            count = cursor.fetchone()[0]

            if count == 0:
                print("Il database è vuoto. Inizio a caricare i dati dal Gold Standard JSON...")
                domains = load_domains()
                for domain in domains:
                    gs_data = load_full_gs(domain) 
                    if not gs_data: continue
                        
                    for entry in gs_data:
                        url = entry.get("url")
                        html_text = entry.get("html_text", "")
                        title = entry.get("title", "Titolo Sconosciuto")
                        gold_text = entry.get("gold_text", "")
                        
                        try:
                            # INSERIMENTO IN WEB_RESOURCES
                            cursor.execute(
                                "INSERT INTO web_resources (url, domain, title, html_text) VALUES (?, ?, ?, ?)",
                                (url, domain, title, html_text)
                            )
                        except mariadb.IntegrityError:
                            pass # Se esiste già, andiamo oltre
                            
                        # INSERIMENTO IN GOLD_STANDARD (USANDO DIRETTAMENTE L'URL!)
                        if gold_text:
                            try:
                                cursor.execute(
                                    "INSERT INTO gold_standard (url, gold_text) VALUES (?, ?)",
                                    (url, gold_text)
                                )
                            except mariadb.IntegrityError:
                                pass
                                
                conn.commit()
                print("Popolamento automatico completato con successo!")
            else:
                print(f"Il database contiene già {count} record. Popolamento saltato.")
                
        except mariadb.Error as e:
            print(f"Errore SQL durante il popolamento automatico: {e}")
        finally:
            if cursor is not None:
                cursor.close()
            conn.close()

    yield  # Qui l'applicazione FastAPI è in esecuzione
    
    print("Spegnimento dell'API...")


# Inizializzazione app con il Lifespan moderno
app = FastAPI(title="Minerva API", lifespan=lifespan)

# ==========================================
# PARSER E DISPATCHER
# ==========================================
PARSER_DISPATCHER = {
    "it.wikipedia.org": parser_wikipedia,
    "www.sciencedaily.com": parser_sciencedaily,
    "www.ecb.europa.eu": parser_ecb,
    "travel.gc.ca": parser_travel
}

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
    if not domain:
        raise HTTPException(status_code=400, detail="Dominio non supportato")
        
    parser_function = PARSER_DISPATCHER.get(domain)
    
    try:
        parser_result = await parser_function(url=url)
    except ConnectionError as e:
        raise HTTPException(status_code=404, detail=f"URL irraggiungibile: {str(e)}")
    except Exception as e:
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
        if getattr(payload, 'local', False) and payload.html_text:
            parser_result = await parser_function(url=payload.url, html_text=payload.html_text)
        else:
            parser_result = await parser_function(url=payload.url)
    except ConnectionError as e:
        raise HTTPException(status_code=404, detail=f"URL irraggiungibile: {str(e)}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Errore interno del server: {str(e)}")
        
    return ParseResponse(**parser_result)


# ==========================================
# ENDPOINT GOLD STANDARD
# ==========================================
@app.get("/gold_standard", response_model=GoldStandardResponse)
def get_gold_standard(url: str = Query(...)):
    """
    Restituisce un singolo elemento del Gold Standard basandosi sull'URL fornito.
    """
    conn = get_db_connection()
    if not conn: raise HTTPException(status_code=500, detail="DB offline")
    cursor = None
    try:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT w.url, w.domain, w.title, w.html_text, g.gold_text
            FROM web_resources w
            JOIN gold_standard g ON w.url = g.url
            WHERE w.url = ?
        """, (url,))
        row = cursor.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="URL non presente nel Gold Standard")
        return GoldStandardResponse(
            url=row[0],
            domain=row[1],
            title=row[2],
            html_text=row[3],
            gold_text=row[4]
        )
    finally:
        if cursor is not None:
            cursor.close()
        conn.close()

@app.get("/gold_standard_urls", response_model=GoldStandardUrlsResponse)
def get_gold_standard_urls(domain: str = Query(...)):
    """
    Restituisce la lista degli URL di un GS per un dominio specifico,
    leggendoli direttamente dal database MariaDB.
    """
    domains = load_domains()
    if domain not in domains:
        raise HTTPException(status_code=400, detail="Dominio non supportato")
        
    conn = get_db_connection()
    if not conn:
        raise HTTPException(status_code=500, detail="Database offline")
        
    urls = []
    cursor = None
    try:
        cursor = conn.cursor()
        
        # JOIN tramite URL (corretto per il tuo schema)
        try:
            cursor.execute("""
                SELECT w.url 
                FROM web_resources w 
                JOIN gold_standard g ON w.url = g.url 
                WHERE w.domain = ?
            """, (domain,))
            urls = [row[0] for row in cursor.fetchall()]
        except mariadb.Error as e:
            raise HTTPException(status_code=500, detail=f"Errore schema DB: {str(e)}")

        if not urls:
            raise HTTPException(status_code=404, detail="Nessun URL Gold Standard trovato per questo dominio nel DB")
            
        return GoldStandardUrlsResponse(gold_standard_urls=urls)
        
    except mariadb.Error as e:
        raise HTTPException(status_code=500, detail=f"Errore critico DB: {str(e)}")
    finally:
        if cursor is not None:
            cursor.close()
        conn.close()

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
        raise HTTPException(status_code=404, detail="Gold Standard vuoto")
        
    return FullGoldStandardResponse(gold_standard=gs_list)


# ==========================================
# ENDPOINT VALUTAZIONI (LLM & TOKEN)
# ==========================================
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

@app.post("/evaluate", response_model=EvaluateResponse)
def evaluate_texts(payload: EvaluateRequest):
    """
    Dato il risultato del parsing e del suo GS restituisce le metriche
    """
    try:
        res = calculate_token_level_eval(payload.parsed_text, payload.gold_text)
        return EvaluateResponse(token_level_eval=TokenLevelEval(**res), x_eval={})
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Errore metriche: {str(e)}")

@app.get("/full_gs_eval", response_model=EvaluateResponse)
async def full_gs_eval(domain: str = Query(...)):
    """
    Dato un dominio restituisce la valutazione complessiva del suo gs

    """
    domains = load_domains()
    if domain not in domains:
        raise HTTPException(status_code=400, detail="Dominio non supportato")
        
    gs_list = load_full_gs(domain)
    if not gs_list:
        raise HTTPException(status_code=404, detail="Gold Standard vuoto")
        
    total_precision, total_recall, total_f1 = 0.0, 0.0, 0.0
    parser_function = PARSER_DISPATCHER.get(domain)
    
    conn = get_db_connection()
    cursor = conn.cursor() if conn else None
    
    for entry in gs_list:
        gold_text = entry.get("gold_text", "")
        url = entry.get("url", "")

        try:
            parser_result = await parser_function(url=url)
            parsed_text = parser_result.get("parsed_text", "")
        except Exception:
            parsed_text = ""
        
        # Calcolo delle metriche
        res = calculate_token_level_eval(parsed_text, gold_text)
        total_precision += res["precision"]
        total_recall += res["recall"]
        total_f1 += res["f1"]
        
        # 2. SALVA I RISULTATI NEL DB AD OGNI CICLO
        if cursor:
            try:
                cursor.execute("""
                    INSERT INTO evaluations (resource_url, precision_val, recall_val, f1_val, llm_score, llm_feedback)
                    VALUES (?, ?, ?, ?, ?, ?)
                    ON DUPLICATE KEY UPDATE
                    precision_val=VALUES(precision_val),
                    recall_val=VALUES(recall_val),
                    f1_val=VALUES(f1_val)
                """, (url, res["precision"], res["recall"], res["f1"], 0.0, ""))
            except Exception as e:
                print(f"Errore salvataggio valutazione per {url}: {e}")

    # 3. COMMIT E CHIUSURA
    if conn:
        conn.commit()
        if cursor: cursor.close()
        conn.close()

    count = len(gs_list)
    avg_eval = TokenLevelEval(
        precision=round(total_precision / count, 4),
        recall=round(total_recall / count, 4),
        f1=round(total_f1 / count, 4)
    )
    return EvaluateResponse(token_level_eval=avg_eval, judge_score=0.0, x_eval={})


# ==========================================
# ENDPOINT GESTIONE DATABASE
# ==========================================
@app.post("/add_web_resource")
def add_web_resource(payload: AddWebResourceRequest):
    """
    Aggiunge la risorsa web alla tabella
    """
    conn = get_db_connection()
    if not conn: raise HTTPException(status_code=500, detail="Database offline")
    
    domain = urlparse(payload.url).netloc
    cursor = None
    try:
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO web_resources (url, domain, title, html_text) VALUES (?, ?, ?, ?)",
            (payload.url, domain, "Titolo Estratto", payload.html_text)
        )
        conn.commit()
    except mariadb.IntegrityError:
        raise HTTPException(status_code=400, detail="URL già presente nel DB")
    finally:
        if cursor is not None: cursor.close()
        conn.close()
    return {"status": "ok"}

@app.post("/add_gold_standard")
def add_gold_standard(payload: AddGoldStandardRequest):

    """
    Aggiunge un'entry nella tabella gold_standard

    """
    conn = get_db_connection()
    if not conn: raise HTTPException(status_code=500, detail="Database offline")
    
    cursor = None
    try:
        cursor = conn.cursor()

        # CONTROLLO SE L'URL ESISTE
        cursor.execute("SELECT url FROM web_resources WHERE url = ?", (payload.url,))
        if not cursor.fetchone():
            raise HTTPException(status_code=404, detail="Risorsa web non trovata")
        try:
            # INSERIMENTO USANDO URL DIRETTAMENTE
            cursor.execute("INSERT INTO gold_standard (url, gold_text) VALUES (?, ?)", (payload.url, payload.gold_text))
        except mariadb.IntegrityError:
            # AGGIORNAMENTO USANDO URL DIRETTAMENTE
            cursor.execute("UPDATE gold_standard SET gold_text = ? WHERE url = ?", (payload.gold_text, payload.url))
        conn.commit()
    finally:
        if cursor is not None: cursor.close()
        conn.close()
    return {"status": "ok"}

@app.get("/db_stats", response_model=DbStats)
def get_db_stats():

    """
    Restituisce stats e valutazione complessiva dei dati del database

    """
    conn = get_db_connection()
    if not conn: 
        raise HTTPException(status_code=500, detail="Database offline")
    
    domains = load_domains()
    web_res = {domain: 0 for domain in domains}
    gold_std = {domain: 0 for domain in domains}
    avg_evals = {domain: {"token_level_eval": {"precision": 0.0, "recall": 0.0, "f1": 0.0}} for domain in domains}
    avg_judges = {domain: {"judge_score": 0.0} for domain in domains}
    
    cursor = None
    try:
        cursor = conn.cursor()
        
        cursor.execute("SELECT domain, COUNT(*) FROM web_resources GROUP BY domain")
        for row in cursor.fetchall():
            domain = row[0]
            if domain in web_res:
                web_res[domain] = row[1]
                
        cursor.execute("""
            SELECT w.domain, COUNT(g.url)
            FROM web_resources w
            JOIN gold_standard g ON w.url = g.url
            GROUP BY w.domain
        """)
        for row in cursor.fetchall():
            domain = row[0]
            count = row[1]
            if domain in gold_std:
                gold_std[domain] = count
                
        try:
            cursor.execute("""
                SELECT w.domain,
                    AVG(e.precision_val),
                    AVG(e.recall_val),
                    AVG(e.f1_val),
                    AVG(e.llm_score)
                FROM web_resources w
                JOIN evaluations e ON w.url = e.resource_url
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
        except mariadb.Error:
            pass 
            
        return DbStats(
            web_resources=web_res,
            gold_standard=gold_std,
            avg_eval=avg_evals,
            avg_eval_judge=avg_judges
            )
        
    except mariadb.Error as e:
        raise HTTPException(status_code=500, detail=f"Errore query DB critico: {str(e)}")
    finally:
        if cursor is not None: cursor.close()
        conn.close()

@app.delete("/web_resource")
def delete_web_resource(payload: DeleteRequest):
    """
    Rimuove una risorsa web dalla tabella
    
    """
    conn = get_db_connection()
    if not conn: raise HTTPException(status_code=500, detail="Database offline")
    
    cursor = None
    try:
        cursor = conn.cursor()
        cursor.execute("DELETE FROM web_resources WHERE url = ?", (payload.url,))
        conn.commit()
    finally:
        if cursor is not None: cursor.close()
        conn.close()
    return {"status": "ok"}

@app.delete("/gold_standard")
def delete_gold_standard(payload: DeleteRequest):

    """
    Rimuove la entry dalla tabella del GS

    """
    conn = get_db_connection()
    if not conn: raise HTTPException(status_code=500, detail="Database offline")
    
    cursor = None
    try:
        cursor = conn.cursor()
        # ELIMINAZIONE USANDO URL
        cursor.execute("DELETE FROM gold_standard WHERE url = ?", (payload.url,))
        conn.commit()
    finally:
        if cursor is not None: cursor.close()
        conn.close()
    return {"status": "ok"}

@app.get("/db_schema")
def get_db_schema():

    """
    Restituisce lo schema del db
    
    """
    conn = get_db_connection()
    if not conn: raise HTTPException(status_code=500, detail="Database offline")
    
    schema_struttura = {}
    tabelle_da_ispezionare = ["web_resources", "gold_standard", "evaluations"]
    
    cursor = None
    try:
        cursor = conn.cursor()
        for tabella in tabelle_da_ispezionare:
            try:
                cursor.execute(f"DESCRIBE {tabella};")
                colonne = cursor.fetchall()
                schema_struttura[tabella] = [colonna[0] for colonna in colonne]
            except mariadb.Error:
                pass 
    except mariadb.Error as e:
        raise HTTPException(status_code=500, detail=f"Errore schema: {str(e)}")
    finally:
        if cursor is not None: cursor.close()
        conn.close()
    return schema_struttura

@app.get("/status", response_model=StatusResponse)
def get_status():

    """
    Restituisce lo stato dei componenti del sistema: backend, database e LLM (Ollama).

    """
    backend_status = "ok"
    db_status = "ok"
    conn = get_db_connection()
    if not conn: db_status = "error"
    else: conn.close()
        
    llm_status = "error"
    try:
        r = requests.get("http://ollama:11434/", timeout=2)
        if r.status_code == 200: llm_status = "ok"
    except: pass
        
    return StatusResponse(
        backend=backend_status,
        database=db_status,
        ollama=llm_status)