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
    """Mappa la risposta dell'endpoint /db_stats"""
    total_web_resources: int
    total_gold_standard_entries: int
    average_eval_f1: float

class SystemStatus(BaseModel):
    """Mappa la risposta dell'endpoint /status"""
    status: str