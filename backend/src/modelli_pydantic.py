from pydantic import BaseModel
from typing import List, Optional, Dict, Any

# ==========================================
# 2. MODELLI PYDANTIC (Validazione Dati)
# ==========================================

class ParseRequest(BaseModel):
    url: str
    html_text: str

class ParseResponse(BaseModel):
    url: str
    domain: str
    title: str
    html_text: str
    parsed_text: str

class DomainsResponse(BaseModel):
    domains: List[str]

class GoldStandardResponse(BaseModel):
    url: str
    domain: str
    title: str
    html_text: str
    gold_text: str

class FullGoldStandardResponse(BaseModel):
    gold_standard: List[GoldStandardResponse]

class EvaluateRequest(BaseModel):
    parsed_text: str
    gold_text: str

class TokenLevelEval(BaseModel):
    precision: float
    recall: float
    f1: float

class EvaluateResponse(BaseModel):
    token_level_eval: TokenLevelEval
    x_eval: Optional[Dict[str, Any]] = {}