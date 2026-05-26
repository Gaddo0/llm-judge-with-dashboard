from fastapi import FastAPI, Request, Form, Query
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
import requests
import os

# Importiamo i modelli Pydantic del frontend per la validazione delle risposte
from modelli_pydantic import (
    ParsedDocument, 
    GoldStandard, 
    EvaluationResponse, 
    JudgeEvaluation, 
    DbStats, 
    SystemStatus
)

# Inizializziamo il server UI
app = FastAPI(title="Minerva Web UI")

#file static per CSS e JS
app.mount("/static", StaticFiles(directory="static"), name="static")

# Configurazione cartella template HTML
templates = Jinja2Templates(directory="templates")

# URL del server di logica (backend)
BACKEND_URL = os.getenv("BACKEND_URL", "http://127.0.0.1:8003")


@app.get("/", response_class=HTMLResponse)
async def home(request: Request):
    """
    Endpoint per la Home Page.
    Interroga il backend, valida i dati con i modelli Pydantic e mostra lo stato.
    """
    system_status = "Sconosciuto"
    stats_obj = None
    error_msg = None

    try:
        # 1. Chiamata API per lo Status + Validazione Pydantic
        res_status = requests.get(f"{BACKEND_URL}/status", timeout=2)
        if res_status.status_code == 200:
            status_model = SystemStatus(**res_status.json())
            system_status = status_model.status

        # 2. Chiamata API per le Statistiche + Validazione Pydantic
        res_stats = requests.get(f"{BACKEND_URL}/db_stats", timeout=2)
        if res_stats.status_code == 200:
            stats_obj = DbStats(**res_stats.json())

    except requests.exceptions.RequestException:
        error_msg = "Impossibile connettersi al Server di Logica (Backend offline)."
    except Exception as e:
        error_msg = f"Errore di validazione dati: {str(e)}"

    return templates.TemplateResponse(
        request=request,
        name="home.html", 
        context={
        "status": system_status,
        "stats": stats_obj,  # Passiamo l'oggetto Pydantic completo a Jinja2
        "error": error_msg
    })


# --- SEZIONE 1: PARSER TESTER & EVALUATION ---

@app.get("/parser_tester", response_class=HTMLResponse)
async def parser_tester_get(request: Request):
    """Visualizza la pagina per testare il parsing di un URL."""
    domains = []
    error_msg = None
    try:
        res = requests.get(f"{BACKEND_URL}/domains", timeout=2)
        if res.status_code == 200:
            domains = res.json().get("domains", [])
    except requests.exceptions.RequestException:
        error_msg = "Errore di connessione: impossibile recuperare i domini supportati."

    return templates.TemplateResponse(
        request=request,
        name="parser.html",
        context={
            "domains": domains,
            "error": error_msg
        }
    )


