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

# File statici per CSS e JS
app.mount("/static", StaticFiles(directory="static"), name="static")

# Configurazione cartella template HTML
templates = Jinja2Templates(directory="templates")

# URL del server di logica (backend) - Esposto sulla porta 8003
BACKEND_URL = os.getenv("BACKEND_URL", "http://backend:8003")


@app.get("/", response_class=HTMLResponse)
def home(request: Request):
    """
    Endpoint per la Home Page.
    Mostra le matricole, lo stato dettagliato dei componenti e i domini supportati.
    """
    system_status_obj = None
    domains = []
    stats_obj = None
    error_msg = None

    try:
        res_status = requests.get(f"{BACKEND_URL}/status", timeout=2)
        if res_status.status_code == 200:
            system_status_obj = SystemStatus(**res_status.json())

        res_domains = requests.get(f"{BACKEND_URL}/domains", timeout=2)
        if res_domains.status_code == 200:
            domains = res_domains.json().get("domains", [])

        res_stats = requests.get(f"{BACKEND_URL}/db_stats", timeout=2)
        if res_stats.status_code == 200:
            stats_obj = DbStats(**res_stats.json())

    except requests.exceptions.RequestException:
        error_msg = "Impossibile connettersi al Server di Logica (Backend offline)."
    except Exception as e:
        error_msg = f"Errore di validazione dati: {str(e)}"

    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={
            "status_obj": system_status_obj,
            "domains": domains,
            "stats": stats_obj,
            "error": error_msg,
            "matricole": ["2136025", "21361626", "2106159"]
        }
    )


# --- SEZIONE 1: PARSER TESTER & EVALUATION ---

@app.get("/parser_tester", response_class=HTMLResponse)
def parser_tester_get(request: Request):
    """Visualizza la pagina per testare il parsing."""
    domains = []
    error_msg = None
    try:
        res_dom = requests.get(f"{BACKEND_URL}/domains", timeout=2)
        if res_dom.status_code == 200:
            domains = res_dom.json().get("domains", [])
        
    except requests.exceptions.RequestException:
        error_msg = "Errore di connessione: impossibile recuperare i dati di supporto dal backend."

    return templates.TemplateResponse(
        request=request,
        name="parser.html",
        context={
            "domains": domains,
            "gold_standard_urls": [],
            "error": error_msg
        }
    )


@app.post("/parser_tester", response_class=HTMLResponse)
def parser_tester_post(
    request: Request, 
    url: str = Form(...), 
    local: bool = Form(False),
    run_judge: bool = Form(False)
):
    """Invia l'URL al parser usando il metodo POST corretto e calcola le metriche."""
    domains = []
    try:
        res_dom = requests.get(f"{BACKEND_URL}/domains", timeout=2)
        if res_dom.status_code == 200:
            domains = res_dom.json().get("domains", [])
    except requests.exceptions.RequestException:
        pass

    try:
        res_parse = requests.post(
            f"{BACKEND_URL}/parse", 
            json={"url": url, "local": local}, 
            timeout=15
        )
        
        if res_parse.status_code != 200:
            error_detail = res_parse.json().get("detail", "Errore durante il parsing.")
            return templates.TemplateResponse(
                request=request, name="parser.html",
                context={
                    "domains": domains,
                    "gold_standard_urls": [],
                    "error": error_detail,
                    "url": url
                }
            )

        parsed_doc = ParsedDocument(**res_parse.json())

        gold_text = None
        eval_metrics = None
        judge_res = None

        res_gs = requests.get(f"{BACKEND_URL}/gold_standard", params={"url": url}, timeout=3)
        if res_gs.status_code == 200:
            gs_obj = GoldStandard(**res_gs.json())
            gold_text = gs_obj.gold_text
            
            res_eval = requests.post(f"{BACKEND_URL}/evaluate", json={
                "parsed_text": parsed_doc.parsed_text,
                "gold_text": gold_text
            }, timeout=3)
            if res_eval.status_code == 200:
                eval_response_obj = EvaluationResponse(**res_eval.json())
                eval_metrics = eval_response_obj.token_level_eval

            if run_judge:
                res_judge = requests.post(f"{BACKEND_URL}/evaluate_judge", json={
                    "parsed_text": parsed_doc.parsed_text,
                    "gold_text": gold_text
                }, timeout=90)
                if res_judge.status_code == 200:
                    judge_res = JudgeEvaluation(**res_judge.json())

        return templates.TemplateResponse(
            request=request,
            name="parser.html",
            context={
                "domains": domains,
                "gold_standard_urls": [],
                "url": url,
                "local": local,
                "result": parsed_doc,
                "gold_text": gold_text,
                "eval": eval_metrics,   
                "judge": judge_res     
            }
        )

    except requests.exceptions.RequestException as e:
        return templates.TemplateResponse(
            request=request, name="parser.html",
            context={
                "domains": domains,
                "gold_standard_urls": [],
                "error": f"Errore di rete: {str(e)}", "url": url
            }
        )
    except Exception as e:
        return templates.TemplateResponse(
            request=request, name="parser.html",
            context={
                "domains": domains,
                "gold_standard_urls": [],
                "error": f"Errore validazione dati: {str(e)}",
                "url": url
            }
        )


# --- SEZIONE 2: GOLD STANDARD BUILDER ---

