from pydantic import BaseModel

class VerifierOutput(BaseModel):
    passed: bool
    missing_items: list[str]
    suggestions: list[str]
    confidence: str