@app.post("/parser_tester", response_class=HTMLResponse)
async def parser_tester_post(request: Request, url: str = Form(...), run_judge: bool = Form(False)):
    """Invia l'URL al parser del backend e calcola le metriche usando i modelli Pydantic."""
    domains = []
    try:
        res_dom = requests.get(f"{BACKEND_URL}/domains", timeout=2)
        if res_dom.status_code == 200:
            domains = res_dom.json().get("domains", [])
    except requests.exceptions.RequestException:
        pass

    try:
        # 1. Parsing dell'URL + Validazione Pydantic
        res_parse = requests.get(f"{BACKEND_URL}/parse", params={"url": url}, timeout=10)
        
        if res_parse.status_code != 200:
            error_detail = res_parse.json().get("detail", "Errore durante il parsing.")
            return templates.TemplateResponse(
                request=request,
                name="parser.html",
                context={
                    "domains": domains,
                    "error": error_detail,
                    "url": url
                }
            )

        # Validazione del documento estratto
        parsed_doc = ParsedDocument(**res_parse.json())

        gold_text = None
        eval_metrics = None
        judge_res = None

        # 2. Controllo presenza nel Gold Standard + Validazione Pydantic
        res_gs = requests.get(f"{BACKEND_URL}/gold_standard", params={"url": url}, timeout=3)
        if res_gs.status_code == 200:
            gs_obj = GoldStandard(**res_gs.json())
            gold_text = gs_obj.gold_text
            
            # Calcolo metriche automatizzate Token-Level
            res_eval = requests.post(f"{BACKEND_URL}/evaluate", json={
                "parsed_text": parsed_doc.parsed_text,
                "gold_text": gold_text
            }, timeout=3)
            if res_eval.status_code == 200:
                eval_response_obj = EvaluationResponse(**res_eval.json())
                eval_metrics = eval_response_obj.token_level_eval

            # 3. Chiamata facoltativa all'LLM-as-a-Judge + Validazione Pydantic
            if run_judge:
                res_judge = requests.post(f"{BACKEND_URL}/evaluate_judge", json={
                    "parsed_text": parsed_doc.parsed_text,
                    "gold_text": gold_text
                }, timeout=30)
                if res_judge.status_code == 200:
                    judge_res = JudgeEvaluation(**res_judge.json())

        return templates.TemplateResponse(
            request=request,
            name="parser.html",
            context={
                "domains": domains,
                "url": url,
                "result": parsed_doc,  # Passiamo l'oggetto ParsedDocument (accedi in HTML con result.title)
                "gold_text": gold_text,
                "eval": eval_metrics,   # Passiamo l'oggetto TokenLevelEval (eval.precision)
                "judge": judge_res     # Passiamo l'oggetto JudgeEvaluation (judge.judge_score)
            }
        )

    except requests.exceptions.RequestException as e:
        return templates.TemplateResponse(
            request=request,
            name="parser.html",
            context={
                "domains": domains,
                "error": f"Errore di rete: {str(e)}",
                "url": url
            }
        )
    except Exception as e:
        return templates.TemplateResponse(
            request=request,
            name="parser.html",
            context={
                "domains": domains,
                "error": f"Errore validazione dati: {str(e)}",
                "url": url
            }
        )


# --- SEZIONE 2: GOLD STANDARD BUILDER ---

async def render_gold_standard_page(request: Request, domain: str = None, error: str = None, success: str = None):
    """Funzione helper per ricostruire lo stato della pagina Gold Standard."""
    domains = []
    urls = []
    try:
        res_dom = requests.get(f"{BACKEND_URL}/domains", timeout=2)
        if res_dom.status_code == 200:
            domains = res_dom.json().get("domains", [])
        
        if domain and domain in domains:
            res_urls = requests.get(f"{BACKEND_URL}/gold_standard_urls", params={"domain": domain}, timeout=3)
            if res_urls.status_code == 200:
                urls = res_urls.json().get("gold_standard_urls", [])
    except requests.exceptions.RequestException as e:
        error = error or f"Errore di comunicazione col backend: {str(e)}"
        
    return templates.TemplateResponse(
        request=request,
        name="gold_standard.html",
        context={
            "domains": domains,
            "selected_domain": domain,
            "urls": urls,
            "error": error,
            "success": success
        }
    )


@app.get("/gold_standard", response_class=HTMLResponse)
async def gold_standard_get(request: Request, selected_domain: str = Query(None)):
    """Mostra la dashboard del Gold Standard Builder."""
    return await render_gold_standard_page(request, domain=selected_domain)


