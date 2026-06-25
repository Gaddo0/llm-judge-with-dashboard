from pydantic import BaseModel
from typing import List, Optional, Dict, Any

class ParseRequest(BaseModel):
    url: str
    local: Optional[bool] = False
    html_text: Optional[str] = None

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

class GoldStandardUrlsResponse(BaseModel):
    gold_standard_urls: List[str]

class FullGoldStandardResponse(BaseModel):
    gold_standard: List[GoldStandardResponse]

class EvaluateRequest(BaseModel):
    parsed_text: str
    gold_text: str

class EvaluateJudgeRequest(BaseModel):
    parsed_text: str
    gold_text: str

class DbStats(BaseModel):
    web_resources: Dict[str, int]
    gold_standard: Dict[str, int]
    avg_eval: Dict[str, Dict[str, Any]]
    avg_eval_judge: Dict[str, Dict[str, Any]]

class EvaluateJudgeResponse(BaseModel):
    model_name: str
    judge_score: int
    judge_feedback: str
    # Eventuali informazioni aggiuntive opzionali
    details: Optional[Dict[str, Any]] = None

class AddWebResourceRequest(BaseModel):
    url: str
    html_text: str

class AddGoldStandardRequest(BaseModel):
    url: str
    gold_text: str

class DeleteRequest(BaseModel):
    url: str

class StatusResponse(BaseModel):
    backend: str
    database: str
    ollama: str

class TokenLevelEval(BaseModel):
    precision: float
    recall: float
    f1: float

class EvaluateResponse(BaseModel):
    token_level_eval: TokenLevelEval
    judge_score: Optional[float] = 0.0
    x_eval: Optional[Dict[str, Any]] = {}