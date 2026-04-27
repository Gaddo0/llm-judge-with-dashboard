from fastapi import FastAPI, Request, Form
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles
from typing import List, Optional
import requests
import os

# Importa i modelli Pydantic
from modelli_pydantic import ParsedDocument, GoldStandard, TokenLevelEval, EvaluationResponse

# Inizializza app e jinja2
app = FastAPI()
templates = Jinja2Templates(directory="templates")

# Mount per il CSS
app.mount("/static", StaticFiles(directory="static"), name="static")

API_BASE_URL = os.getenv("BACKEND_URL", "http://backend:8003")

def get_gs_urls() -> List[str]:
    """
    Interroga il backend per recuperare tutti gli URL presenti nei file del Gold Standard
    e restituisce una lista.
    """

    urls: List[str] = []
    try:
        richiesta_domini = requests.get(f"{API_BASE_URL}/domains")
        richiesta_domini.raise_for_status()

        lista_domini = richiesta_domini.json().get("domains", [])

        for d in lista_domini:
            richiesta_gs = requests.get(f"{API_BASE_URL}/full_gold_standard", params={"domain":d})
            if richiesta_gs.status_code == 200:
                lista_gs = richiesta_gs.json().get("gold_standard", [])
                for item in lista_gs:
                    urls.append(item.get("url"))
    except requests.RequestException as e:
        print("Errore nella richiesta degli url del Gold Standard", e)
    return urls

@app.get("/")
def index(request: Request):
    """
    Gestisce la richiesta GET alla rotta principale e renderizza la pagina iniziale della dashboard.
    """
    return templates.TemplateResponse(
        request = request,
        name = "index.html",
        context = {"request":request, "gs_urls": get_gs_urls()}
    )

@app.post("/")
def process_url(request: Request, url: str = Form(...)):
    """
    Gestisce la richiesta POST ricevendo un URL, interroga il backend per il parsing e la valutazione,
    e renderizza i risultati a schermo.
    """
    parsed_data: Optional[ParsedDocument] = None
    gold_data: Optional[GoldStandard] = None
    metrics: Optional[TokenLevelEval] = None
    error_msg: Optional[str] = None

    try:
        richiesta_parse = requests.get(f"{API_BASE_URL}/parse", params={"url":url})
        if richiesta_parse.status_code == 200:
            parsed_data = ParsedDocument(**richiesta_parse.json())

            richiesta_gold = requests.get(f"{API_BASE_URL}/gold_standard", params={"url": url})
            if richiesta_gold.status_code == 200:
                gold_data = GoldStandard(**richiesta_gold.json())

                eval_payload = {
                    "parsed_text": parsed_data.parsed_text,
                    "gold_text": gold_data.gold_text
                }

                richiesta_eval = requests.post(f"{API_BASE_URL}/evaluate", json=eval_payload)
                if richiesta_eval.status_code == 200:
                    risposta_eval = EvaluationResponse(**richiesta_eval.json())
                    metrics = risposta_eval.token_level_eval
        else:
                error_msg = "Impossibile parsare l'URL. Dominio non supportato"
    except requests.RequestException as e:
        error_msg = f"Errore di comunicazione col server di logica: {e}"

    return templates.TemplateResponse(
        request = request,
        name = "index.html",
        context = {
            "request": request,
            "gs_urls": get_gs_urls(),
            "selected_url": url,
            "parsed": parsed_data,
            "gold": gold_data,
            "metrics":metrics,
            "error": error_msg
        }
    )