@app.post("/gold_standard/add", response_class=HTMLResponse)
async def gold_standard_add(request: Request, url: str = Form(...), gold_text: str = Form(...)):
    """Estrae l'HTML usando ParsedDocument e coordina il salvataggio sul DB."""
    try:
        # 1. Sfruttiamo l'endpoint di parse per estrarre l'html grezzo e validiamo col modello
        res_parse = requests.get(f"{BACKEND_URL}/parse", params={"url": url}, timeout=10)
        if res_parse.status_code != 200:
            err = res_parse.json().get("detail", "Impossibile recuperare il sorgente della pagina.")
            return await render_gold_standard_page(request, error=f"Salvataggio fallito: {err}")
        
        # Validazione formale dell'estrazione tramite Pydantic
        parse_res = ParsedDocument(**res_parse.json())

        # 2. Inserimento in web_resources
        requests.post(f"{BACKEND_URL}/add_web_resource", json={
            "url": url, 
            "html_text": parse_res.html_text
        }, timeout=3)

        # 3. Inserimento/Aggiornamento nel Gold Standard
        res_gs = requests.post(f"{BACKEND_URL}/add_gold_standard", json={
            "url": url, 
            "gold_text": gold_text
        }, timeout=3)
        
        if res_gs.status_code == 200:
            return await render_gold_standard_page(request, domain=parse_res.domain, success="Risorsa salvata correttamente nel DB!")
        else:
            err = res_gs.json().get("detail", "Errore nell'inserimento del Gold Standard.")
            return await render_gold_standard_page(request, domain=parse_res.domain, error=err)

    except requests.exceptions.RequestException as e:
        return await render_gold_standard_page(request, error=f"Errore di rete: {str(e)}")


@app.post("/gold_standard/delete", response_class=HTMLResponse)
async def gold_standard_delete(request: Request, url: str = Form(...), selected_domain: str = Form(None)):
    """Rimuove in modo coordinato a cascata una risorsa web dal DB."""
    try:
        res_del = requests.delete(f"{BACKEND_URL}/web_resource", json={"url": url}, timeout=3)
        if res_del.status_code == 200:
            return await render_gold_standard_page(request, domain=selected_domain, success=f"URL rimosso con successo.")
        else:
            err = res_del.json().get("detail", "Impossibile rimuovere la risorsa.")
            return await render_gold_standard_page(request, domain=selected_domain, error=err)
    except requests.exceptions.RequestException as e:
        return await render_gold_standard_page(request, domain=selected_domain, error=f"Errore di rete: {str(e)}")


# --- SEZIONE 3: METRICHE AGGREGATE & STATS ---

@app.get("/stats", response_class=HTMLResponse)
async def stats_page(request: Request, eval_domain: str = Query(None)):
    """Mostra le statistiche globali (DbStats) e le valutazioni aggregate batch (EvaluationResponse)."""
    domains = []
    stats_obj = None
    eval_metrics = None
    error_msg = None

    try:
        # Recupero dei domini supportati
        res_dom = requests.get(f"{BACKEND_URL}/domains", timeout=2)
        if res_dom.status_code == 200:
            domains = res_dom.json().get("domains", [])

        # Recupero statistiche generali + Validazione DbStats
        res_stats = requests.get(f"{BACKEND_URL}/db_stats", timeout=2)
        if res_stats.status_code == 200:
            stats_obj = DbStats(**res_stats.json())

        # Se richiesto un dominio, calcola la valutazione batch a run-time sul Gold Standard completo
        if eval_domain:
            if eval_domain in domains:
                res_eval = requests.get(f"{BACKEND_URL}/full_gs_eval", params={"domain": eval_domain}, timeout=45)
                if res_eval.status_code == 200:
                    # Validiamo l'intera risposta e isoliamo il TokenLevelEval interno
                    eval_response_obj = EvaluationResponse(**res_eval.json())
                    eval_metrics = eval_response_obj.token_level_eval
                else:
                    error_msg = res_eval.json().get("detail", "Errore nel calcolo del dataset.")
            else:
                error_msg = "Dominio selezionato non supportato."

    except requests.exceptions.RequestException as e:
        error_msg = f"Errore di rete durante la sincronizzazione dati: {str(e)}"
    except Exception as e:
        error_msg = f"Errore di validazione o parsing dei dati: {str(e)}"

    return templates.TemplateResponse(
        request=request,
        name="stats.html",
        context={
            "domains": domains,
            "stats": stats_obj,       # Oggetto DbStats
            "eval_domain": eval_domain,
            "eval_result": eval_metrics,  # Oggetto TokenLevelEval
            "error": error_msg
        }
    )