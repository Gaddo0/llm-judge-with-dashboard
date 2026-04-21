from pydantic import BaseModel

class ParsedDocument(BaseModel):
    url:str
    domain:str
    title:str
    html_text:str
    parsed_text:str

class GoldStandard(BaseModel):
    url:str
    domain:str
    title:str
    html_text:str
    gold_text:str

class TokenLevelEval(BaseModel):
    precision:float
    recall:float
    f1:float

class EvaluationResponse(BaseModel):
    token_level_eval: TokenLevelEval