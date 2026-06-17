from pydantic import BaseModel
from typing import Optional, Dict, Any

class ParsedDocument(BaseModel):
    url: str
    domain: str
    title: str
    html_text: str
    parsed_text: str

class GoldStandard(BaseModel):
    url: str
    domain: str
    title: str
    html_text: str
    gold_text: str

class TokenLevelEval(BaseModel):
    precision: float
    recall: float
    f1: float

class EvaluationResponse(BaseModel):
    token_level_eval: TokenLevelEval
    x_eval: Optional[Dict[str, Any]] = {} 

class JudgeEvaluation(BaseModel):
    """Mappa la risposta dell'endpoint /evaluate_judge"""
    model_name: str
    judge_score: int
    judge_feedback: str
    details: Optional[Dict[str, Any]] = None

class DbStats(BaseModel):
    """Mappa la risposta dell'endpoint /db_stats, i dati sono raggruppati per dominio"""
    web_resources: Dict[str, int]
    gold_standard: Dict[str, int]
    avg_eval: Dict[str, Dict[str, Any]]
    avg_eval_judge: Dict[str, Dict[str, Any]]

class SystemStatus(BaseModel):
    """Mappa la risposta dell'endpoint /status sui 3 container richiesti"""
    backend: str
    database: str
    ollama: str