def render_gold_standard_page(request: Request, domain: str = None, error: str = None, success: str = None, preview_html: str = None, url: str = None):
    domains = []
    urls = []
    try:
        res_dom = requests.get(f"{BACKEND_URL}/domains", timeout=2)
        if res_dom.status_code == 200:
            domains = res_dom.json().get("domains", [])
        
        # QUI VA BENE: Viene passato il dominio, quindi il backend non darà 422!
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
            "success": success,
            "preview_html": preview_html,
            "url": url
        }
    )


@app.get("/gold_standard", response_class=HTMLResponse)
def gold_standard_get(request: Request, selected_domain: str = Query(None)):
    return render_gold_standard_page(request, domain=selected_domain)


@app.post("/gold_standard/fetch_html", response_class=HTMLResponse)
def gold_standard_fetch_html(request: Request, url: str = Form(...), selected_domain: str = Form(None)):
    try:
        res_parse = requests.post(f"{BACKEND_URL}/parse", json={"url": url, "local": False}, timeout=10)
        if res_parse.status_code != 200:
            err = res_parse.json().get("detail", "Impossibile scaricare la pagina.")
            return render_gold_standard_page(request, domain=selected_domain, error=err, url=url)
        
        doc = ParsedDocument(**res_parse.json())
        return render_gold_standard_page(request, domain=doc.domain, preview_html=doc.html_text, url=url, success="HTML prelevato con successo! Copialo pure qui sotto.")
    except Exception as e:
        return render_gold_standard_page(request, domain=selected_domain, error=f"Errore nel recupero dell'HTML: {str(e)}", url=url)


@app.post("/gold_standard/add", response_class=HTMLResponse)
def gold_standard_add(request: Request, url: str = Form(...), html_text: str = Form(...), gold_text: str = Form(...)):
    domain_detected = None
    try:
        res_wr = requests.post(f"{BACKEND_URL}/add_web_resource", json={
            "url": url,
            "html_text": html_text
        }, timeout=3)
        
        if res_wr.status_code != 200:
            err = res_wr.json().get("detail", "Errore nel salvataggio della risorsa web.")
            return render_gold_standard_page(request, error=f"Salvataggio fallito: {err}", url=url)

        res_gs = requests.post(f"{BACKEND_URL}/add_gold_standard", json={
            "url": url,
            "gold_text": gold_text
        }, timeout=3)
        
        if res_wr.status_code == 200:
            domain_detected = res_wr.json().get("domain")

        if res_gs.status_code == 200:
            return render_gold_standard_page(request, domain=domain_detected, success="Risorsa e Gold Standard salvati correttamente nel DB!")
        else:
            err = res_gs.json().get("detail", "Errore nell'inserimento del testo di riferimento Gold Standard.")
            return render_gold_standard_page(request, domain=domain_detected, error=err, url=url)

    except requests.exceptions.RequestException as e:
        return render_gold_standard_page(request, error=f"Errore di rete durante il salvataggio: {str(e)}", url=url)


@app.post("/gold_standard/delete", response_class=HTMLResponse)
def gold_standard_delete(request: Request, url: str = Form(...), selected_domain: str = Form(None)):
    try:
        res_del_gs = requests.delete(f"{BACKEND_URL}/gold_standard", json={"url": url}, timeout=3)
        res_del_wr = requests.delete(f"{BACKEND_URL}/web_resource", json={"url": url}, timeout=3)
        
        if res_del_wr.status_code == 200 or res_del_gs.status_code == 200:
            return render_gold_standard_page(request, domain=selected_domain, success=f"URL rimosso con successo dal sistema.")
        else:
            err = res_del_wr.json().get("detail", "Impossibile completare la rimozione completa.")
            return render_gold_standard_page(request, domain=selected_domain, error=err)
    except requests.exceptions.RequestException as e:
        return render_gold_standard_page(request, domain=selected_domain, error=f"Errore di rete: {str(e)}")

# --- SEZIONE 3: METRICHE AGGREGATE & STATS ---

@app.get("/stats", response_class=HTMLResponse)
def stats_page(request: Request, eval_domain: str = Query(None)):
    domains = []
    stats_obj = None
    error_msg = None
    eval_result = None

    try:
        res_dom = requests.get(f"{BACKEND_URL}/domains", timeout=2)
        if res_dom.status_code == 200:
            domains = res_dom.json().get("domains", [])

        res_stats = requests.get(f"{BACKEND_URL}/db_stats", timeout=2)
        if res_stats.status_code == 200:
            stats_obj = DbStats(**res_stats.json())

        if eval_domain:
            res_eval = requests.get(f"{BACKEND_URL}/full_gs_eval", params={"domain": eval_domain}, timeout=60)
            if res_eval.status_code == 200:
                eval_data = res_eval.json()
                eval_result = eval_data.get("token_level_eval")
            else:
                error_msg = res_eval.json().get("detail", "Errore durante il batch test")

    except requests.exceptions.RequestException as e:
        error_msg = f"Errore di rete: {str(e)}"
    except Exception as e:
        error_msg = f"Errore: {str(e)}"

    return templates.TemplateResponse(
        request=request,
        name="stats.html",
        context={
            "domains": domains,
            "stats": stats_obj,
            "error": error_msg,
            "eval_domain": eval_domain,
            "eval_result": eval_result
        }
    )